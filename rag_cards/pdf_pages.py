"""PDF -> per-page blocks with real page numbers (cached under work/pages/).

Running headers/footers are removed, tables become markdown blocks, and noise pages
(empty, cover, table of contents, front matter, revision log, glossary, image-only) get a reason.
"""
import json
import re
from collections import Counter
from pathlib import Path

import pymupdf

WORK = Path(__file__).parent / "work"
MARGIN = 0.1  # top/bottom share of the page where running headers and footers live
BOLD = 16  # pymupdf span flag
FRONT = {  # heading words of pages that hold no doctrine; edit freely
    "toc": ("sommaire", "table des matières", "table des matieres"),
    # no "préambule"/"avant-propos": in operations orders they head real content (SDIS 42 patrols, Guidat method)
    "front_matter": ("mode d'emploi", "mode d’emploi", "comment utiliser", "bibliographie", "crédits", "remerciements", "historique des modifications"),
    "glossary": ("glossaire", "lexique", "sigles", "acronymes", "abréviations"),
}


def _key(text: str) -> str:
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", text).strip().lower())


def _table_md(t) -> str:
    """Markdown grid; a merged cell repeats its text in every column it spans, so repeats are blanked."""
    rows = [[re.sub(r"\s+", " ", c or "").strip() for c in r] for r in t.extract()]
    rows = [r for r in rows if any(r)]
    if not rows:  # a ruled frame with no text (SDIS 34 ODFF): no table block
        return ""
    rows = [[c if j == 0 or c != r[j - 1] else "" for j, c in enumerate(r)] for r in rows]
    j = 0  # merged headers sit one column off their data: fold neighbours that never both hold text
    while j < len(rows[0]) - 1:
        if all(not r[j] or not r[j + 1] for r in rows):
            for r in rows:
                nxt = r.pop(j + 1)
                r[j] = r[j] or nxt
        else:
            j += 1
    line = lambda r: "| " + " | ".join(r) + " |"  # noqa: E731
    return "\n".join([line(rows[0]), "|" + "---|" * len(rows[0])] + [line(r) for r in rows[1:]])


def _side_by_side(blocks: list[dict]) -> bool:
    """True when two text blocks of 3+ lines share height but not width: a multi-column page, keep the PDF order."""
    big = [b["bbox"] for b in blocks if len(b["lines"]) >= 3]
    return any(a[2] <= c[0] and min(a[3], c[3]) - max(a[1], c[1]) > 20 for a in big for c in big)


def _page(page: pymupdf.Page) -> dict:
    h, area = page.rect.height, page.rect.get_area()
    tables = [t for t in page.find_tables().tables if t.row_count >= 2 and t.col_count >= 2]
    blocks, emitted = [], set()
    raw = [b for b in page.get_text("dict")["blocks"] if b["type"] == 0]
    if not _side_by_side(raw):  # one column: boxes stored last in the PDF go back where they are printed
        raw.sort(key=lambda b: (round(b["bbox"][1]), b["bbox"][0]))
    for b in raw:
        spans = [s for ln in b["lines"] for s in ln["spans"] if s["text"].strip()]
        if not spans:
            continue
        r = pymupdf.Rect(b["bbox"])
        inside = next((i for i, t in enumerate(tables) if pymupdf.Rect(t.bbox).contains((r.tl + r.br) / 2)), None)
        if inside is not None:  # table text is emitted once, as markdown, where the table starts
            if inside not in emitted:
                emitted.add(inside)
                blocks.append({"type": "table", "text": _table_md(tables[inside]), "size": 0, "bold": False,
                               "y": r.y0, "margin": False})
            continue
        margin = r.y1 < h * MARGIN or r.y0 > h * (1 - MARGIN)
        for ln in b["lines"]:  # split the block where the font changes, so a heading is not glued to its paragraph
            ss = [s for s in ln["spans"] if s["text"].strip()]
            if not ss:
                continue
            style = (round(max(s["size"] for s in ss), 1), all(s["flags"] & BOLD for s in ss))
            text = "".join(s["text"] for s in ln["spans"])
            if blocks and blocks[-1]["type"] == "text" and blocks[-1].get("open") and (blocks[-1]["size"], blocks[-1]["bold"]) == style:
                blocks[-1]["text"] += "\n" + text
            else:
                blocks.append({"type": "text", "text": text, "size": style[0], "bold": style[1], "y": ln["bbox"][1],
                               "margin": margin, "open": True})
        if blocks and blocks[-1]["type"] == "text":
            blocks[-1]["open"] = False  # the next PDF block starts a new paragraph
    blocks += [{"type": "table", "text": _table_md(t), "size": 0, "bold": False, "y": t.bbox[1], "margin": False}
               for i, t in enumerate(tables) if i not in emitted]
    img = sum((pymupdf.Rect(i["bbox"]) & page.rect).get_area() for i in page.get_image_info())
    return {"blocks": blocks, "img_cov": round(min(1.0, img / area), 2)}


def noise(text: str, img_cov: float, page: int = 99) -> str | None:
    """Why a page holds no doctrine to chunk, or None to keep it."""
    body = text.strip()
    head = _key(body[:200])
    lines = [ln for ln in body.splitlines() if ln.strip()]
    words = body.split()
    if len(body) < 100:  # pages with real text stay, even under a big figure
        return "image_only" if img_cov > 0.3 else "empty"  # image_only: maps and diagrams, described later from the image
    if len(body) < 400 and (page <= 3 or re.search(r"www\.|\b(mél|tél|fax)\b\s*[.:]|@", head + _key(body))):  # "Téléphone" in a PC diagram is not a contact line
        return "cover"
    if sum(bool(re.search(r"(\w)\1\1", w)) for w in words) > len(words) / 4:
        return "garbled"  # fake-bold PDFs print every glyph several times
    heads = [_key(ln) for ln in lines[:3] if len(ln.strip()) <= 60]  # front-matter words must be a heading, not prose
    for reason, words in FRONT.items():  # ("un mode d'emploi clair des outils" opens the Guidat method)
        if any(w in h for w in words for h in (heads if reason == "front_matter" else [head])):
            return reason
    if len(lines) >= 8 and sum(bool(re.search(r"(\.{4,}|…)\s*\d*\s*$|\s\d{1,3}\s*$", ln)) for ln in lines) > len(lines) / 2:
        return "toc"
    if re.search(r"\|\s*date\s*\|.*\|\s*(objet|modifications?)\s*\|", head + _key(body[:600])):
        return "revision_log"
    return None


def parse(pdf: Path) -> Path:
    out = WORK / "pages" / f"{pdf.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(pdf) as doc:
        raw, toc = [_page(p) for p in doc], doc.get_toc()
    # running header/footer: the same margin line (digits ignored) on more than half the pages
    seen = Counter(k for p in raw for k in {_key(b["text"]) for b in p["blocks"] if b["margin"]})
    running = {k for k, c in seen.items() if len(raw) >= 4 and c > len(raw) / 2}
    pages = []
    for i, p in enumerate(raw, 1):
        blocks = [b for b in p["blocks"] if b["text"].strip() and not (b["margin"] and (_key(b["text"]) in running
                  or re.fullmatch(r"(page |p\. ?)?[#\s/–-]*", _key(b["text"]))))]
        for b in blocks:
            del b["margin"]
            b.pop("open", None)
        text = "\n".join(b["text"] for b in blocks)
        pages.append({"page": i, "text": text, "blocks": blocks, "img_cov": p["img_cov"], "noise": noise(text, p["img_cov"], i)})
    out.write_text(json.dumps({"file": pdf.name, "toc": toc, "pages": pages}, ensure_ascii=False), encoding="utf-8")
    return out


def parse_md(md: Path, stem: str) -> Path:
    """Markdown from an earlier OCR run (scanned PDFs). Pages are approximate: taken from `![<page>_image_..]` markers."""
    pages: dict[int, list[dict]] = {}
    page = 1
    for para in re.split(r"\n\s*\n", md.read_text(encoding="utf-8")):
        para = para.strip()
        if m := re.match(r"!\[(\d+)_image", para):
            page = int(m.group(1))
            continue
        if para:
            h = re.match(r"(#+)\s+(.*)", para)
            pages.setdefault(page, []).append({"type": "table" if para.startswith("|") else "text", "text": h.group(2) if h else para,
                                               "size": 0, "bold": False, "y": 0, "heading": len(h.group(1)) if h else 0})
    out = WORK / "pages" / f"{stem}.json"
    rows = [{"page": n, "text": "\n".join(b["text"] for b in bl), "blocks": bl, "img_cov": 0.0} for n, bl in sorted(pages.items())]
    for r in rows:
        r["noise"] = noise(r["text"], 0.0, r["page"])
    out.write_text(json.dumps({"file": md.name, "toc": [], "approx_pages": True, "pages": rows}, ensure_ascii=False), encoding="utf-8")
    return out


def load(stem: str) -> dict:
    return json.loads((WORK / "pages" / f"{stem}.json").read_text(encoding="utf-8"))
