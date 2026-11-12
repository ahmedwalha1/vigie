# Handoff: wildfire doctrine knowledge base (Vigie)

## Goal
Build a local, grounded doctrine knowledge base for the planning-cell assistant (Vigie). The focus is **knowledge acquisition only**: which PDFs to use and how to extract informative, cited knowledge from them. The Vigie app and its Rebaute/Var data are only a test bench. Better data, weather included, comes later.

## Why
The existing RAG (`D:\DATA\firefighter-rag`, read-only) indexes 17 PDFs, only one of them about wildfires. It gives no page citations, drops tables and images, and answers generically.

## Constraints
- Local only, on this laptop (RTX 4050, 6 GB; Ollama). Nothing leaves the machine, extraction included.
- Never invent doctrine. Every output cites a document and page. The LLM never computes numbers.
- Never modify `firefighter-rag`. Ask before adding a dependency.

## Architecture (proposed, awaiting the user's OK)
1. **Cards first.** Doctrine rules become IF/THEN cards, each with a verbatim quote and page. Code checks their conditions against the fire facts (applies / unknown / not applicable). This step uses no LLM.
2. **Chunks as fallback.** Chunks follow document sections and carry a context header; tables stay whole. Tags are filtered before search. Search is BM25 plus bge-m3, merged with reciprocal rank fusion. A small chunk is matched and its whole section is returned. If no result is strong enough, the answer is "no doctrine found".
3. **Rejected:** GraphRAG (light links between cards instead), agentic RAG, web fallback, and multimodal at query time.
4. **Scale:** retrieval scales well, since brute-force search is fine up to about 100k chunks, after which one function changes. The bottlenecks are LLM extraction time and human review. Hence the rule:
   - core documents get reviewed cards;
   - support documents get tagged chunks only.

## Knowledge model
- **Seven kinds**, each stored its own way:

  | Kind | Stored as |
  |---|---|
  | rule | card |
  | threshold | parameter |
  | decision grid | table |
  | procedure | steps |
  | definition | glossary |
  | principle | card without a condition |
  | experience report | case |

- **Cards use the doctrine's own vocabulary**, not app fields. An adapter maps that vocabulary to whatever data source exists, so reviewed cards survive a change of data.
- **Tags on every unit:** source, authority, date/supersedes, command level (crew, group, column, site commander, anticipation, prefectoral), phase, topic, kind, review status.

## Extraction pipeline
1. Parse the layout.
2. Rebuild the section tree from the headings.
3. Triage each section (command level, phase, kind).
4. Extract with a format per kind, using local Ollama.
5. Verify: verbatim quote, numbers, vocabulary, whether the quote supports the statement, and two-run agreement.
6. Merge across documents.
7. Human review.

**Quality metrics:**
- review acceptance rate
- yield per page
- coverage against the SNF FDF4/FDF5 training referentials
- recall@5

## Corpus facts (measured)
- **Size:** 26 documents, about 1,500 pages, in `D:/DATA/RAG_docs`; registry in `rag_cards/registry.yaml`.
- **Tables:** plain text extraction shreds them. Table detection recovers the grid, but repeats merged cells.
- **Images:** most pages have them. Many are diagrams whose meaning text extraction misses.
- **Sparse documents:**
  - Soutien and the IFM document are image-only.
  - Slide decks carry little text.
- **GTO** mixes crew drill with command-level content, hence the command-level tag.
- **Page numbers:** some in the registry are wrong. Re-check them with the parser.

**Missing PDFs:**
- SDIS 11 departmental wildfire operations order
- column and site command course material
- more experience reports
- INRAE fire-behaviour models
- a text version of the IFM document

## State
- **Docs:**
  - `docs/knowledge-acquisition-design.md` (main design)
  - `docs/rag-engine-design.md` (earlier engine design; partly superseded)
- **Code (`rag_cards/`):**
  - schema, page parser, validator and extractor are scaffolded
  - 7 tests passing
  - `extract.py` still calls the Anthropic API and must move to Ollama
- **Delivered:** explainer video at `D:\DATA\rag_video\out\vigie_explainer.mp4`.
- **Git:** nothing committed.

## Open decisions
- **Architecture:** the user's OK on the architecture above.
- **A.** Use pymupdf only, or add pymupdf4llm/docling? Recommendation: pymupdf only, first.
- **B.** Write cards in the doctrine's vocabulary rather than app fields?
- **C.** Command-level filter: keep column level and above, or include group level?
- **D.** Who reviews the cards, and how many hours? This sets the pilot size.

## Next step (once decided)
Pilot on the GDO FDF, the MGO "choix du type d'attaque" sheet and the aerial resources guide:
1. Run the layout parse and build the section tree.
2. Check the GDO section tree against its table of contents.
3. Check 20 table pages by eye.
