# Models, tools and architecture (summary for review, before the plan)

The machine is an RTX 4050 Laptop with 6 GB of VRAM (6,141 MiB) and 34 GB of RAM.

**Measured VRAM, 2026-11-04:**
- 230 MiB in use and 5,692 MiB free with nothing open.
- Earlier in this session, about 1.7 GB was in use with the app and browser open.

**Budget:** we plan for **about 4.3 GB free at query time**. That is the worst case, with the app and browser open.

All VRAM figures below are **estimates**, nothing has been measured on this machine. The method for each figure:
- **Weights:** parameters × bits per weight.
- **KV cache:** layers × KV heads × head dimension × 2 (keys and values) × 2 bytes × context length. The model's working memory for the conversation; it grows with the context.
- **Compute buffers:** about 0.3–0.5 GB, the scratch memory used during a forward pass.

## Architecture

**Ingestion (offline, overnight):**
1. PDF parsing with pymupdf. Scanned pages and tables go through PaddleOCR-VL.
2. Rebuild the section tree.
3. Triage: command level, phase and kind.
4. Extraction with the LLM: cards plus the other knowledge kinds.
5. Checks in code: verbatim quote, numbers, vocabulary.
6. Merge across documents.
7. Human review: reviewed cards for core documents, tagged chunks only for support documents.

**Query time, brief:** code matches card conditions against the fire facts, with no LLM. The LLM then writes the French brief from the matched cards.

**Query time, chat:**
1. Tag filter.
2. BM25 + dense search (Qwen3-Embedding), merged with reciprocal rank fusion.
3. Parent section returned.
4. System 1 checks.
5. The LLM answers.

**System 1: yes, used. It is code, not a second model:**
- **Relevance gate, before the LLM:** no passage passes the threshold → "no doctrine found", and the LLM is not called.
- **Support check, after the LLM:** every sentence must cite a passage, and its numbers must appear in that passage. Sentences that fail are flagged.
- **Retry:** at most one query rewrite when the gate fails.

**No:** late chunking, Self-RAG loop, GraphRAG, agentic RAG, web fallback, Qdrant.

## Models

| Role | Model | When it runs | Where | VRAM estimate |
|---|---|---|---|---|
| Chat and brief | **Qwen3.5 4B** (Q4_K_M, Ollama), thinking off | query time | GPU | see 4B breakdown below |
| Card extraction | **Qwen3.5 4B** by default. If the pilot shows poor quality, compare Qwen3.5 9B on 20 pages | overnight | GPU (9B: part on CPU) | 4B: see below. 9B: ~5.5 GB weights → does not fit, partial CPU offload, slower (fine overnight) |
| Embedding | **Qwen3-Embedding-0.6B** (Ollama, ~639 MB download) | ingestion: all chunks. Query: 1 short query | ingestion: GPU. Query: **CPU** (one short text, ~0.1 s, estimate) | ~0.8 GB on GPU. 0 at query time if on CPU |
| Document parsing (scans, tables) | **PaddleOCR-VL-1.6** (0.9B) | ingestion only, image-only and table pages | GPU, alone | ~1.8 GB weights + ~1–2 GB for page images → **~3–4 GB**. Never runs together with the LLM |
| Reranker | none for now | — | — | 0. Add only if the eval shows a gain (needs `torch`) |

### Qwen3.5 4B at query time

| Part | Estimate | How |
|---|---|---|
| Weights | ~2.6 GB | 4B parameters × ~4.8 bits (Q4_K_M) |
| Image encoder | 0–0.5 GB | the model also reads images; Ollama may load this part (unverified) |
| KV cache, 6,144-token context | ~0.9 GB | Qwen3-4B layout: 36 layers × 8 KV heads × 128. Conservative: the hybrid attention in Qwen3.5 may need less |
| Compute buffers | ~0.4 GB | |
| **Total** | **~3.9–4.4 GB** | fits in the ~4.3 GB worst case with the embedding on CPU; comfortable in 5.7 GB |

`num_ctx` (the context length setting) is 6,144: a brief prompt with cards is about 3k tokens, plus about 1k tokens of output.

### Comparison: the current setup
qwen2.5:7b needs about 4.7 GB for weights, plus about 0.5 GB of KV cache at 8k context, plus buffers: **about 5.5 GB**. That does not fit next to 1.7 GB of other use, so Ollama split it between GPU and CPU. That is the slowness seen before.

## Measured (2026-11-04, `qwen3.5:4b`, thinking off, `num_ctx` 6144)
- Model 3.3 GB, `ollama ps`: **100% GPU**. GPU total in use 4.2 GB with the model loaded (0.2 GB baseline).
- Generation **53–56 tokens/s**. Prompt reading **~1,700 tokens/s** warm; the first call after a load took 15 s.
- Card JSON with Ollama `format`: works, but the JSON schema must keep `$defs` at the top level. First page (GDO p.79): 6 cards in 39 s cold. The prompt needs work: thresholds landed in `caveats` instead of `when`.
- Installed `qwen3-embedding:0.6b` is 639 MB. With Ollama's default 32k context it loads as 5.1 GB and spills 19% to the CPU; with `num_ctx` 2048 it is **985 MB, 100% GPU**. Our chunks are under ~600 tokens.
- Index: 3,237 chunks embedded in 88 s. Hybrid search: **median 224 ms**, max 331 ms per query.
- Retrieval eval (30 drafted questions, strict: the gold document must be in the top 5). The first figure, 73%, was inflated by vague gold phrases ("ligne", "niveau"). After fixing 8 of them the baseline was **63%**.
  - BM25 with 6-letter truncation (a crude French stemmer): **77%**. 5 letters gave 70%, 7 gave 67%.
  - Heading cleanup (footnote digits, repeated titles, table-of-contents lines): **80%**, recall@1 37%, MRR 0.51, median 221 ms.
  - Query instruction: French 80%, English 70%, none 70%.
  - Reading order: on single-column pages (1,195 of 1,432), blocks are now sorted top to bottom, so boxes stored last in the PDF (GDO p.88) go back under their own heading. Multi-column pages keep the PDF order. Result: **recall@5 90%, recall@1 40%, MRR 0.57**, table-of-contents match unchanged (GDO 97%, GTO 99%).
  - LLM rerank (`search.rerank`, qwen3.5:4b, one call on the top 10, no new dependency): **recall@1 63%, recall@5 93%, MRR 0.73**, about 1.7 s per query in total. Used by `ask`.
  - These numbers are tuned on the same 30 questions, so they are optimistic. The cell's own questions are the real test.
  - **Small-to-big (adopted, current).** Sentence-sized pieces of each chunk (~200 chars, 11,803 pieces) are embedded and BM25-scored; a chunk scores as its best piece, and the chunk plus its section is still what the LLM reads.

    | Set | Before (1,000-char chunks) | Small-to-big, 200-char pieces |
    |---|---|---|
    | Tuned | recall@1 40%, recall@5 90%, MRR 0.57 | **recall@1 53%, recall@5 90%, MRR 0.67** |
    | Held-out v2 | recall@1 27%, recall@5 57%, MRR 0.40 | **recall@1 60%, recall@5 70%, MRR 0.63** |

    - Piece-size sweep (recall@5, tuned / held-out): 500 87/67, 350 90/63, 250 87/70, **200 90/70**, 150 83/70, 1 sentence 80/63.
    - The held-out gold is a single sentence, which favours small pieces. The tuned set agrees on 200.

    - With pieces, the LLM rerank looked worse on strict matching (held-out recall@1 37%, recall@5 60%). This was revised below with an answer judge: it helps, and `ask` reranks.
    - Pieces alone without the chunk score did worse (held-out recall@5 50%), and so did piece embeddings with chunk BM25 on the tuned set (83%).
    - Gate 1 recalibrated to 0.58 (200-char pieces): on-topic ≥ 0.62, off-topic ≤ 0.552, except "météo demain à Paris". That one passes gate 0 too, since it looks like fire weather; the answer LLM then says the doctrine has no information.
  - **Fusion grid on pieces** (RRF k 20/60/100 × pool 20/50/100 × dense weight 0.7/1/1.5): the current setting (k 60, pool 50, weight 1) is within one question of the best on both sets, so it is unchanged. Retrieval has plateaued with this model and corpus.
  - **Held-out set v2** (`eval/heldout.yaml`, the current one): random rule sentences (seed 77). The model wrote a *precise* question for each; only questions where a strict judge says the sentence alone answers them were kept (30 of 53). Never used for tuning.
    - Fused search: **recall@1 27%, recall@5 57%**. With rerank: recall@1 33%, recall@5 53%.
    - Of the 13 misses, most retrieve another valid passage: the question lost its context, e.g. "le COS peut-il augmenter ses moyens" also matches the ONO's COS section. 6 of the 13 golds are in SOUTIEN, whose chunks are clean.
    - Honest estimate for precise wildfire questions: the right passage is in the top 5 for a little over half, and some valid answer more often.
  - **Held-out set v1** (replaced): 30 random rule sentences (seed 2026) from all chunks, with questions written by qwen3.5:4b and never used for tuning.
    - Strict match: recall@5 30% (fused and reranked alike).
    - Strict LLM judge ("does this passage alone answer this precise question?"): answer@5 33% fused, 37% reranked. Calibration: 0 yes on 20 random passages, but only 7 of 20 yes on the gold sentences themselves. Many generated questions are too vague, so ~35% is that set's ceiling and retrieval sits at it.
    - The same judge on the tuned set: answer@5 77% fused, 80% reranked.
    - A lenient judge said yes to 6 of 20 random passages and was discarded.
  - **Tried and rejected:**
    - HyDE: tuned recall@5 dropped 90% → 63%, held-out unchanged.
    - Union of the fused and embedding top 10 before reranking: tuned set 93% → 80%, held-out 30% → 37%.
- **Ollama reload bug** (fixed): changing `num_ctx` between calls reloads the model, **7.5 s each time**, against 0.25 s with a constant context. Extraction alternated 6144 / 4096 / 1024. Every LLM call now uses `search.LLM_CTX` = 6144, and extraction is about 2× faster (3.3 s per call, was 6.7 s).
- **Domain gate** (gate 0, before search). It takes the closest wildfire prototype minus the closest other-mission prototype; below -0.06 the question is refused, at +0.05 or more it is accepted, and in between a one-word LLM yes/no decides. On 44 wildfire and 14 non-wildfire questions (road accident, chimney fire, silo, parking, sea pollution...): 0 wrongly refused, 0 wrongly accepted, 0.4 s per question. The thresholds were set on part of this set.
  - Two approaches failed: prototypes alone (4 of 6 fresh off-domain questions passed), and other-domain GDO paragraphs from `firefighter-rag/output` (the margins overlapped).
- Card extraction, GDO: 68 section windows in 675 s (~10 s per call).
- **Card pilot** (GDO, aerial guide, MGO), final run: **450 draft cards**, 24 with conditions, 57 min of extraction.
  - **One step did not work.** With conditions asked in the same call, the model invented conditions, mapped numbers to the wrong quantity (fire spread m/h read as wind km/h, a 1,500 °C flame as air temperature, aircraft delays as fire arrival) and split one rule into several cards.
  - **Thinking mode is unusable:** about 2 min per call, and it ran out of tokens without answering.
  - **Two-step extraction, plus the code checks** in `rag_cards/README.md`, fixed most of this.
  - **Rebaute:** 2 cards apply and both are correct: the Canadair wind limit of 27 km/h is exceeded (wind up to 33 km/h), and humidity is above 50 %. 5 are unknown for lack of data (landform, power lines, spread direction).
  - **Left for the human review:** a right number with the wrong meaning (a seaplane crosswind of 22 km/h read as gusts), and cards that are true but useless for planning.
  - **Audit of the 24 cards with conditions** (quote by quote, by Claude, not a substitute for the cell's review):
    - 19 correct: EGE p.79, E30F p.39, harvest p.25, humidity and temperature thresholds, aircraft wind limits. The aircraft cards use mean wind for a crosswind limit, a simplification.
    - 3 wrong: `landing_area_air_obstacles` (power line == false for a landing zone), `propagation_extreme_stress` (spread on flat ground instead of extreme drought), `wind_limit_takeoff_landing` (seaplane 22 km/h read as gusts).
    - 2 fragment statements, now flagged by a check.
    - None of the 3 wrong ones "applies" on Rebaute.
  - **Step 3, verification** (`extract.verified`, also applied to old candidates by `cli verify`): a yes/no check of each condition against its quote, 0.4 s per condition.
    - It removed 117 conditions in the pilot.
    - Of the 3 wrong-meaning conditions it removed 2. The third, the landing zone, is now blocked by a `not_rx` scope rule on `power_line_in_fire_path`.
    - It also removed 2 loose readings: crosswind taken as mean wind, and "20 à 50 km/h" taken as "≤ 50".
    - Fragment statements are replaced by the verbatim quote.
    - Final pilot: **462 cards, 23 with conditions, none of them a known wrong meaning.**
- **All 9 tier-1 documents extracted**: GTO, GDO, aerial guide, MGO, feux tactiques, both DFCI guides, guide de stratégie générale, ip07. Result: **836 draft cards, 29 with conditions** (after the action check). The 5 new documents took 35 min (576 calls) with the reload fix.
  - **Audit of the 8 new cards with conditions** found three faults, all fixed in code:
    - Slope in % read as degrees ("50 % pour un CCF"). New term `slope_pct`, computed by `adapter.py` from degrees; % values given to `slope_deg` are repaired. A quote that gives the slope in degrees (E30F "pente > 30°") keeps degrees.
    - "Ne doit pas dépasser" was not treated as a maximum. It now is, like "max", "au plus" and "au maximum".
    - A hose-lay length was read as distance to a water point. `water_point_distance_m` now needs the quote to mention a water point.
  - Rebaute: the same 2 cards apply. 6 are unknown because data is missing (relief, power lines), now including the new "cols" cards.
- **Brief section** (`brief.py`, `cli brief`): code only. Matched cards are printed with the triggering values, the verbatim quote and its section, and a [Cn] citation. The action is labelled "rédigée par l'outil, à valider". Action numbers must now appear in the quote (9 cards rejected for this).
- **Running titles** (`sections.py`). A heading found on 3 or more pages, such as "Fiche de synthèse à visée opérationnelle" on every aircraft spec page, is skipped on pages that have their own top heading; that heading ("Fokker 27 - 7 soutes") is applied from the top of the page. Cards take the *current* section holding their quote at validation time, so the heading fixes reach old candidates. Table-of-contents match and both evals are unchanged.
- **Acronym expansion** (`search.acronyms`/`expand`, plan step 1b): 214 pairs from the glossary pages ("COS : commandant des opérations de secours", `| ABE | ... |`, alternate lines). The keyword query adds the expansion of each acronym and the acronym of each spelled-out expansion; mixed case ("GAAr") is handled.
  - Eval sets: neutral (tuned recall@5 90% → 93%, held-out recall@1 60% → 57%; one question each; only 13 of 60 questions contain one).
  - 10 short acronym questions ("Rôle du COS ?", "Quand engager un GAAr ?"...): 31 of 50 top-5 chunks are on the right subject, against 23 without expansion. Kept.
- **Action check** (`extract.action_supported`, step 4; `cli verify` applies it to old candidates). Card actions are the LLM's wording, so each one gets a yes/no "does it follow from the quote, adding nothing?".
  - On the 30 cards with conditions: it refused 5 invented or empty actions ("raquette", "raccourcir les temps d'engagement"...) and missed 1 ("réduire les alertes d'EGE").
  - Across tier 1 it blanked **213 of 836 actions**. A blank action shows only the verbatim doctrine in the brief. 14 more cards now pass, because their invented action numbers went with the action.
  - Tried and rejected: a code rule "an action may not introduce a vocabulary term or acronym absent from the quote". It flagged 102 of 623 actions, mostly fair paraphrases ("manœuvre", "contrôle").
- **Gates on the held-out set:** gate 0 and gate 1 refuse none of the 30 held-out questions.
- **Independent question set** (`D:/DATA/firefighter-rag/eval_questions.json`, written for the older engine, read-only, never used for tuning here). 100 questions with expected answers; 53 fall in our corpus.
  - Judge: "does the passage contain the main information of the expected answer?"; 0 yes on 20 random passages.
  - Search: **right document in the top 5 for 94%, answer@1 60%, answer@5 81%.**
- **Gate 0 replaced by a scope index** (`search.build_scope`, `answer.other_mission`). The 10 other-mission GDOs (registry `out_of_scope`: structures, montagne, effondrés, navires, silos, bateaux, ULM, SSUAP, routier, cynotechnie) are embedded in 200-char pieces (7,318) but never ingested. A question is refused when its best match there is within 0.04 of its best match in our corpus. The answer names that GDO.
  - Threshold chosen on own sets only: 60 wildfire questions accepted 97%, 15 off-topic refused 73%.
  - **Independent test:**

    | Question group | Old gate 0 | Scope gate |
    |---|---|---|
    | GDO FDF + toxicité, accepted | 18/18 | 18/18 |
    | Silos / effondré / route / bateaux, refused | 45% | **91%** (30/33) |
    | Électricité + commandement, accepted | — | 31/35 (some are road and rail electricity, out of wildfire scope) |
    | Agricole, accepted | — | 12/14 (adjacent) |

  - Own sets: tuned 30/30, held-out 28/30. The 2 refused are context-free questions ("le COS peut-il augmenter ses moyens").
  - It replaces the prototype + one-word LLM gate, which refused only 45% of other missions. Also tried: heading prototypes (55%) and an LLM prompt with the mission catalogue (refused 40% of wildfire questions).
- **Rerank re-evaluated with one metric for all sets** (answer judge: the passage contains the expected answer; for the held-out and tuned sets, the expected answer is the gold sentence). answer@1, fused → reranked: independent 60% → **70%**, held-out 73% → **77%**, tuned 67% → **83%**; answer@5 equal or +2. The strict exact-sentence metric had shown a loss because the reranker often picks another valid passage. **`ask` reranks again** (+2 s).
- **Card actions in the brief.** A targeted yes/no ("is the new term an addition?") flagged 75 of the 102 heuristic hits, mostly fair paraphrases ("manœuvre", "sécurité"), so no automatic check separates added content from paraphrase reliably. **The brief now shows a card's action only once the card is `reviewed`.** Draft cards show the statement (numbers checked) and the verbatim doctrine.
- **Coverage against the national training referentials** (SNF FDF4 chef de colonne, FDF5 chef de site; `ignore_docs/`, not ingested). 17 sequence objectives plus 141 doctrinal points to retain (exercise logistics removed): 158 items, each searched, top-5 passages judged.
  - Judge calibration matters. A first wording said yes on 10/30 random passages (157/158 "covered", meaningless). The strict wording still says yes on 8/30, so **140/158 covered is an upper bound**.
  - The 18 *not covered* items are reliable gaps, since no passage passed even a lenient judge. They cluster on the **PC de site**: its organisation and functions (PC renseignements, PC moyens/logistique), the **full MRT** (méthode de raisonnement tactique), the transmissions frequency plan (fréquences avant/arrière, ordre complémentaire de transmissions), and map reading (chevelu, topographie 3D).
  - Searching those topics returns only general command doctrine (GDO exercice du commandement) or the FDF1 trainee booklet. **The missing documents are the FDF4/FDF5 course material (PC de site, MRT) and the SDIS 11 ordre de base des transmissions.** That is exactly the part an anticipation cell works in.
  - **Gap documents downloaded (user-approved, 2026-11-05), tier 3:**
    - Added: ENASIS mémento chef de colonne, SDIS 34 ODFF 2019, SDIS 43 ODO FDF 2025, ENASIS FDF1-2 transmissions.
    - Not obtained: Gironde OODFF 2020 (the server returns an HTML page) and PDPFCI 66 (host unreachable).
    - Corpus now 3,589 chunks. Evals: tuned recall@5 97%, held-out 70%.
    - A parser crash on a text-less table (SDIS 34) is fixed.
  - **Re-check of the 18 gaps.** The judge marked 9 as closed, but Claude read the passages: only **1 closure is real**, the frequency hierarchy (ENASIS transmissions p.3). The other closures cite the FDF1 booklet p.9 (chef de groupe roles) or SDIS 43 p.27 (reporting), which are judge false positives.
  - **The PC de site content is now in the corpus.** SDIS 34 p.41 lists the 5 functions: anticipation FDF4, moyens-rens FDF4, moyens-log FDF3, action-trans, renseignements FDF3. Search reaches it for "les différentes fonctions du PC de site" (rank 3 with rerank, 7 fused) but not for other wordings: it sits under a generic "CODIS 34" heading, and the sentence says "il" for the command group.
  - **Still missing:** the full MRT, map reading (topographie aérienne), and the SDIS 11 transmissions order.
- **Contextual retrieval (tried, rejected, 2026-11-05).** `context.py` writes one LLM sentence per chunk (3,589 in 52 min), prefixed to its pieces in an experimental index.

  | Set | Baseline | With context sentences |
  |---|---|---|
  | Tuned | recall@1 53%, recall@5 97% | recall@1 57%, recall@5 83% |
  | Held-out | recall@1 57%, recall@5 70% | recall@1 33%, recall@5 53% |
  | Independent (answer judge) | answer@1 74%, answer@5 85% | answer@1 75%, answer@5 83% |
  | SDIS 34 PC de site passage, 3 wordings | ranks 7, —, — | ranks 6, 6, 5 |

  It helps that one passage but hurts the held-out set badly: the sentences are generic and blur the small pieces. **Not adopted**; `build()` uses no contexts by default.
- **Final consistent measurement** (`python -m rag_cards.eval.judge`, 2026-11-05): production search (fused + LLM rerank, top 5), one judge for all sets, reading the same 2,400-char window as the answer LLM. Calibration: yes on 0/20 random passages.

  | Set | n | answer@1 | answer@5 |
|---|---|---|---|
  | Independent (older engine's questions, never tuned) | 53 | **87%** | **96%** |
  | Scenarios (planning-cell situations) | 20 | 85% | 100% |
  | Held-out v2 (random rule sentences) | 30 | 70% | 90% |
  | Tuned (drafted, used for tuning) | 30 | 90% | 100% |

  These supersede the earlier judge figures, which used a 1,500-char cut and underestimated (the independent set read 74% / 85%).
- **Second batch of gap documents (user-approved, 2026-11-05).** 45 PDFs in `RAG_docs/new downloaded pdfs` were profiled.
  - **13 ingested, chunks only, no cards** (tier 3 doctrine and training, tier 2 RETEX):
    - ENSOSP mémento chef de site;
    - Guidat's anticipation method (2022 version);
    - SDIS 51 transmissions and SDIS 63 ANTARES;
    - PDPFCI Aude 2018–2027 and the Aude brush-clearing order (2005);
    - ODOs of SDIS 84 (2023) and SDIS 81 (2025);
    - RETEX Camelas (SDIS 66), Gonfaron (DDTM 83), Montguers (SDIS 26), the PEX on a burn accident (SDIS 13), and the 2026 national RETEX synthesis.
  - **Not ingested** (reasons in `registry.yaml`):
    - 5 exact copies of earlier downloads;
    - image-only slide decks;
    - about 900 pages of policy and science reports;
    - IGN/OPEN DFCI leaflets;
    - the CEN SITAC standard;
    - a truncated download (`37c12add…`, 13.7 of 19.6 MB).
    - The **Ribaute RETEX** (ENSOSP, June 2026) is kept out on purpose, as ground truth for a Ribaute test. It gives:
      - departure 5 Aug 2025 at 16:16, cellule anticipation activated at 18:30;
      - 3 campsites protected, 1,132 buildings within 50 m of the front;
      - intensity 2 to 9.5 times the GDO's 10,000 kW/m;
      - "maîtrisé" given as 13 Aug on slide 13 but 10 Aug on slide 21.
  - **Noise rules fixed** (they were dropping content):
    - "préambule" / "avant-propos" removed from the front-matter words. They headed real content: SDIS 42 patrols and DIP pages, the Guidat method, the Tarn context.
    - Front-matter words must appear in one of the first 3 short lines. "un mode d'emploi clair des outils" in the Guidat preamble had matched.
    - The contact-line rule needs "tél :" / "mél." with punctuation, so "Téléphone" in the PC de site diagram no longer drops the page as a cover.
    - Only 3 noise decisions change across the old corpus. Tests added.
  - **Corpus now 4,614 chunks.**
  - **Judge eval** (same method as above):

    | Set | answer@1 | answer@5 |
    |---|---|---|
    | Independent | 87% → **83%** | 96% → 96% |
    | Held-out | 70% → **83%** | 90% → 90% |
    | Scenarios | 85% → 85% | 100% → 100% |
    | Tuned | 90% → 90% | 100% → 100% |

    The 2 lost independent questions ("c quoi le CTC ?", the HTA line distance) now have a Tarn ODO passage at rank 1. That is the cost of overlapping departmental orders.
  - **18 FDF4/FDF5 gaps re-checked, top 5 read by Claude, no judge.**
    - **7 closed by the new documents:**
      - A4: elements for an idée de manœuvre (Guidat p.4);
      - C1: PC de site description, its functions, the rens/moyens-log functions (mémento chef de site p.18–19, 26–27; GDO exercice p.57–58);
      - B1: organisation, renseignements, rens/moyens.
    - **Already covered, missed by the judge:** A2 cinématique (GDO p.37–39), B3 "je demande" (GDO exercice p.68, SDIS 34 p.99).
    - **Partial:** B1 actions/transmissions (PC diagram p.22–23, found since the cover fix).
    - **Still open:** chevelu, OCT writing, topographie aérienne (2 items), obstacles for aircraft.
    - **MRT is now in the corpus but found only by some wordings.** "Étapes du raisonnement tactique" finds mémento p.8 and GDO exercice p.50 first. "Comment appliquer la MRT sur un feu de forêts ?" returns tactical-fire pages: "tactique" + "feu de forêts" collides with *feux tactiques*. Adding MRT to the acronym list did not change that and was reverted.
- **Card review applied (user-approved, 2026-11-05).** The pre-review was applied:
  - 21 cards with conditions set to `reviewed`; 8 rejected, recorded in `rag_cards/cards/_rejected.yaml`;
  - fixes: wind band 20–50 km/h added to the EGE same-hour group; the foehn card reduced to RH ≤ 10; a `crosswind` local-data flag on the 3 crosswind cards.
  - `cli validate` now rebuilds only a document's *draft* cards. It never rewrites a reviewed card and never brings back a rejected quote (tested).
  - Afterwards, the actions of the 20 reviewed cards were checked: one (`propagation_risk_humidity`, "réduire les alertes d'EGE") was invented, and its action is blanked.
  - The Rebaute brief is now fully reviewed: 2 cards apply, 3 are "à vérifier".
- **Scenario eval** (`eval/scenarios.yaml`, 20 planning-cell situations from ONO/GDO passages, expected answers from doctrine).
  - Search + rerank: right document in the top 5 for 95%; **answer in the top 5 for 20/20, at rank 1 for 17/20 (85%)**; gate 0 refused none.
  - The judge must see the same 2,400-char window the answer LLM reads. At 1,500 chars it missed the E30F rule, which sits further down the section; earlier judge-based figures used 1,500 and slightly underestimate.
- **Mojibake headings:** a title is rejected when over 40 % of its letters are non-ASCII, or when it contains ® ¦ ½ (FDF1 booklet: "II. OÙ¦Ä®Ýã®ÊÄ ..."). None remain; both evals unchanged within one question.
- **Pre-review of the 29 cards with conditions:** `rag_cards/eval/prereview.md` (keep 13 + 7 low priority, fix 3, delete 6, each with a reason). Not applied: approving doctrine stays with the planning cell.
  - **Relevance filter (tried, not used).** A yes/no "useful to a planning cell during a fire?" from qwen3.5:4b agreed with Claude's labels on 12/20 cards with the first prompt and 15/20 with the strict one. It kept spec values ("70 nautiques", "2 800 litres") and dropped a useful rule (COS crew reliefs). Not reliable enough to delete cards.
  - **Instead:** 65 short quotes without a verb (aircraft spec-sheet lines: altitude, endurance, fuel, payload) get a "spec-sheet" warning, and `cli review` writes `eval/review_queue.md`. The order is cards with conditions first, then the rest by tier, spec-sheet lines last. A few true rules land late (e.g. "au moins un repas chaud par 24 heures"), but none is deleted.
- Chat (`ask`): 5–10 s per cited answer; off-topic questions refused in 1–2 s without calling the LLM.
- Diagram descriptions (vision): 158 for the pilot documents, mixed quality, some with invented details. Kept out of the index (recall@5 fell 73% → 70% with them) until rated.
- Corpus after cleaning: 1,500 pages → 1,159 kept, 1,323 sections, 3,237 chunks.

## Speed (estimates, before measurement)
- **Generation:** the 4050 has 192 GB/s of memory bandwidth. Each generated token reads the 2.6 GB of weights once, so the ceiling is about 70 tokens/s. Expect **~40–55 tokens/s**.
- **A 1,000-token brief:** about 20–25 s to generate, plus about 2–3 s to read a 3k-token prompt.
- **Thinking mode:** the speed per token is the same, but the model first writes hidden reasoning, often 500–2,000 tokens. That adds **~10–50 s** before the answer starts, and the reasoning also takes context space (KV memory).
  - **Off for chat and brief.**
  - Worth testing **on for overnight extraction**, where time is free and quality matters.

## Tools and libraries

| Tool | Status |
|---|---|
| Ollama | installed |
| pymupdf, httpx, pydantic, numpy | already used |
| BM25 | written by us, about 30 lines |
| Storage | files only: JSON for cards and chunks, `.npy` for vectors; no database |
| PaddleOCR-VL runtime | **new dependency, needs approval.** The PaddleOCR package or llama.cpp; Windows support to check |

**Ollama pulls needed:**
- `qwen3.5:4b`
- `qwen3-embedding:0.6b`
- `qwen3.5:9b` only if the pilot needs it

Check the exact tags on ollama.com first. Web sources disagree on them.
