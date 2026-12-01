"""Cards that apply to a Vigie situation, as plain data for an API: by code only, no LLM, no network."""
from .adapter import rows as card_rows
from .brief import missing, section, why
from .match import APPLIES, match


def applicable(situation: dict) -> dict:
    rows = card_rows(situation)
    cards = []
    for i, r in enumerate(match(rows), 1):
        c = r["card"]
        applies = r["status"] == APPLIES
        cards.append({
            "citation_id": f"C{i}", "id": c.id, "applies": applies, "reviewed": c.status == "reviewed",
            "statement": c.statement, "doc": c.source.doc, "page": c.source.page, "quote": " ".join(c.source.quote.split()),
            "action": c.action if applies and c.status == "reviewed" else None,  # a draft card's action is LLM wording: not shown
            "why": why(c, rows, r["rows"]) if applies else "", "via": r["via"],
            "missing": [] if applies else missing(c, rows),
        })
    return {"cards": cards, "markdown": section(rows)[0]}
