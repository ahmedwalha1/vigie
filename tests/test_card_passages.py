from cell.doctrine.cards_retriever import CARD_RULE, card_passages
from cell.doctrine.retriever import CitationRegistry
from cell.llm.prompts import build_brief_messages, format_doctrine_context

CARD = {"id": "vent_max", "applies": True, "statement": "Le Canadair opère jusqu'à 27 km/h.", "why": "vent moyen 33.4 > 27 (H+2)",
        "doc": "guide_aerien", "title": "Guide aérien", "section": "Vent", "quote": "Vent max : 27 km/h"}


class Fake:
    def __init__(self, cards):
        self._cards = cards

    def cards(self, situation, horizon_min=None):
        self.horizon = horizon_min
        return {"cards": self._cards}


def test_applying_cards_become_cited_passages_with_their_trigger():
    r = Fake([CARD, {**CARD, "id": "x", "applies": False}])
    ps = card_passages(r, {}, CitationRegistry(), horizon_min=90)
    assert r.horizon == 90 and len(ps) == 1  # the unknown card is not given to the LLM
    p = ps[0]
    assert p.rule_id == CARD_RULE + "vent_max" and p.text == CARD["quote"]
    text = format_doctrine_context(ps)
    msgs = build_brief_messages("situation", ps)
    assert "RÈGLES RECONNUES APPLICABLES" in msgs[1]["content"] and f"- [{p.citation_id}] {p.query}" in msgs[1]["content"]
    assert "RÈGLES RECONNUES" not in build_brief_messages("situation", [])[1]["content"]
    assert f"[{p.citation_id}]" in text and "Règle applicable à ce feu" in text and "33.4 > 27 (H+2)" in text


def test_no_cards_method_or_failure_gives_nothing():
    assert card_passages(object(), {}, CitationRegistry()) == []

    class Boom:
        def cards(self, *a):
            raise RuntimeError("x")

    assert card_passages(Boom(), {}, CitationRegistry()) == []
