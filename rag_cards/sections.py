"""Kept pages -> sections with a heading path. Uses the PDF outline when it has one, else numbering and font size."""
import json
import re
from collections import Counter
from pathlib import Path

import yaml

from . import pdf_pages
from .validate import norm

VOCAB = yaml.safe_load((Path(__file__).parent / "vocabulary.yaml").read_text(encoding="utf-8"))
AXES = {axis: {label: re.compile(r"\b(" + "|".join(map(re.escape, kws)) + r")\b", re.I) for label, kws in VOCAB[axis].items()}
        for axis in ("level", "phase", "topic")}

NUMBERED = re.compile(r"^(chapitre|partie|titre|annexe)\b|^(\d+(?:\.\d+)*)\.?\s+\D|^[IVX]+\s*[.–-]\s+\S", re.I)
FRENCH = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZàâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ")
SKIP = tuple(w for words in pdf_pages.FRONT.values() for w in words)  # sections titled like front matter are dropped


def _body_size(pages: list[dict]) -> float:
    sizes = Counter()
    for p in pages:
        for b in p["blocks"]:
            if b["type"] == "text":
                sizes[b["size"]] += len(b["text"])
    return sizes.most_common(1)[0][0] if sizes else 0


def level(b: dict, body: float) -> int | None:
    """Heading level of a block (1 = chapter), or None for body text."""
    if b.get("heading"):  # markdown source
        return min(b["heading"], 4)
    t = " ".join(b["text"].split())
    if b["type"] != "text" or len(t) > 120 or len(t) < 3 or b["text"].count("\n") > 2 or t.endswith((".", ";", ",")):
        return None
    letters = [ch for ch in t if ch.isalpha()]
    accented = sum(not ch.isascii() for ch in letters)  # French titles have few accents; "OÙ¦Ä®Ýã®ÊÄ" is mostly accents
    if sum(ch not in FRENCH for ch in letters) > len(letters) / 5 or accented > len(letters) * 0.4 or re.search(r"[®¦½¼¾]", t):
        return None  # broken font encoding ("MÝçÙÝ ÝçÙ®ã")
    m = NUMBERED.match(t)
    if m and (b["size"] > body + 0.5 or b["bold"] or (m.group(2) and "." in m.group(2))):  # "1.2.1." at body size
        return 1 if m.group(1) else min(4, m.group(2).count(".") + 2) if m.group(2) else 2
    if not m and body and b["size"] >= body * 1.3 and not t.replace(" ", "").isdigit():
        return 1 if b["size"] >= body * 1.5 else 2
    return None


def _split(b: dict) -> list[dict]:
    """A '1.2.3. Title' first line printed in the paragraph's own style becomes its own block."""
    first, _, rest = b["text"].partition("\n")
    m = NUMBERED.match(first.strip()) if b["type"] == "text" and rest.strip() else None
    if m and m.group(2) and "." in m.group(2) and len(first.strip()) <= 120 and not first.strip().endswith((".", ";", ",")):
        return [{**b, "text": first.strip()}, {**b, "text": rest}]
    return [b]


def build(stem: str) -> list[dict]:
    doc = pdf_pages.load(stem)
    pages = [p for p in doc["pages"] if not p["noise"]]
    body = _body_size(pages)
    toc = [(lv, " ".join(t.split()), pg) for lv, t, pg in doc["toc"] if not re.match(r"diapo|carte|annexe cartographique", t, re.I)]
    toc = toc if len(toc) >= 5 else []
    slug = re.sub(r"[^a-z0-9]+", "_", stem.lower()).strip("_")[:40]
    stack: list[tuple[int, str]] = []
    sections: list[dict] = []
    cur = None

    def push(lv: int, title: str) -> None:
        nonlocal cur
        title = re.sub(r"^[^\w«(]+", "", title)  # stray glyphs read as ">" before the title
        title = re.sub(r"(?<=[a-zàâçéèêëîïôûù])\d{1,3}$", "", title).strip()  # footnote call: "complexes79"
        if not title or re.search(r"\.{4,}", title) or any(norm(e[1]) == norm(title) for e in stack):
            return  # empty, a table-of-contents line, or the same title repeated on the next page
        while stack and stack[-1][0] >= lv:
            stack.pop()
        if NUMBERED.match(title):  # numbering wins: an unnumbered title ("LISTE DES DESTINATAIRES") is no chapter's parent
            stack[:] = [e for e in stack if NUMBERED.match(e[1])]
        stack.append((lv, title))
        cur = None

    blocks_of = {p["page"]: [x for blk in p["blocks"] for x in _split(blk)] for p in pages}
    title = lambda b: re.sub(r"(\w)- (\w)", r"\1\2", " ".join(b["text"].split()))  # noqa: E731  "Organi- gramme"
    seen_on = Counter(norm(title(b)) for pg, bs in blocks_of.items() for b in {norm(title(b)): b for b in bs if not toc and level(b, body)}.values())
    running = {t for t, n in seen_on.items() if n >= 3}  # "Fiche de synthèse à visée opérationnelle" on every spec sheet

    for p in pages:
        for lv, t, _ in (e for e in toc if e[2] == p["page"]):  # ponytail: outline entries start at page top, not at the exact block
            push(lv, t)
        heads = [(level(b, body), b) for b in blocks_of[p["page"]]] if not toc else []
        heads = [(lv, b) for lv, b in heads if lv]
        early = None  # a running title skipped on this page, replaced by the page's own top heading pushed first
        run_lv = min((lv for lv, b in heads if norm(title(b)) in running), default=None)
        if run_lv is not None:
            early = min(((lv, b) for lv, b in heads if norm(title(b)) not in running and lv <= run_lv), key=lambda x: x[0], default=None)
            if early:
                push(early[0], title(early[1]))
        for b in blocks_of[p["page"]]:
            lv = None if toc else level(b, body)
            if lv:
                if not (early and (b is early[1] or norm(title(b)) in running)):
                    push(lv, title(b))
                continue
            if cur is None:
                cur = {"id": f"{slug}_s{len(sections) + 1}", "doc": stem, "path": [t for _, t in stack], "blocks": []}
                sections.append(cur)
            cur["blocks"].append({"type": b["type"], "text": b["text"], "page": p["page"]})
    for s in sections:
        s["pages"] = sorted({b["page"] for b in s["blocks"]})
    return [s for s in sections if not (s["path"] and any(w in s["path"][-1].lower() for w in SKIP))]


def tags(path: list[str], text: str) -> dict[str, list[str]]:
    """A label is kept when its keywords appear in the heading path, or at least twice in the text."""
    head = " ".join(path)
    return {axis: [lab for lab, rx in labels.items() if rx.search(head) or len(rx.findall(text)) >= 2]
            for axis, labels in AXES.items()}


def save(stem: str, meta: dict | None = None) -> list[dict]:
    """meta: the document's registry entry; its tier/authority/date/type go on every section."""
    secs = build(stem)
    doc_tags = {k: (meta or {}).get(k) for k in ("tier", "authority", "date", "type", "title")}
    for s in secs:
        s["tags"] = {**doc_tags, **tags(s["path"], "\n".join(b["text"] for b in s["blocks"]))}
    out = pdf_pages.WORK / "sections" / f"{stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(secs, ensure_ascii=False), encoding="utf-8")
    return secs
