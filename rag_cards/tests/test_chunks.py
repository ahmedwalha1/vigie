import json
import re

import pytest

from rag_cards import pdf_pages
from rag_cards.chunks import MAX, build
from rag_cards.validate import norm

SEC = {"id": "gdo_s1", "doc": "gdo", "path": ["3 Sécurité", "3.2 Personnels"], "tags": {"tier": 1},
       "blocks": [{"type": "text", "text": "Phrase courte sur la sécurité des personnels engagés. " * 30, "page": 79},
                  {"type": "table", "text": "| A | B |\n|---|---|\n| 1 | 2 |" + "\n| x | y |" * 200, "page": 80},
                  {"type": "text", "text": "Les itinéraires de repli sont reconnus avant l'engagement des moyens.", "page": 80}]}


def test_chunks_cut_text_keep_tables_whole_and_carry_header():
    cs = build([SEC], "GDO Feux de forêts")
    tables = [c for c in cs if c["type"] == "table"]
    assert len(tables) == 1 and tables[0]["text"] == SEC["blocks"][1]["text"]  # never split, even when long
    assert all(len(c["text"]) <= MAX for c in cs if c["type"] == "text")
    assert cs[0]["header"] == "GDO Feux de forêts > 3 Sécurité > 3.2 Personnels (p.79)"
    assert all(c["parent"] == "gdo_s1" and c["tags"] == {"tier": 1} for c in cs)


@pytest.mark.skipif(not (pdf_pages.WORK / "chunks").exists(), reason="corpus not chunked yet")
def test_every_corpus_chunk_is_page_text():
    bad = []
    for f in (pdf_pages.WORK / "chunks").glob("*.jsonl"):
        if f.name.endswith(".figures.jsonl"):  # LLM descriptions of diagrams, not page text
            continue
        pages = {p["page"]: p["text"] for p in pdf_pages.load(f.stem)["pages"]}
        for line in f.open(encoding="utf-8"):
            c = json.loads(line)
            src = norm(" ".join(pages[p] for p in c["pages"]))
            parts = re.split(r"(?<!-)\n", c["text"])  # keep "pré-\npositionnement" together
            if not c["header"] or "tier" not in c["tags"] or any(norm(p.rstrip("-\n ")) not in src for p in parts if re.search(r"\w{3}", p)):
                bad.append(c["id"])
    assert not bad, f"{len(bad)} chunks not traceable to their pages, e.g. {bad[:3]}"
