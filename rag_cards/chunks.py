"""Sections -> chunks. Text is cut at block ends (~800-1,200 chars), tables stay whole, every chunk carries its heading path."""
import json
import re

from . import pdf_pages

TARGET, MAX, MIN = 1000, 1500, 60  # chars


def _pieces(text: str) -> list[str]:
    """A block longer than MAX is cut at sentence ends."""
    if len(text) <= MAX:
        return [text]
    out, cur = [], ""
    for sent in re.split(r"(?<=[.!?;:])\s+(?=[A-ZÀ-Ý•\-–])", text):
        if cur and len(cur) + len(sent) > TARGET:
            out.append(cur)
            cur = ""
        cur = f"{cur} {sent}".strip() if cur else sent
    return out + [cur] if cur else out


def build(sections: list[dict], title: str) -> list[dict]:
    chunks = []
    for s in sections:
        groups, cur = [], []  # (type, [(text, page)])
        for b in s["blocks"]:
            if b["type"] == "table":
                if cur:
                    groups.append(("text", cur))
                    cur = []
                groups.append(("table", [(b["text"], b["page"])]))
                continue
            for piece in _pieces(b["text"].strip()):
                if cur and sum(len(t) for t, _ in cur) + len(piece) > TARGET:
                    groups.append(("text", cur))
                    cur = []
                cur.append((piece, b["page"]))
        if cur:
            groups.append(("text", cur))
        for kind, parts in groups:
            text = "\n\n".join(t for t, _ in parts)  # blank line between blocks
            if len(text) < MIN:
                continue
            pages = sorted({p for _, p in parts})
            pg = f"p.{pages[0]}" if len(pages) == 1 else f"p.{pages[0]}-{pages[-1]}"
            chunks.append({"id": f"{s['id']}_c{len(chunks) + 1}", "doc": s["doc"], "type": kind, "pages": pages,
                           "parent": s["id"], "header": " > ".join([title, *s["path"]]) + f" ({pg})",
                           "text": text, "tags": s["tags"], "cards": []})
    return chunks


def save(stem: str, title: str) -> list[dict]:
    sections = json.loads((pdf_pages.WORK / "sections" / f"{stem}.json").read_text(encoding="utf-8"))
    chunks = build(sections, title)
    out = pdf_pages.WORK / "chunks" / f"{stem}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
    return chunks
