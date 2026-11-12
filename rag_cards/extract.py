"""Local LLM extraction of candidate cards (Ollama structured output), in two steps:
1. one call per section window: the cards' quote, statement and action (the model is good at this);
2. one short call per card: the conditions its quote states (alone with the term meanings, the model maps numbers far better).
The hourly-weather conditions of one quote go into one same-hour group by code. Output is untrusted until validate.py passes it."""
import json
import re
import time

import httpx

from . import pdf_pages
from .schema import Card, Condition
from .search import LLM_CTX, OLLAMA
from .validate import TERMS

MODEL = "qwen3.5:4b"
WINDOW = 6000  # chars of section text per call (~1.8k tokens)
CUES = re.compile(r"\b(doit|doivent|il convient|interdit|impérativement|jamais|obligatoire|systématiquement|au minimum|au moins|"
                  r"dès que|lorsque|si le|si la|en cas de|ne pas|proscrit|favoris\w+)\b|\d+\s?(%|km/h|°C|m\b|mètres|minutes)", re.I)

EXAMPLE = {"cards": [{
    "id": "ege_conditions_favorables", "kind": "rule",
    "source": {"doc": "GDO-Feux-Forets-Espaces-Naturels", "page": 79,
               "quote": "fortes températures (> à 35°C à l'ombre) ; vent faible ou peu prononcé (20 à 50km/h) ; taux d'hygrométrie inférieur à 30%"},
    "statement": "Risque d'embrasement généralisé éclair quand la température dépasse 35 °C, l'hygrométrie est sous 30 % et le vent entre 20 et 50 km/h.",
    "action": "Signaler le risque d'EGE aux chefs de secteur ; éviter d'engager des personnels en fond de talweg.",
    "caveats": "La végétation et le relief aggravent le risque.", "needs_local_data": []}]}

PROMPT = """You extract operational rule cards from a French wildfire doctrine document, for a planning cell that advises the incident commander.
Extract ONLY concrete rules, thresholds or principles a planning cell can apply to a real forest fire. Skip definitions, history, organisation charts, training, equipment inventories, aircraft or vehicle specifications and maintenance, and radio frequencies. Most sections give zero or one card: return {{"cards": []}} when unsure.
Rules:
- One card per rule: the thresholds of one rule stay together in one card.
- source.quote: copy 1-2 sentences VERBATIM from ONE page of the text below (no paraphrase, keep the original spelling). source.page = the [p.N] marker of that page. source.doc = "{doc}".
- statement and action: French, one sentence each. Every number in statement must appear in the quote. Never invent numbers.
- kind: "rule" (if situation then do), "threshold" (a numeric limit), "principle" (always true, no condition).
- id: snake_case, descriptive, unique.
Example output for another page:
{example}

Section: {header}
Text:
{text}"""

CONDITIONS = """A French wildfire doctrine sentence is quoted below. List the conditions on the FIRE SITUATION that this sentence states, using ONLY these terms and only with their meaning:
{terms}
Rules: every number you use must be written in the sentence; a number about an aircraft, a vehicle, a delay, a flame or a product is NOT one of these terms; if the sentence states no such condition, return {{"when": []}}.
Sentence: "{quote}"
"""


def _chat(prompt: str, schema: dict, max_tokens: int) -> dict | None:
    r = httpx.post(f"{OLLAMA}/api/chat", timeout=900, json={
        "model": MODEL, "messages": [{"role": "user", "content": prompt}], "format": schema, "stream": False,
        "think": False, "options": {"num_ctx": LLM_CTX, "temperature": 0, "num_predict": max_tokens}}).json()
    try:
        return json.loads(r["message"]["content"])
    except (KeyError, json.JSONDecodeError):  # truncated or failed output
        return None


def _card_schema() -> dict:
    item = Card.model_json_schema()
    defs = item.pop("$defs")
    for k in ("status", "tags", "links", "when"):
        item["properties"].pop(k)
    item["required"] = list(item["properties"])
    return {"type": "object", "$defs": defs, "required": ["cards"], "properties": {"cards": {"type": "array", "items": item}}}


WHEN_SCHEMA = {"type": "object", "required": ["when"], "properties": {"when": {"type": "array", "items": Condition.model_json_schema()}}}


VERIFY = ("Phrase de doctrine feux de forêts : « {quote} »\n"
          "Condition proposée : {term} ({note}) {op} {value}\n"
          "Cette condition décrit-elle exactement une situation du feu que la phrase énonce, avec le même sens et la même grandeur ? "
          "Réponds uniquement par oui ou non.")


def verified(quote: str, cond: dict) -> bool:
    """Step 3: a yes/no check of one condition against its quote. On the 24 audited pilot cards it removed 2 of the
    3 wrong-meaning conditions and 2 loose readings (crosswind taken as mean wind, "20 à 50 km/h" as "<= 50")."""
    note = TERMS.get(cond.get("term"), {}).get("note", "")
    r = httpx.post(f"{OLLAMA}/api/chat", timeout=120, json={
        "model": MODEL, "stream": False, "think": False, "options": {"num_ctx": LLM_CTX, "temperature": 0, "num_predict": 3},
        "messages": [{"role": "user", "content": VERIFY.format(quote=quote, note=note, **{k: cond.get(k) for k in ("term", "op", "value")})}]})
    return r.json()["message"]["content"].strip().lower().startswith("oui")


ACTION_CHECK = ("Phrase de doctrine : « {quote} »\nAction proposée : « {action} »\n"
                "Cette action découle-t-elle directement de la phrase, sans rien ajouter que la phrase ne dise ? Réponds uniquement par oui ou non.")


def action_supported(quote: str, action: str) -> bool:
    """Step 4: the action is the LLM's wording; keep it only if it follows from the quote. On the 30 cards with conditions
    it refused 5 invented or empty actions and missed 1 (Claude's reading, 2026-11-05)."""
    if not action.strip():
        return False
    r = httpx.post(f"{OLLAMA}/api/chat", timeout=120, json={
        "model": MODEL, "stream": False, "think": False, "options": {"num_ctx": LLM_CTX, "temperature": 0, "num_predict": 3},
        "messages": [{"role": "user", "content": ACTION_CHECK.format(quote=" ".join(quote.split()), action=action)}]})
    return r.json()["message"]["content"].strip().lower().startswith("oui")


def conditions(quote: str, terms: str) -> list[dict]:
    """Steps 2-3: the quote's conditions, each verified; hourly terms in one same-hour group (thresholds of one sentence co-occur)."""
    out = _chat(CONDITIONS.format(terms=terms, quote=quote), WHEN_SCHEMA, 300) or {"when": []}
    conds = [c for c in out["when"] if isinstance(c, dict) and verified(quote, c)]
    hourly = [c for c in conds if TERMS.get(c.get("term"), {}).get("per") == "hour"]
    rest = [c for c in conds if c not in hourly]
    return ([{"each": hourly}] if len(hourly) > 1 else hourly) + rest


def reverify(stem: str) -> tuple[int, int]:
    """Apply steps 3-4 to candidates extracted before they existed; returns (conditions removed, actions blanked).
    Already checked cards (`checked` flag) are skipped."""
    path = pdf_pages.WORK / "candidates" / f"{stem}.jsonl"
    rows, removed, blanked = [json.loads(line) for line in path.open(encoding="utf-8")], 0, 0
    for row in rows:
        for c in row["cards"]:
            if c.get("checked"):
                continue
            quote, kept = c.get("source", {}).get("quote", ""), []
            for w in c.get("when", []):
                conds = w["each"] if "each" in w else [w]
                ok = [x for x in conds if verified(quote, x)]
                removed += len(conds) - len(ok)
                kept += [{"each": ok}] if "each" in w and len(ok) > 1 else ok
            c["when"] = kept
            if c.get("action") and not action_supported(quote, c["action"]):
                c["action"], blanked = "", blanked + 1
            c["checked"] = True
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return removed, blanked


def _windows(section: dict) -> list[str]:
    out, cur = [], ""
    for b in section["blocks"]:
        part = f"[p.{b['page']}] {b['text'].strip()}\n"
        if cur and len(cur) + len(part) > WINDOW:
            out.append(cur)
            cur = ""
        cur += part
    return out + [cur] if cur else out


def _terms() -> str:
    return "\n".join(f"  - {t} [{v.get('unit') or ', '.join(map(str, v.get('values', [])))}]: {v.get('note', '')}"
                     for t, v in TERMS.items())


def extract(stem: str, title: str) -> None:
    """Resumable: windows already in work/candidates/<stem>.jsonl are skipped."""
    sections = json.loads((pdf_pages.WORK / "sections" / f"{stem}.json").read_text(encoding="utf-8"))
    out = pdf_pages.WORK / "candidates" / f"{stem}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["section"], r["window"]) for r in map(json.loads, out.open(encoding="utf-8"))} if out.exists() else set()
    schema, terms, example = _card_schema(), _terms(), json.dumps(EXAMPLE, ensure_ascii=False)
    calls, t0 = 0, time.time()
    with out.open("a", encoding="utf-8") as f:
        for s in sections:
            text = "\n".join(b["text"] for b in s["blocks"])
            if len(text) < 200 or len(CUES.findall(text)) < 2:  # no rule wording: chunks only
                continue
            for w, window in enumerate(_windows(s)):
                if (s["id"], w) in done:
                    continue
                prompt = PROMPT.format(doc=stem, example=example, header=" > ".join([title, *s["path"]]), text=window)
                cards = [c for c in (_chat(prompt, schema, 2048) or {"cards": []})["cards"] if isinstance(c, dict)]
                for c in cards:
                    c.setdefault("source", {})["section"] = " > ".join(s["path"])
                    c["when"] = conditions(c["source"].get("quote", ""), terms)
                    if not action_supported(c["source"].get("quote", ""), c.get("action", "")):
                        c["action"] = ""  # the brief then shows the doctrine's own sentence only
                    c["checked"] = True
                f.write(json.dumps({"section": s["id"], "window": w, "cards": cards}, ensure_ascii=False) + "\n")
                f.flush()
                calls += 1 + len(cards)
    print(f"{stem}: {calls} calls in {time.time() - t0:.0f} s")
