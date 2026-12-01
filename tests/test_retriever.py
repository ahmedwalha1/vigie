"""Tests for the doctrine retrievers and citation ids (T-2, FR-39, FR-40)."""

from cell.doctrine.retriever import CitationRegistry
from tests.fakes import FakeRetriever


def test_citation_registry():
    registry = CitationRegistry()
    id1 = registry.get_citation_id("GDO_FDF.pdf", "Tactique", "Talweg")
    assert id1 == "D1"

    # Same source, title, section -> same citation id
    id1_again = registry.get_citation_id("GDO_FDF.pdf", "Tactique", "Talweg")
    assert id1_again == "D1"

    # Different section -> next citation id
    id2 = registry.get_citation_id("GDO_FDF.pdf", "Tactique", "Crête")
    assert id2 == "D2"


def test_fake_retriever():
    retriever = FakeRetriever()
    passages = retriever.retrieve("effet de cheminee dans le talweg", k=2, rule_id="chimney", finding_ids=["f1"])

    assert len(passages) >= 1
    p = passages[0]
    assert p.citation_id == "D1"
    assert "cheminée" in p.text or "talwegs" in p.text
    assert p.rule_id == "chimney"
    assert "f1" in p.finding_ids
    assert p.source_file == "GDO_FDF_2020.pdf"

    # Second query about wind
    passages_wind = retriever.retrieve("bascule de vent", k=2)
    assert len(passages_wind) >= 1
    assert passages_wind[0].citation_id == "D2"
    assert "bascule de vent" in passages_wind[0].text


def test_cards_retriever_maps_hits_and_numbers_citations(monkeypatch):
    from cell.doctrine.cards_retriever import RagCardsRetriever
    from rag_cards import search

    hit = {"doc": "GDO", "header": "GDO > 4.3 Mises en sécurité (p.102)", "text": "Le confinement doit demeurer la règle.",
           "cosine": 0.69, "tags": {"title": "GDO Feux de forêts"}}
    monkeypatch.setattr(search, "search", lambda q, k=5, filters=None: [hit, {**hit, "header": "GDO > autre (p.3)"}])
    monkeypatch.setattr(search, "rerank", lambda q, hits: hits[::-1])
    r = RagCardsRetriever(rerank=True)
    out = r.retrieve("campings", k=2, rule_id="r1", finding_ids=["f1"])
    assert [p.citation_id for p in out] == ["D1", "D2"]
    assert out[0].section.endswith("(p.3)")  # reranked order kept
    assert out[1].title == "GDO Feux de forêts" and out[1].rule_id == "r1" and out[1].cosine_score == 0.69
    assert r.retrieve("campings", k=1)[0].citation_id == "D1"  # same passage, same id within a run


def test_cards_retriever_reports_ollama_down(monkeypatch):
    import httpx
    import pytest

    from cell.doctrine.cards_retriever import RagCardsRetriever
    from cell.doctrine.retriever import DoctrineUnavailable
    from rag_cards import search

    def boom(*a, **k):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(search, "search", boom)
    r = RagCardsRetriever()
    with pytest.raises(DoctrineUnavailable):
        r.retrieve("q")
    assert "ConnectError" in (r.last_error or "")


def test_disabled_rag_reports_unavailable_instead_of_canned_doctrine():
    """rag.enabled false must never serve invented passages (CLAUDE.md: never invent doctrine)."""
    import pytest

    from cell.api.dependencies import build_retriever
    from cell.config import load_config
    from cell.doctrine.retriever import DisabledRetriever, DoctrineUnavailable

    cfg = load_config()
    cfg.rag.enabled = False
    retriever = build_retriever(cfg)
    assert isinstance(retriever, DisabledRetriever)
    with pytest.raises(DoctrineUnavailable):
        retriever.retrieve("évacuation des ERP")
