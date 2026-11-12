# Doctrine engine: technical design (draft, 2026-11-02)

Status: proposal. It is not in doc 05 yet. Sections marked **DECIDE** need your answer before code is written.
Builds on `docs/rag-rule-cards-draft.md` (card idea) and the plan for `rag_cards/` (corpus, local only).
All numbers below that come from Rebaute refer to incident `81b44036…`, `situation.json`.

---

## 1. What the engine must do

| Need | Who consumes it | Hard constraint |
|---|---|---|
| Give each finding the doctrine that applies to it, with doc and page | brief, findings panel | deterministic, < 50 ms, no LLM |
| Answer free chat questions from doctrine | chat | p50 retrieval < 300 ms, cites a page |
| Let the LLM write a SAOIECL brief from facts plus doctrine | brief | the LLM never computes numbers or invents doctrine |
| Prove each line of the output | officer | every number traces to a fact, every recommendation to a card |

Non-goals for v1: spatial reasoning inside cards (code already does it in analyses), multi-user, OCR, vLLM.

Machine: RTX 4050 6 GB (about 4.4 GB free), 34 GB RAM, everything local.

---

## 2. Architecture

```
OFFLINE (once per corpus change, can run overnight)
 registry.yaml ─► pdf_pages.parse ─► pages/<stem>.json  (real PDF page numbers)
                                        │
                     ┌──────────────────┴───────────────────┐
                     ▼                                      ▼
              chunks.py (≈800 chars)                extract.py (Ollama, JSON schema)
                     │                                      │ candidates.jsonl (untrusted)
           ┌─────────┴─────────┐                            ▼
           ▼                   ▼                     validate.py (mechanical)
      bm25.json          dense.npy (bge-m3)                 │ cards/<stem>.yaml  status: draft
                                                            ▼
                                                     human review ─► status: reviewed

ONLINE (per incident run / per chat turn)
 situation.json ─► match(situation, cards) ─► CardHits ─► bind to findings ─► facts + cards
                                                                              │
 chat question ─► prefilter(meta) ─► BM25 ∥ dense ─► RRF ─► chunks ──────────┤
                                                                              ▼
                                                        prompt (≈3k tokens) ─► Ollama
                                                                              ▼
                                                     output validator ─► accept | retry once | drop + flag
```

Two retrieval paths on purpose:
- **Cards** are deterministic: code decides whether a rule applies. This is the brief's main source.
- **Chunks** are fuzzy: they serve chat and the doctrine the cards don't cover yet. They are never used to make a recommendation in the brief without a card (see §8).

---

## 3. Card schema v2: what the draft gets wrong

The current `rag_cards/schema.py` (`Condition{path, op, value}`, all conditions ANDed) has five holes. They show up on real data.

### 3.1 Conditions on the same row (the EGE bug)
`weather.hourly[*].temp_c > 35` AND `weather.hourly[*].rh_pct < 30` are evaluated independently. The card fires if it is 36 °C at 15:00 and 28 % RH at 05:00, which is not what page 79 says. The conditions must hold **in the same hour**.

Fix: an `each` block. Every condition inside it is checked against the **same row** of one array.

```yaml
when:
  - each: weather.hourly          # some row must satisfy all of:
    all:
      - {field: temp_c, op: ">", value: 35}
      - {field: rh_pct, op: "<", value: 30}
      - {field: wind_kmh, op: between, value: [20, 50]}
```

### 3.2 Quantifier
"Some hour" and "every hour" are different rules. `each` defaults to `any`; add `quant: any | all | count_ge` (with `n`).

### 3.3 Time window
The weather from H+10 does not matter for a decision about the next hour. Rows carry `t_min` (weather), `hour` (fuel, slope), or `eta_min` (findings). Add `window_min: [lo, hi]` on `each`, relative to t0. Default `[0, horizon]` from `config.yaml` (no new magic number).

### 3.4 Two scopes: situation and finding
Card 2 in the draft used `findings[kind=exposure].eta_min` with an op `none_within_min`. Neither exists in the schema or the validator. Split instead:
- `when`: situation-level. Does the rule apply to this fire at all?
- `where`: finding-level filter. Which findings does it attach to? (`kind`, `severity_ge`, `eta_le`, `details.<field>`)

```yaml
applies_to: [dead_end, single_access]
when:  [...]                                   # fire-wide gate
where: {severity_ge: medium, eta_le: 120}      # each finding that passes gets the card
```

### 3.5 Missing data is not "false"
In Rebaute, `weather.rh_minima` is `[]`, and Open-Meteo can fail. A condition on absent data must return **unknown**, not false. Three-valued result per card:

| Result | Meaning | Shown to LLM? | Shown to officer? |
|---|---|---|---|
| `applies` | every condition true | yes | yes, with the card |
| `unknown` | none false, at least one unknown | no | yes: « à vérifier : donnée manquante X » |
| `not_applicable` | at least one false | no | only in the debug trace |

This is Kleene logic: AND = min(true > unknown > false). It is ten lines of code and prevents silent misses.

### 3.6 Final schema (proposed)

```python
class Cond(BaseModel):            # leaf
    field: str                    # relative to the row, or a dotted path at top level
    op: Literal[">", "<", ">=", "<=", "==", "!=", "between", "any_in", "nonempty", "empty"]
    value: Any = None

class Each(BaseModel):            # same-row group
    each: str                     # array path: weather.hourly, fuel.head_path_classes, terrain.front_slope_by_hour
    quant: Literal["any", "all", "count_ge"] = "any"
    n: int = 1
    window_min: tuple[float, float] | None = None
    all: list[Cond]

class Where(BaseModel):
    severity_ge: Literal["low", "medium", "high", "critical"] | None = None
    eta_le: float | None = None
    details: list[Cond] = []

class Card(BaseModel):            # unchanged fields omitted: id, status, source, kind, statement, action, caveats, links
    applies_to: list[str]
    when: list[Cond | Each] = []
    where: Where = Where()
    authority: Literal["national", "departmental", "training", "retex"]   # copied from registry, used in ranking
    threshold_origin: Literal["doctrine", "project"] = "doctrine"          # project = a value we chose (e.g. 60 min)
```

`threshold_origin: project` makes card 2's 60 min visible as our choice, and the validator stops warning about it only when it is set.

### 3.7 The EGE card in v2, run on Rebaute

```yaml
id: ege_flashover_conditions
applies_to: [thalweg]
when:
  - each: weather.hourly
    window_min: [0, 720]
    all:
      - {field: temp_c, op: ">", value: 35}
      - {field: rh_pct, op: "<", value: 30}
  - each: fuel.head_path_classes
    all: [{field: fuel_class, op: any_in, value: [shrub_garrigue, forest_conifer]}]
where: {eta_le: 120}
```

Rebaute: max temp 17.0 °C, min RH 44 % → the first `each` is false → `not_applicable`. Same verdict as the video, now for the right reason.

The wind clause (20–50 km/h) from the quote is left out on purpose: the doctrine says "favorisant", and the forecast 25–33 km/h would match anyway. **DECIDE 1:** keep favouring conditions as hard gates, or only temp + RH as gates and the rest in `caveats`?

---

## 4. Matcher

Pure function, in the same style as `cell/` analyses:

```python
def match(situation: dict, cards: list[Card], horizon_min: float) -> list[CardHit]
CardHit = {card_id, verdict: applies|unknown|not_applicable, missing: [path], finding_ids: [...], first_eta_min, why: [str]}
```

Algorithm per card, O(cards × rows):
1. Evaluate `when` with three-valued logic. `why` records each condition with its observed value (e.g. `temp_c max 17.0 > 35 → false`). That trace is what the officer sees on « pourquoi ? ».
2. If `applies`, collect findings with `kind ∈ applies_to` that pass `where`. A card with an empty finding list after `where` is downgraded to `not_applicable` (it applies to the fire but to nothing the officer must act on now).
3. `first_eta_min` = min eta of bound findings. It drives ordering.

Then across cards:
4. **Links, one hop.** `requires` pulls the target card in, even if its own `when` is false, flagged `via: requires`. `refines` replaces the general card when both apply. `conflicts_with` keeps both and adds a « doctrine divergente » flag for the officer. `supersedes` is resolved offline (the old card is never loaded).
5. **Rank:** `(severity of worst bound finding, first_eta_min, authority, kind=principle first)`.
6. **Cap:** top `doctrine.max_cards` (new key in `config.yaml`, suggest 8) go to the LLM. All hits stay in the trace.

Cost: a few hundred cards × 14 weather rows + 1,900 findings is well under 50 ms in plain Python. No index needed.

### 4.1 Binding to findings at scale
Rebaute has 660 exposure findings, 897 thalweg crossings and 822 road cuts. Citing a card on each would flood the brief. The card is cited **once**, with aggregates computed by code:

```json
{"card_id": "safety_escape_route_defined", "n_findings": 318, "first_eta_min": 0.0,
 "examples": ["access:dead_end:deadend_2637", "..."]}   // top 3 by (severity, eta)
```

The LLM gets the aggregate and the three examples, never 318 rows.

---

## 5. Chunk retrieval (chat and fallback)

You asked to filter documents and chunks **before** retrieval. The filter is on metadata, so the scorer only sees eligible chunks.

1. **Prefilter** (boolean mask over a numpy array of chunk metadata):
   - `tier ∈ {1, 2}` by default; tier 3 only if the question names it, or if the result set is empty.
   - `doc` not superseded (ONO 2020 is out).
   - Optional `kinds` tag: chunks inherit the `applies_to` kinds of cards extracted from the same page. A chat question about dead ends pre-ranks pages that already produced dead-end cards.
2. **Score in parallel:**
   - BM25 on French-normalised tokens (lowercase, accents kept, acronyms kept whole: COS, DFCI, PEI, GIFF, EGE). About 30 lines, no dependency.
   - Dense: bge-m3 via Ollama `/api/embed`, cosine on a normalised `float32` matrix. The query embedding takes about 40–80 ms on GPU (estimate, to be measured).
3. **Fuse** with reciprocal rank fusion, `k = 60`, top 20 from each.
4. **Dedup by page**: keep the best chunk per `(doc, page)`, because the page is the citation.
5. Return top `k = 5`.

Size: about 1,000 tier-1/2 pages → about 3–4k chunks → 1024-d float32 = 16 MB. Brute force is fine. `ponytail:` move to an ANN index only above about 100k chunks.

**Reranker:** none in v1. The old gte reranker cost 313 ms per question. Add it only if the eval (§10) shows a recall@5 gain above about 5 points.

**Why no Qdrant:** it holds a single-process lock, which is already a pitfall in CLAUDE.md, and at this size it buys nothing.

---

## 6. Citation ids

Today `DoctrinePassage.citation_id` is `D1, D2…`, numbered per saved report (commit f637115 made it stable within a report).

Proposal: a **stable source key** plus the existing display number.

| Source | `source_key` (stable across runs) | Display |
|---|---|---|
| card | `card:ege_flashover_conditions` | `D3` |
| chunk | `doc:GDO-Feux-Forets:p79:c2` | `D4` |

The brief and chat keep showing `D3`. The validator, exports and the eval use `source_key`. This adds two fields (`source_key`, `page`) and `kind: card|chunk` to `DoctrinePassage`.

**DECIDE 2:** this changes doc 05. OK to add `source_key`, `page`, `kind`, `verdict_trace` to `DoctrinePassage`?

---

## 7. Prompt contract

The LLM gets three blocks and returns JSON (Ollama `format` = JSON schema, so no free-form parsing).

```
[FAITS]   F1  Surface à H+1 : 2 402 ha                         (code-formatted string, never a raw float)
          F2  Premier ERP atteint : Mairie de Jonquières, H+2 h 06
          F3  Impasses atteintes : 318 (première à H+0)
[DOCTRINE] D3 [card:safety_escape_route_defined] GDO FDF p.84
          « …de définir un chemin et une zone de repli en cas de difficulté… »
          Action : vérifier qu'un repli existe avant que le front coupe l'accès.
[CONSIGNE] Rédige S, A, O, I, E, C, L. Chaque phrase cite ses faits [F#] et, si elle recommande, une doctrine [D#].
```

Output schema:

```json
{"sections": {"S": [{"text": "…", "facts": ["F1"], "doctrine": []}], "O": [...], "...": []}}
```

Rules enforced by the schema and the validator, not by asking nicely:
- Facts are preformatted by code with units and French number formatting. The model copies strings; it does not compute.
- Every sentence has a `facts` list. A sentence that recommends must have a non-empty `doctrine` list.

---

## 8. Output validator

The existing `cell/llm/validate.py` checks some of this. The extended checks, per sentence:

| Check | Fails when | Action |
|---|---|---|
| numbers ⊆ facts | a number in `text` is not in the cited facts' strings (after FR normalisation: `2 402` = `2402`, `2,4` = `2.4`) | reject the sentence |
| ids exist | `F#`/`D#` not in the prompt | reject |
| recommendation needs doctrine | imperative or modal verbs (« il faut », « engager », « évacuer », « prévoir »…) and `doctrine == []` | reject |
| card verdict | it cites a card whose verdict is not `applies` | reject |
| hours | `H+x` in the text does not match a cited fact | reject |

On any reject: **one** retry with the error list appended. If it still fails, the sentence is dropped and the section shows « phrase retirée : non vérifiable » so the officer sees the gap. No silent fixes.

The recommendation detector is a word list, so it will miss some. `ponytail:` word list; replace it with a classifier only if the eval shows misses.

---

## 9. Budget on this laptop

| Stage | Budget | Basis |
|---|---|---|
| match + bind | < 50 ms | pure Python, see §4 |
| chunk retrieval | < 300 ms p50 | BM25 ~ms + 1 embed call + numpy |
| prompt | ≈ 3k tokens in | 15 facts + 8 cards × ~200 tokens + instructions |
| generation | ≈ 600–900 tokens out | 7 sections |
| model | must fit fully on GPU | qwen2.5:7b Q4 at 4k ctx is about 5 GB → partial CPU offload on 4.4 GB free. A 3–4B model fits. **To measure** (plan step 7). |

The step 7 benchmark decides the model. Until it is measured, I am not claiming a speed.

---

## 10. Evaluation

Three suites, each with a pass bar set before the run:

1. **Matcher** (pytest, no model): hand-built situations, one per card, including the traps: hot hour and dry hour at different times (must be false), missing RH (must be unknown), `requires` pulling a card in, a card with `applies` but no finding after `where`.
2. **Retrieval:** 30–40 questions with gold `(doc, page)`, written by me from GTO/GDO/ONO and corrected by you. Report recall@5, MRR and p50/p95 latency for BM25 alone, dense alone, RRF, and the old engine.
3. **Generation:** on Rebaute plus one synthetic hot-and-dry fire: validator pass rate before retry, after retry, the number of dropped sentences, and a human score on 5 briefs (you, or the planning cell) for "cites the right card" and "missed an obvious rule".

---

## 11. Card extraction (offline, local)

- Ollama structured output (`format` = Card v2 JSON schema), `qwen2.5:7b-instruct`, temperature 0.
- **Page window:** the page plus the last 400 characters of the previous page, but the quote must be on the cited page. This fixes the "rule split over a page break" ceiling in `extract.py`.
- **Skip pages** without rule-like text: no modal verb (« doit », « il convient », « ne pas », « interdit », « est recommandé »), or a ToC/glossary pattern. This is cheap and cuts calls.
- Validation is unchanged plus: same-row semantics checked (an `each` path must be an array in `situation.schema.json`), and `threshold_origin` must be `project` when a value is not in the quote.
- **Review:** `python -m rag_cards.cli review <stem>` shows the card, the quote and its page text side by side, and takes `a`ccept / `r`eject / `e`dit. Only `reviewed` cards are loaded online.
- Pilot: GTO Lutte FDF (124 pages). Measure minutes per page, cards per page, rejection rate, and the share that you accept in review.

---

## 12. Problems in the current Situation data that will break cards

Found while checking this design against Rebaute. These are in `cell/analyses`, not in the engine, but cards inherit them:

1. **276 of 897 thalweg crossings have slope 0° and `is_chimney: true`** (`details.avg_slope_deg: 0.0`, `axis_deg: 0.0`). A chimney with no slope is a contradiction. That looks like a failed DEM sample, flagged as the worst case. Any card gated on "thalweg nonempty" fires on noise. 80 thalwegs are `critical`.
2. **55 exposure findings and 68 thalwegs have `eta_min = 0`.** They are inside the first perimeter. Cards about "before the front arrives" must exclude them with `where: {eta_gt: 0}`, or they recommend evacuating places already burnt.
3. **`weather.rh_minima` is empty** while `hourly` has RH. Cards should read `hourly`; §3.5 covers the rest.
4. **Weather is the forecast at run time**, not the fire date. Any replay of a past fire gives wrong weather-card verdicts. A `weather.mode: forecast|archive` field, using the Open-Meteo archive API for past t0, would fix it.

---

## 13. Decisions for you

1. Favouring conditions (wind 20–50 km/h): hard gate, or caveat only? (§3.7)
2. Change `DoctrinePassage` in doc 05: add `source_key`, `page`, `kind`, `verdict_trace`? (§6)
3. Recommendation without a card: drop the sentence (proposed), or allow it labelled « hors doctrine »? (§8)
4. Who reviews cards: you, or someone from the planning cell? This decides how many cards the pilot should aim for.
5. Fix §12.1 and §12.2 in `cell/analyses` before cards go live? They are not engine bugs, but the engine depends on them.

## 14. Build order (once decided)

1. Schema v2 + matcher + three-valued logic + matcher tests (pure, no model). Verify: pytest on the traps in §10.1.
2. Port the three draft cards to v2. Verify: Rebaute verdicts are `not_applicable`, `applies`, `not_applicable`.
   Prototype run (scratch, 2026-11-02): EGE false (max 17 °C); escape routes binds 86 of 318 dead ends with `where {severity_ge: medium, eta_le: 120}`, only 26 of them with eta > 0; 20 exposure zones are reached in (0, 60] min, so card 2 is not applicable. Same-row trap → false, missing RH → unknown.
3. Chunks + BM25 + dense + RRF. Verify: retrieval eval table.
4. Local extraction on the GTO pilot + review CLI. Verify: yield and acceptance numbers.
5. Prompt contract + validator extension. Verify: generation suite.
6. Model benchmark (plan step 7). Verify: TTFT, tokens/s, GPU fit.
