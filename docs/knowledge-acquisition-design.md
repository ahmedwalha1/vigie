# Knowledge acquisition: from doctrine PDFs to cards and chunks (draft, 2026-11-02)

Scope: **only** the knowledge side: which PDFs, how to parse them, what to extract, how to check it.
The app (Vigie), its Situation Object and its test data are out of scope here. They will change, so the
knowledge must not depend on them (§3).
Replaces §3, §5 and §11 of `docs/rag-engine-design.md` for everything about extraction.

Measurements below were run on 2026-11-02 over the 26 registry PDFs (1,500 pages) with pymupdf.

---

## 1. What the corpus really looks like

| Observation (measured) | Consequence for extraction |
|---|---|
| **Tables are shredded by plain text extraction.** GTO p.60 (a role × action table) comes out as one word per line. `find_tables()` recovers the grid but repeats merged cells. | Tables need their own path: detect, extract as a grid, clean, store as a table. Never cut them into 800-char chunks. |
| **Most pages carry images** (GTO 115/124, GDO 181/188). Many are diagrams with the meaning in the picture (attack schemes, sectorisation). | Text-only extraction misses them. v1: record "page has a figure" and keep the caption. Later: a local vision model on figures that matter. |
| **Slides have little text per page** (MGO 688 chars/page, FMAPA 383). One idea spans several slides. | Segment by section/topic, not by page. The page stays as the citation, not as the unit. |
| **Two documents are image-only**: Soutien de l'intervenant (32 chars/page), Météo-France IFM (242). | OCR, or the existing firefighter-rag markdown. Skip in the pilot. |
| **Much of the GTO is crew drill** ("équipier 1 prend la claie…"): 8 drill pages vs 35 pages that talk about command level. | A planning cell does not need hose-lay drills. Every unit needs an **echelon** tag and a filter on it (§4). |
| **Page claims in the registry are not reliable.** The registry cites aerial guide p.88 for "fire types and attacks"; PDF page 88 is about radio. | Every page reference must come from the parser, never typed by hand. |
| **Rule density varies a lot**: GDO 97/188 pages have rule wording (« doit », « il convient », « ne pas »…), ONO 64/100, the RETEX 2/20. | RETEX do not give rules; they give cases (§2, type 7). |
| **The column and site commander referentials (SNF FDF4, FDF5) are downloaded but sit in `ignore_docs/`.** | They are not sources of rules; they are the best **coverage checklist** we have: the list of what a column or site commander must know (§7). |

---

## 2. Seven kinds of knowledge, seven representations

A RAG with one representation (chunks) treats all of these the same way. That is the main reason answers stay generic.

| # | Kind | Example from the corpus | Stored as | Used by |
|---|---|---|---|---|
| 1 | **Rule** (condition → action) | GDO p.84: define an escape route and refuge zone before engaging | **card** | brief, chat, matched by code |
| 2 | **Quantity / threshold** | GDO p.79: > 35 °C, RH < 30 %; aircraft capacities; hose flows | **parameter** row `{name, value, unit, context, source}` | code (tools), card conditions |
| 3 | **Decision table** | aerial guide: fire type × recommended attack × aircraft; ONO: danger level × engagement | **table** (cleaned grid + header + caption) | code lookup; chat shows it whole |
| 4 | **Procedure** (ordered steps, roles) | GTO: hose-lay transformation; MGO: steps to choose the attack type | **procedure** `{steps[], actor per step}` | chat; only command-level ones in the brief |
| 5 | **Definition / concept** | EGE, feu tactique, GIFF, COS, cellule anticipation | **glossary** entry `{term, aliases, definition}` | query expansion, vocabulary (§3), chat |
| 6 | **Principle without a trigger** | « l'attaque des feux naissants » as the general strategy | card with an empty condition, `kind: principle` | brief context, chat |
| 7 | **Experience** (situation → decision → outcome → lesson) | RETEX Gironde/Landes 2022, PEX SDIS 60 | **case** `{context, decision, outcome, lesson}` | eval scenarios; chat "has this happened before?" |

Plus **chunks** of everything (§6), as the fallback for questions no structured unit answers.

The extractor first decides **which kind** a passage is, then uses the schema of that kind. One prompt for all kinds produces cards that are half-definitions and half-procedures, which is what makes them uninformative.

---

## 3. A domain vocabulary, not app fields

Today, card conditions are written against Vigie paths (`weather.hourly[*].temp_c`). When the data changes, every card breaks.

Instead, cards speak **the doctrine's own vocabulary**, and a small adapter maps it to whatever data the app has:

```yaml
# vocabulary.yaml (built from the corpus glossary, §2 kind 5)
air_temp_c:      {type: number, unit: "°C", doc_terms: ["température", "à l'ombre"]}
rh_pct:          {type: number, unit: "%",  doc_terms: ["hygrométrie", "humidité relative"]}
wind_kmh:        {type: number, unit: "km/h"}
slope_deg:       {type: number, unit: "°"}
terrain_form:    {type: enum, values: [thalweg, crete, versant, plateau, col]}
vegetation:      {type: enum, values: [garrigue, maquis, pin_alep, pin_maritime, chene_vert, chene_kermes, landes, herbacee, culture]}
fire_phase:      {type: enum, values: [naissant, etabli, fixe, surveillance]}
stake:           {type: enum, values: [vie_humaine, habitation, erp, infrastructure, patrimoine_naturel]}
access:          {type: enum, values: [impasse, acces_unique, piste_dfci, route]}
time_of_day:     {type: enum, values: [jour, nuit, aube, crepuscule]}
```

```yaml
# card condition, data-independent
when:
  - same_time: [{air_temp_c: "> 35"}, {rh_pct: "< 30"}]
  - {vegetation: any_in [garrigue, pin_alep, chene_kermes]}
  - {terrain_form: thalweg}
```

- The vegetation list keeps the **doctrine's** species. The mapping from a fuel map's classes to them belongs in the adapter, where it is visible as an approximation.
- A condition on a term the adapter cannot fill returns **unknown**, not false.
- When better data arrives, only `adapter.py` changes. Cards and their review status survive.

The vocabulary is not invented upfront. It grows from the glossary extracted in pass 2 (§5), and the validator rejects a card whose condition uses a term that is not in it.

---

## 4. Tags every unit carries

| Tag | Values | Why |
|---|---|---|
| `source` | doc, page(s), verbatim quote | citation; the quote check |
| `authority` | national, departmental, training, retex, research | ranking and conflicts |
| `date`, `supersedes` | | the newest doctrine wins |
| **`echelon`** | equipe, groupe, colonne, site_cos, anticipation, prefectoral | the planning cell needs colonne and above; this one filter removes the drills |
| **`phase`** | prevention, alerte, attaque_naissante, feu_etabli, extinction, surveillance | a rule for the initial attack is noise during an established fire |
| `topic` | safety, attack, aerial, water, population, access, weather, terrain, command, logistics | prefiltering and coverage |
| `kind` | the seven kinds of §2 | which schema |
| `status` | candidate, verified, reviewed, rejected | only `reviewed` reaches the brief |
| `confidence` | from §5 checks | review order |

The `echelon` and `phase` tags are what "filter documents and chunks before retrieval" means in practice: the query only searches units where `echelon ≥ colonne` and the phase matches.

---

## 5. Pipeline

```
 PDF ─► 1 layout parse ─► 2 section tree ─► 3 triage ─► 4 typed extraction ─► 5 verification ─► 6 merge ─► 7 review
          blocks, fonts,     headings,        echelon,      one schema per        quote, numbers,     same rule in       human,
          tables, figures    page spans       phase, kind   kind (§2)             vocabulary, NLI,    several docs       by priority
                                                                                  self-consistency
```

### 1. Layout parse (code)
- Text blocks with font size and bold flag (`page.get_text("dict")`).
- Drop running headers and footers: lines that repeat on more than 30 % of pages, page numbers.
- Tables: `find_tables()`, then remove repeated merged cells and drop tables that are just layout (one column).
- Figures: position and nearby caption, flagged on the page.
- Output: `blocks.jsonl`, each block with `{doc, page, bbox, font_size, bold, text | table}`.
- **DECIDE A:** pymupdf only (already installed), or add `pymupdf4llm` or `docling` for better layout and tables? Proposal: measure pymupdf first on 20 table pages; add a dependency only if it fails.

### 2. Section tree (code)
- Headings come from font-size ranks plus numbering patterns (`1.`, `1.2`, `A.`, `Chapitre`).
- Each section has a **heading path** ("GDO FDF > 4. Sécurité > 4.2 EGE"), its text and the page span of every sentence.
- The unit of extraction is the **section** (1–3 pages), not the page. This solves rules split across pages and slides carrying one idea over several pages.

### 3. Triage (cheap: small local model or rules)
One short call per section returns `{echelon, phase, topic, kinds_present[], planning_relevant: bool}`.
- Sections with `planning_relevant: false` (drills, vehicle descriptions, admin) get **chunks only**, no extraction.
- Expected effect: fewer extraction calls, and a corpus filtered by usefulness, not just by document.

### 4. Typed extraction (local LLM, structured output)
- One call per (section, kind present), with the schema of that kind.
- Few-shot: the reviewed examples of that kind (the three GDO cards first; more as review progresses).
- The prompt gives the section text, its heading path and the vocabulary. It never gives app fields.
- Each output carries `quote` + `page`, copied from the section.

### 5. Verification (code first, then model, then human)

| Check | How | Rejects |
|---|---|---|
| quote is verbatim | normalised substring on the cited page | invented or paraphrased source |
| numbers | every number in `statement`/`value` is in the quote | invented thresholds |
| vocabulary | every condition term is in `vocabulary.yaml` | conditions nobody can evaluate |
| support (NLI) | a second model call: "does the quote entail the statement? yes/no/partly" | statements that overstate the source |
| self-consistency | extract twice (temperature 0.7, or two models); keep units found both times | unstable, low-confidence extractions |
| informativeness | a card must have a non-empty action and either a condition or `kind: principle`; generic actions ("être vigilant") flagged | vague cards |

`confidence` = how many checks passed + agreement. It orders the review queue, not the trust: only a human sets `reviewed`.

### 6. Merge across documents
- The same rule appears in GDO, GTO, the MGO slides and the FDF booklets. Cluster statements by embedding similarity plus the same vocabulary terms.
- One card gets several sources. Agreement from two authorities raises confidence; a disagreement becomes a `conflicts_with` link for the officer, never a silent pick.
- `supersedes` follows dates (ONO 2024 over 2020).

### 7. Review
- `python -m rag_cards.cli review` shows the unit, its quote, the section text and the failed checks. Keys: accept, edit, reject, with a reason.
- Order: tier 1, echelon ≥ colonne, has numbers, low confidence first.
- Rejection reasons are logged; they become negative few-shot examples and a measure of extractor quality.

---

## 6. Chunks done right

Chunks are not the leftovers: they are what chat searches when no card answers.

1. **Split by section, not by size.** A section under about 1,200 characters is one chunk; a longer one splits at paragraph boundaries.
2. **Contextual header.** Each chunk is stored as `"{doc title} > {heading path} (p.{pages})\n{text}"`. Embedding and BM25 see the context. A chunk saying « dans ce cas, renoncer » becomes findable.
3. **Tables are single chunks** in markdown with their caption, never split.
4. **Parent-child.** Search on the small chunk, return its whole section to the model. This gives precise matching and enough context.
5. **The same tags as units** (§4), so the echelon and phase prefilter applies to chunks too.
6. **Links to units.** A chunk knows which cards were extracted from it, so a chunk hit can show the reviewed card instead.

---

## 7. How we know the knowledge is good

| Metric | Measured how | Target (to agree) |
|---|---|---|
| **precision** | share of extracted units you accept in review | ≥ 70 % on tier 1 before scaling up |
| **yield** | accepted units per planning-relevant section | tracked, no target |
| **coverage** | competencies in SNF FDF4/FDF5 (what a column and site commander must master) answered by at least one reviewed unit | find the holes, then find the PDF that fills them |
| **specificity** | share of cards with a number, a named object or a vocabulary condition | rising over time |
| **redundancy** | units merged in §5.6 / units extracted | high = good corroboration |
| **retrieval** | recall@5 on 30–40 planning questions with gold pages | compare the chunk variants of §6 |

Coverage against FDF4/FDF5 answers your question "which PDFs do we need": a competency without a source is a missing document.

---

## 8. Which PDFs: keep, add, find

**Change in the registry:**
- Add `snf_fdf4.pdf` and `snf_fdf5.pdf` as **coverage referentials** (not sources of rules). They are in `ignore_docs/` today.
- Re-check the page references in `registry.yaml` with the parser (aerial guide p.88 is wrong).

**Already downloaded, not in the registry, worth checking:** `livret_apprenant_fdf2`, `livret_chef_groupe` and `livret_fdf4_valabre` are only 12, 4 and 6 pages, with almost no rule wording. They look like training programmes, not content. Keep out unless coverage points to them.

**Missing, by echelon (what a planning cell needs most):**

| Gap | Why it matters | Where to look |
|---|---|---|
| **SDIS 11 departmental FDF operations order** | local engagement levels, groups, aircraft request rules for the Aude | ask the planning cell (not online) |
| Content for the **anticipation cell / column and site command** | the cell's own job: anticipation, sectorisation, reinforcement | ENASIS FDF4/FDF5 course material (not the referentials), IP07 2026 already partly covers it |
| More **RETEX** with decisions | cases and eval | PNRS ENSOSP library, category FDF; the Aude 2025 fire if published |
| **Fire behaviour** (spread vs slope, wind, fuel) | parameters and tools | INRAE spread models (HAL, browser download) |
| **Weather indices** (IFM) in text form | the only copy here is image-only | Météo-France, a text version |

---

## 9. RAG architectures, mapped to this project (for your reading)

| Architecture | Idea | Here |
|---|---|---|
| Naive RAG | fixed-size chunks, embeddings, top-k | firefighter-rag today: generic answers, no page citation |
| Hybrid retrieval | BM25 + dense, fused (RRF) | yes: acronyms (COS, GIFF, DFCI) defeat embeddings alone |
| Contextual retrieval | prepend document/section context to each chunk before indexing | yes, §6.2 |
| Parent-child / small-to-big | match small, return large | yes, §6.4 |
| Metadata-filtered RAG | filter on tags before scoring | yes: echelon, phase, tier, §4 |
| Reranking (cross-encoder) | rescore top-k with a heavier model | only if the eval shows a gain worth ~300 ms |
| **Structured knowledge extraction** ("knowledge units", propositions) | turn text into typed, verifiable records at index time | the core: cards, parameters, tables, cases, §2 |
| GraphRAG / knowledge graph | entities and relations, traverse them | light version only: card links (requires, refines, conflicts); a full graph is not justified at ~1,500 pages |
| Agentic RAG | the model decides what to retrieve, in several steps | no for the brief (it must be deterministic); maybe later for chat |
| Rule-based retrieval | code decides relevance from structured state | the card matcher: retrieval without similarity |

What makes this project different from a textbook RAG: the most important retrieval step (which rules apply) is **not a search at all**. It is a match between structured knowledge and structured facts. Search is only the fallback for chat.

---

## 10. Decisions for you

- **A.** Layout parsing: pymupdf only first (proposed), or add `pymupdf4llm`/`docling` now? (adding a dependency needs your OK)
- **B.** Is the vocabulary approach (§3) right: cards in doctrine terms, an adapter per data source?
- **C.** Echelon cut-off for the planning cell: `colonne` and above (proposed), or also `groupe`?
- **D.** Who reviews, and how many hours a week? This sets the pilot size.

## 11. Pilot (when decided)

Documents: GDO FDF (188 p, highest rule density) + MGO choix du type d'attaque (24 slides: tests the slide path) + aerial guide (138 p: tests tables).
1. Layout parse + section tree. Verify: the section tree of the GDO matches its table of contents; 20 table pages checked by eye.
2. Triage. Verify: you check echelon/phase tags on 30 random sections.
3. Typed extraction + verification. Verify: precision in review, rejection reasons.
4. Chunks v2 + retrieval eval. Verify: recall@5 against plain 800-char chunks.
5. Coverage against SNF FDF4/FDF5. Verify: a list of uncovered competencies, which becomes the next PDF list.
