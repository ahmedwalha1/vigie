"""Mechanical checks on candidate cards. No LLM: a card is only as trusted as these checks."""
import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from .schema import Card, Condition, Same

TERMS = yaml.safe_load((Path(__file__).parent / "vocabulary.yaml").read_text(encoding="utf-8"))["terms"]
NUM = re.compile(r"(?:(?<![\w)])([-−])\s?)?\d+(?:[.,]\d+)?")  # a minus is kept ("-5 °C" ≠ "+ 5 °"), a range dash "20-50" is not


def norm(text: str) -> str:
    text = text.replace("’", "'").replace(" ", " ").replace("*", "")
    text = re.sub(r"[•▪●◦➢◊]", " ", text)  # bullets: a quote may skip them
    text = re.sub(r"-\s*\n\s*", "", text)  # hyphenated line breaks
    return re.sub(r"\s+", " ", text).strip().lower()


def numbers(text: str) -> set[str]:
    return {re.sub(r"[−-]\s?", "-", m.group(0)).replace(",", ".") for m in NUM.finditer(text)}


def check(raw: dict, pages: dict[int, str], seen_ids: set[str], terms: dict = TERMS) -> tuple[Card | None, list[str]]:
    """Return (card, warnings) or (None, errors)."""
    try:
        card = Card.model_validate(raw)
    except ValidationError as e:
        return None, [f"schema: {err['loc']} {err['msg']}" for err in e.errors()]
    errors, warnings = [], []
    if card.id in seen_ids:
        errors.append("duplicate id")
    page = pages.get(card.source.page)
    if page is None:
        errors.append(f"page {card.source.page} not in document")
    elif norm(card.source.quote) not in norm(page):
        errors.append("quote is not verbatim on the cited page")
    q = numbers(card.source.quote)
    if numbers(card.statement) - q:
        errors.append(f"statement numbers not in quote: {sorted(numbers(card.statement) - q)}")
    if numbers(card.action) - q:
        errors.append(f"action numbers not in quote: {sorted(numbers(card.action) - q)}")
    for c in card.conditions():  # "pente 50 %" read as degrees: same quantity, other unit
        q_n = norm(card.source.quote)
        if (c.term == "slope_deg" and isinstance(c.value, (int, float)) and re.search(rf"(?<![\d.,]){c.value:g}\s*%", q_n)
                and not re.search(rf"(?<![\d.,]){c.value:g}\s*°(?!\s*c)", q_n)):  # "pente > 30°, hygrométrie < 30%" stays in degrees
            c.term = "slope_pct"
            warnings.append(f"slope {c.value} is in % in the quote: term set to slope_pct")
    kept = []  # a bad condition is dropped (with a warning), not the card; a same-hour group goes whole
    for w in card.when:
        bad = [_bad(c, card.source.quote, terms) for c in (w.each if isinstance(w, Same) else [w])]
        if any(bad):
            warnings += [f"condition dropped: {b}" for b in bad if b]
        else:
            kept.append(w)
    card.when = kept
    if re.search(r"\bmax|ne (doit|doivent) pas d[ée]passer|ne pas d[ée]passer|\bau plus\b|\bau maximum\b", norm(card.source.quote)):
        # "vent max 27 km/h", "ne doit pas dépasser 50 %": the card is about the limit being exceeded
        for c in card.conditions():
            if c.op in ("<", "<="):
                c.op = ">" if c.op == "<=" else ">="
                warnings.append(f"maximum limit: {c.term} turned into {c.op} {c.value} (applies when exceeded)")
    contradictory = _empty_intervals(card.conditions())
    if contradictory:  # "< 15 ... >= 30": a classification table, not one rule
        card.when = [w for w in card.when if not any(c.term in contradictory for c in (w.each if isinstance(w, Same) else [w]))]
        warnings.append(f"contradictory bounds on {sorted(contradictory)} dropped (a table, not a rule)")
    if len(card.statement.split()) < 9 and re.match(r"(lorsque|si|quand|en |dès|au-delà)", norm(card.statement)):
        card.statement = " ".join(card.source.quote.split())  # the doctrine's own sentence is complete and needs no check
        warnings.append("statement was a fragment (only the condition): replaced by the quote")
    if len(card.source.quote.strip()) < 40 and not re.search(r"\b(doi[tv]|ne |n'|est|sont|peu[tv]|interdit|limit|faut|convient)", norm(card.source.quote)):
        warnings.append("spec-sheet line (short quote without a verb): low review priority")
    if card.kind == "threshold" and not numbers(card.statement):
        card.kind = "rule"
        warnings.append("kind threshold without a number: set to rule")
    return (None, errors) if errors else (card, warnings)


def _empty_intervals(conds: list[Condition]) -> set[str]:
    """Numeric terms whose bounds cannot all hold at once."""
    lo: dict[str, float] = {}
    hi: dict[str, float] = {}
    for c in conds:
        if isinstance(c.value, bool) or not isinstance(c.value, (int, float)):
            continue
        if c.op in (">", ">="):
            lo[c.term] = max(lo.get(c.term, float("-inf")), c.value)
        elif c.op in ("<", "<="):
            hi[c.term] = min(hi.get(c.term, float("inf")), c.value)
    return {t for t in lo if t in hi and lo[t] >= hi[t]}


def _bad(c: Condition, quote: str, terms: dict) -> str | None:
    """Why a condition cannot be kept, or None."""
    if c.term not in terms:
        return f"unknown term {c.term} (add it to vocabulary.yaml if the doctrine needs it)"
    if terms[c.term].get("quote_rx") and not re.search(terms[c.term]["quote_rx"], norm(quote)):
        return f"{c.term}: the quote does not mention it"
    if terms[c.term].get("not_rx") and re.search(terms[c.term]["not_rx"], norm(quote)):
        return f"{c.term}: the quote is about something else ({re.search(terms[c.term]['not_rx'], norm(quote)).group(0)})"
    allowed = terms[c.term].get("values")
    vals = c.value if isinstance(c.value, list) else [c.value]
    if allowed and any(v not in allowed for v in vals):
        return f"value {c.value} not allowed for {c.term}"
    if allowed and not any(isinstance(v, bool) or norm(str(v)) in norm(quote) for v in vals):
        return f"{c.term} {c.op} {c.value} not supported by the quote"
    if not allowed and not isinstance(c.value, (int, float)):
        return f"{c.term} needs a number, got {c.value!r}"
    if not allowed and f"{c.value:g}" not in numbers(quote):  # "> 0", ">= -999": filler; a project threshold is added in review
        return f"threshold {c.term} {c.op} {c.value} not in the quote"
    t = terms[c.term]
    if allowed:
        return None
    if c.op == "==":
        return f"{c.term} == {c.value}: a measurement takes <, >, <= or >="
    lo, hi = t.get("range", [float("-inf"), float("inf")])
    if not lo <= c.value <= hi:
        return f"{c.term} {c.value} outside {lo}..{hi}: another quantity"
    num = re.escape(f"{c.value:g}").replace(r"\.", "[.,]")
    if t.get("unit_rx") and not re.search(rf"(?<![\d.,]){num}\s*(?:{t['unit_rx']})", norm(quote).replace("−", "-")):
        return f"{c.term} {c.value}: the quote does not give it in {t['unit']}"
    return None
