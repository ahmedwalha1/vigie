# rag_cards: doctrine PDFs -> verified rule cards + tagged chunks (standalone, local)

Independent of `cell/`. Everything runs locally (Ollama: `qwen3.5:4b`, `qwen3-embedding:0.6b`).
Design: `docs/knowledge-acquisition-design.md`, `docs/models-and-architecture.md`.

```
python -m rag_cards.cli parse all        # PDF -> pages: headers/footers removed, tables as markdown, noise pages flagged
python -m rag_cards.cli sections all     # pages -> heading tree + tags (level, phase, topic from vocabulary.yaml)
python -m rag_cards.cli chunks all       # sections -> chunks (~1,000 chars, tables whole, header path)
python -m rag_cards.cli index            # embed ~200-char pieces of each chunk -> work/index/ (a chunk scores as its best piece)
python -m rag_cards.cli extract <stem>   # LLM card candidates per rule-bearing section, resumable
python -m rag_cards.cli validate <stem>  # checks -> cards/*.yaml (draft) + work/candidates/<stem>.rejects.json
python -m rag_cards.cli review           # eval/review_queue.md: draft cards in review order
python -m rag_cards.cli ask "question"   # hybrid search + gates + cited answer
python -m rag_cards.cli match situation.json   # cards that apply / are unknown for a Vigie situation
python -m rag_cards.cli brief situation.json   # the brief's "Doctrine applicable" section (French, cited, code only)
python -m rag_cards.eval.run [--rerank] [--heldout]   # recall@5, MRR, latency (tuned set, or held-out set)
python -m rag_cards.eval.judge          # answer@1/@5 of production search on all eval sets (answer judge)
pytest rag_cards
```

- **Noise pages** (`pdf_pages.noise`): empty, image_only, cover, toc, front_matter, glossary, revision_log, garbled. Word lists in `FRONT`.
- **Extraction** (`extract.py`) in three LLM steps: (1) per section window, the cards' quote/statement/action; (2) per card, the
  conditions its quote states, seen alone with the term meanings; (3) a yes/no check of each condition against its quote
  (`cli verify <stem>` applies it to older candidates). Hourly-weather conditions of one quote form one same-hour group.
  Every LLM call uses one context size (`search.LLM_CTX`): changing `num_ctx` makes Ollama reload the model (7.5 s).
- **Card checks** (`validate.check`). A card is rejected for a non-verbatim quote, statement numbers absent from the quote (sign
  included), or a duplicate quote. A *condition* is dropped (card kept, warning written) when: unknown term; value not allowed; word
  value absent from the quote; number absent from the quote; `==` on a measurement; value outside the term's plausible `range`;
  number not followed by the term's unit (`400 m/h` is not km/h); quote missing the term's words (`quote_rx`) or about something else
  (`not_rx`: aircraft transit is not fire arrival); contradictory bounds (a classification table). "max" limits are flipped to `>`:
  the card applies when the limit is exceeded. Same-id clashes are renamed; tags come from the section with the same heading path.
- **Brief** (`brief.py`): no LLM. For each matched card it prints:
  - the statement;
  - the facts that triggered it, taken from the data (e.g. `vent moyen 33.4 > 27 (H+1)`);
  - the verbatim quote as the doctrine;
  - the action, labelled "rédigée par l'outil, à valider";
  - a `[Cn]` citation, plus "fiche non relue" until the card is reviewed.

  Unknown cards are listed under "À vérifier", with the missing data named. Action numbers must appear in the quote, like statement numbers.
- **Matching** (`match.py`): three-valued. Missing data gives `unknown`, never false; `each` groups must hold in the same row (hour).
  `adapter.py` is the only file that knows Vigie's field names.
- **Chat** (`answer.py`):
  - **Gate 0:** refuses a question whose best match is in another mission's GDO (scope index of 10 non-ingested GDOs, `search.build_scope`, margin 0.04) and names that GDO.
  - **Search:** BM25 (query expanded with glossary acronyms) + dense on ~200-char pieces, fused per chunk; top 10 chunks, reranked by the LLM (`search.rerank`, +2 s), best 5 kept.
  - **Gate 1:** refuses when the best piece cosine is under 0.58; the LLM is not called.
  - **Gate 2:** flags sentences without a valid `[Dn]`, or with a number absent from the cited passages.
  - `python -m rag_cards.eval.run --rerank` measures retrieval with reranking.
- Cards stay `status: draft` until a human sets `reviewed`.
