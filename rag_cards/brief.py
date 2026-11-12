"""Matched cards -> the brief's "Doctrine applicable" section, in French, by code only (no LLM: no number can be invented).
Each card: statement, action, the facts that triggered it (hour or place, measured value vs threshold), and a [Cn] citation."""
from .match import APPLIES, match
from .schema import Card
from .validate import TERMS


def _fact(row: dict) -> str:
    return f"H+{row['_hour']}" if "_hour" in row else str(row.get("_finding", "lieu"))


def why(card: Card, rows: list[dict], hit_rows: list[int]) -> str:
    """'vent moyen 33.4 > 27 (H+3)': the first triggering row, values from the data, thresholds from the doctrine."""
    if not hit_rows:
        return ""
    r = rows[hit_rows[0]]
    parts = [f"{TERMS[c.term]['fr']} {r[c.term]:g} {c.op} {c.value:g}" if isinstance(r.get(c.term), (int, float)) and not isinstance(r.get(c.term), bool)
             else f"{TERMS[c.term]['fr']} = {r.get(c.term)}" for c in card.conditions() if c.term in r]
    more = f", et {len(hit_rows) - 1} autre(s)" if len(hit_rows) > 1 else ""
    return f"{', '.join(parts)} ({_fact(r)}{more})"


def missing(card: Card, rows: list[dict]) -> list[str]:
    seen = {k for r in rows for k in r}
    return sorted({TERMS[c.term]["fr"] for c in card.conditions() if c.term not in seen})


def section(rows: list[dict], cards: list[Card] | None = None, cap: int = 12) -> tuple[str, list[dict]]:
    """Markdown section and its citations ({citation_id, doc, page, quote, card})."""
    results = match(rows, cards, cap=cap)
    cites, applies, unknown = [], [], []
    for r in results:
        c = r["card"]
        cid = f"C{len(cites) + 1}"
        cites.append({"citation_id": cid, "doc": c.source.doc, "page": c.source.page, "quote": c.source.quote, "card": c.id})
        draft = " (fiche non relue)" if c.status != "reviewed" else ""
        quote = " ".join(c.source.quote.split())
        where = f" ({c.source.section.split(' > ')[-1]})" if c.source.section else ""  # which aircraft, which phase
        if r["status"] == APPLIES:  # the doctrine is the verbatim quote; the action is the tool's wording, to validate
            reason = f"Déclenché par : {why(c, rows, r['rows'])}." if r["rows"] else (f"Requis par {r['via']}." if r["via"] else "")
            applies.append(f"- **{c.statement}** {reason} [{cid}]{draft}\n  - Doctrine{where} : « {quote} »" + (f"\n  - Piste d'action (relue) : {c.action}" if c.action and c.status == "reviewed" else ""))
            # a draft card's action is LLM wording: two automatic checks (yes/no, new-term) could not separate added content from
            # fair paraphrase, so only the verbatim doctrine is shown until a person reviews the card
        else:
            unknown.append(f"- {c.statement} — données manquantes : {', '.join(missing(c, rows)) or 'à préciser'} [{cid}]{draft}")
    out = ["### Doctrine applicable (aide à la décision)", ""]
    out += applies or ["- Aucune règle conditionnelle déclenchée par les données disponibles."]
    if unknown:
        out += ["", "**À vérifier sur le terrain** (la règle peut s'appliquer, la donnée manque) :", *unknown]
    out += ["", "Sources : " + " ; ".join(f"[{c['citation_id']}] {c['doc']} p.{c['page']}" for c in cites)]
    return "\n".join(out), cites
