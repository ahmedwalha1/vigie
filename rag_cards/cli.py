"""python -m rag_cards.cli parse|sections|chunks|index|extract|validate|ask|match [stem|all|question|situation.json]"""
import argparse
import json
from pathlib import Path

import yaml

from . import pdf_pages
from .validate import check, norm

CARDS = Path(__file__).parent / "cards"
REJECTED = CARDS / "_rejected.yaml"  # cards deleted in review: {doc, page, quote, id, reason}
REGISTRY = yaml.safe_load((Path(__file__).parent / "registry.yaml").read_text(encoding="utf-8"))


def docs(arg: str) -> list[dict]:
    """Registry entries for 'all', or the one whose PDF stem is arg."""
    entries = [{**d, "stem": Path(d["file"]).stem} for d in REGISTRY["documents"]]
    return entries if arg == "all" else [d for d in entries if d["stem"] == arg]


def validate(stem: str) -> None:
    pages = {p["page"]: p["text"] for p in pdf_pages.load(stem)["pages"]}
    secs = json.loads((pdf_pages.WORK / "sections" / f"{stem}.json").read_text(encoding="utf-8"))
    def section_of(src: dict) -> dict | None:
        """The current section holding the quote on its page (headings get fixed between runs; candidates keep old paths)."""
        q = norm(src.get("quote", ""))[:80]
        on_page = [s for s in secs if src.get("page") in s["pages"]]
        return next((s for s in on_page if q and q in norm(" ".join(b["text"] for b in s["blocks"] if b["page"] == src.get("page")))),
                    on_page[0] if on_page else None)
    CARDS.mkdir(exist_ok=True)
    # a person's decisions survive re-validation: reviewed cards are never rewritten, rejected quotes never come back;
    # this document's draft cards are rebuilt from its candidates
    rejected = {(r["doc"], r["page"], norm(r["quote"])) for r in (yaml.safe_load(REJECTED.read_text(encoding="utf-8")) or [])} if REJECTED.exists() else set()
    protected = set()
    for f in CARDS.glob("*.yaml"):
        if f.name.startswith("_"):
            continue
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        if c["source"]["doc"] != stem:
            continue
        if c.get("status") == "reviewed":
            protected.add((c["source"]["page"], norm(c["source"]["quote"])))
        else:
            f.unlink()
    seen = {p.stem for p in CARDS.glob("*.yaml")}
    cand = pdf_pages.WORK / "candidates" / f"{stem}.jsonl"
    rejects, ok = [], 0
    quotes = set(protected)  # same quote = same card; same id with another quote = a name clash, renamed
    for line in cand.open(encoding="utf-8"):
        row = json.loads(line)
        for raw in row["cards"]:
            sec = section_of(raw.get("source", {}))
            raw = {**raw, "status": "draft", "tags": sec["tags"] if sec else {},
                   "source": {**raw.get("source", {}), "doc": stem, **({"section": " > ".join(sec["path"])} if sec else {})}}
            key = (raw["source"].get("page"), norm(raw["source"].get("quote", "")))
            if (stem, *key) in rejected:
                continue  # rejected in review
            if key in quotes:
                rejects.append({"card": raw, "errors": ["duplicate quote" if key not in protected else "already reviewed"]})
                continue
            base, n = str(raw.get("id", "card")), 2
            while raw.get("id") in seen:
                raw["id"], n = f"{base[:56]}_{n}", n + 1
            card, msgs = check(raw, pages, seen)
            quotes.add(key)
            if card is None:
                rejects.append({"card": raw, "errors": msgs})
                continue
            seen.add(card.id)
            data = card.model_dump(mode="json", exclude_defaults=True)
            data["warnings"] = msgs  # review hints, stripped when status becomes reviewed
            (CARDS / f"{card.id}.yaml").write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
            ok += 1
    rej = pdf_pages.WORK / "candidates" / f"{stem}.rejects.json"
    rej.write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{ok} cards written to {CARDS}, {len(rejects)} rejected -> {rej}")


def review_queue() -> Path:
    """Draft cards in review order: with conditions first (they drive the brief), spec-sheet lines last."""
    cards = [yaml.safe_load(f.read_text(encoding="utf-8")) for f in sorted(CARDS.glob("*.yaml")) if not f.name.startswith("_")]
    cards = [c for c in cards if c.get("status") != "reviewed"]
    spec = lambda c: any("spec-sheet" in w for w in c.get("warnings", []))  # noqa: E731
    cards.sort(key=lambda c: (not c.get("when"), spec(c), c.get("tags", {}).get("tier", 9), c["source"]["doc"], c["source"]["page"]))
    rows = ["# Card review queue", "", "Set `status: reviewed` in `rag_cards/cards/<id>.yaml` (edit statement/conditions if needed), or delete the file.",
            "Order: cards with conditions (used by the brief), then the rest, spec-sheet lines last.", "",
            "| # | id | doc p. | statement | conditions | warnings |", "|---|---|---|---|---|---|"]
    for i, c in enumerate(cards, 1):
        conds = "; ".join(f"{x['term']} {x['op']} {x['value']}" for w in c.get("when", []) for x in (w["each"] if "each" in w else [w]))
        cell = lambda t: " ".join(str(t).replace("|", "/").split())  # noqa: E731
        rows.append(f"| {i} | {c['id']} | {c['source']['doc'][:22]} p.{c['source']['page']} | {cell(c['statement'])[:160]} | {cell(conds)} | {len(c.get('warnings', []))} |")
    out = Path(__file__).parent / "eval" / "review_queue.md"
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["parse", "sections", "chunks", "index", "figures", "extract", "verify", "validate", "review", "ask", "match", "brief"])
    ap.add_argument("doc", nargs="?", default="all",
                    help="registry stem or 'all'; a PDF path (parse), a question (ask), a situation.json (match)")
    a = ap.parse_args()
    if a.step == "index":
        from . import search
        print(f"{search.build()} chunks embedded -> {search.INDEX}")
        print(f"{search.build_scope()} other-mission pieces embedded (gate 0)")
    elif a.step == "figures":
        from .figures import describe
        for d in docs(a.doc):
            if d["tier"] == 1 and not d.get("md"):
                print(f"{d['stem'][:45]:45} {len(describe(Path(REGISTRY['root']) / d['file'], d['stem'], d['title']))} figure chunks")
    elif a.step == "review":
        print(review_queue())
    elif a.step == "ask":
        from .answer import ask
        out = ask(a.doc)
        print(out["answer"], "", *[f"[{c['citation_id']}] {c['header']}" for c in out["citations"]], sep="\n")
        print(*[f"! {f}" for f in out["flags"]], f"({out['seconds']} s, LLM called: {out['llm_called']})", sep="\n")
    elif a.step == "match":
        from .adapter import rows
        from .match import match
        for r in match(rows(json.loads(Path(a.doc).read_text(encoding="utf-8")))):
            c = r["card"]
            print(f"{r['status']:8} {c.id:40} {c.source.doc[:30]} p.{c.source.page}" + (f" (requis par {r['via']})" if r["via"] else ""))
    elif a.step == "brief":
        from .adapter import rows
        from .brief import section
        print(section(rows(json.loads(Path(a.doc).read_text(encoding="utf-8"))))[0])
    elif a.step == "parse" and a.doc.lower().endswith(".pdf"):
        print(pdf_pages.parse(Path(a.doc)))
    elif a.step == "parse":
        for d in docs(a.doc):
            pdf = Path(REGISTRY["root"]) / d["file"]
            out = pdf_pages.parse_md(Path(d["md"]), d["stem"]) if d.get("md") else pdf_pages.parse(pdf)
            pages = json.loads(out.read_text(encoding="utf-8"))["pages"]
            dropped = [(p["page"], p["noise"]) for p in pages if p["noise"]]
            print(f"{d['stem'][:45]:45} {len(pages):4} pages, {len(dropped):3} dropped: {dropped}")
    elif a.step == "sections":
        from . import sections
        for d in docs(a.doc):
            secs = sections.save(d["stem"], d)
            untagged = sum(not (s["tags"]["level"] or s["tags"]["topic"]) for s in secs)
            print(f"{d['stem'][:45]:45} {len(secs):4} sections, {untagged:3} without level/topic tag")
    elif a.step == "chunks":
        from . import chunks
        for d in docs(a.doc):
            cs = chunks.save(d["stem"], d["title"])
            sizes = sorted(len(c["text"]) for c in cs if c["type"] == "text")
            print(f"{d['stem'][:45]:45} {len(cs):4} chunks ({sum(c['type'] == 'table' for c in cs)} tables), "
                  f"text median {sizes[len(sizes) // 2] if sizes else 0} chars")
    elif a.step == "verify":
        from .extract import reverify
        for d in docs(a.doc):
            removed, blanked = reverify(d["stem"])
            print(f"{d['stem'][:45]:45} {removed} conditions removed, {blanked} actions blanked")
    elif a.step == "extract":
        from .extract import extract
        for d in docs(a.doc):
            extract(d["stem"], d["title"])
    else:
        for d in docs(a.doc):
            validate(d["stem"])


if __name__ == "__main__":
    main()
