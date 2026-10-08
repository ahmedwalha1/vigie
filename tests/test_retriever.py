"""Tests for DoctrineRetriever and FakeRetriever (T-2, FR-39, FR-40)."""

from cell.doctrine.retriever import CitationRegistry, FakeRetriever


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
