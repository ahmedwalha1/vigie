"""Cards x facts -> applies / unknown / not_applicable. Code only, no LLM.

facts = list of rows (dicts of vocabulary terms -> value), e.g. one row per forecast hour and one per exposed place.
A condition holds if some row satisfies it; an {"each": [...]} group holds if ONE row satisfies all of it.
Three-valued (Kleene): a missing value gives unknown, never false.
"""
from pathlib import Path

import yaml

from .schema import Card, Condition, Same

APPLIES, UNKNOWN, NA = "applies", "unknown", "not_applicable"
CARDS = Path(__file__).parent / "cards"
OPS = {">": lambda x, v: x > v, "<": lambda x, v: x < v, ">=": lambda x, v: x >= v, "<=": lambda x, v: x <= v,
       "==": lambda x, v: x == v,
       "any_in": lambda x, v: bool(set(x if isinstance(x, list) else [x]) & set(v if isinstance(v, list) else [v]))}


def _cond(c: Condition, row: dict) -> bool | None:
    x = row.get(c.term)
    return None if x is None else OPS[c.op](x, c.value)


def _all(vals: list[bool | None]) -> bool | None:
    return False if False in vals else None if None in vals else True


def _any(vals: list[bool | None]) -> bool | None:
    return True if True in vals else None if None in vals or not vals else False


def evaluate(card: Card, rows: list[dict]) -> tuple[str, list[int]]:
    """Status and the rows that make the card apply (for the citation: which hour, which place)."""
    if not card.when:
        return APPLIES, []  # principle: shown when its tags fit the request
    parts, hits = [], set()
    for w in card.when:
        conds = w.each if isinstance(w, Same) else [w]
        rel = [i for i, r in enumerate(rows) if any(c.term in r for c in conds)]  # a place row says nothing about the weather
        per_row = {i: _all([_cond(c, rows[i]) for c in conds]) for i in rel}
        parts.append(_any(list(per_row.values())))
        hits |= {i for i, v in per_row.items() if v}
    res = _all(parts)
    return (APPLIES, sorted(hits)) if res else (UNKNOWN, []) if res is None else (NA, [])


def load_cards(reviewed_only: bool = False) -> list[Card]:
    cards = [Card.model_validate(yaml.safe_load(f.read_text(encoding="utf-8"))) for f in sorted(CARDS.glob("*.yaml")) if not f.name.startswith("_")]
    return [c for c in cards if c.status == "reviewed" or not reviewed_only]


def match(rows: list[dict], cards: list[Card] | None = None, cap: int = 12, principles: bool = False) -> list[dict]:
    """Conditional cards that apply or are unknown, then the cards they `require` (one hop); applies first, capped."""
    cards = load_cards() if cards is None else cards
    by_id = {c.id: c for c in cards}
    out = {}
    for c in cards:
        if not c.when and not principles:
            continue
        status, hit = evaluate(c, rows)
        if status != NA:
            out[c.id] = {"card": c, "status": status, "rows": hit, "via": None}
    for r in list(out.values()):
        for link in r["card"].links:
            if link.type == "requires" and link.to in by_id and r["status"] == APPLIES and out.get(link.to, {}).get("status") != APPLIES:
                out[link.to] = {"card": by_id[link.to], "status": APPLIES, "rows": [], "via": r["card"].id}
    ranked = sorted(out.values(), key=lambda r: (r["status"] != APPLIES, r["via"] is not None, r["card"].id))
    return ranked[:cap]
