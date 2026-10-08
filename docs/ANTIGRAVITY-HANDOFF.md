# Handoff prompt for Antigravity (final)

Copy everything below the line into Antigravity. Also copy section "Hard rules" into whichever instruction/rules file Antigravity reads, since it may not read `CLAUDE.md`.

Before you start, as the human: (1) copy `C:\Users\lenovo\Downloads\rebaute_real_inHeight_MNH_mean.geojson` to `D:\DATA\stage_dete\fixtures\real\` (it is gitignored); (2) make sure Python 3.11 and Node 20+ are installed; (3) have the NAS `//nas70b642` reachable when Phase 2 starts.

---

You are implementing the **Wildfire Planning Cell Assistant** in `D:\DATA\stage_dete`. All decisions are made and documented. Your job is to execute the plan faithfully, not to redesign it.

## 1. Read first, fully, in this order
`CLAUDE.md`, `docs/01-PRD.md`, `02-requirements.md`, `03-app-flow.md`, `04-design-brief.md`, `05-backend-schema.md`, `06-implementation-plan.md`, `07-inputs-checklist.md`. IDs (F-, FR-, NFR-, A-, Q-, T-) are the shared vocabulary: cite them in commits and code comments. When docs conflict, the order of precedence is: `07` (inspected facts) > `02` > `05` > `06` > the rest. Report any conflict you find.

## 2. What the product is (one paragraph)
A desktop tool for a fire-service planning cell. Input: a time series of precomputed **cumulative fire polygons** (the real test file has 235 polygons, ≈ 12 h, Aude fire "Rebaute"). Deterministic code computes a **Situation Object** (ETAs, exposure, roads cut, terrain, fuel, weather, water, hazards). Trigger rules turn findings into French doctrine queries sent to an existing RAG engine. An LLM writes a French SAOIECL brief and answers scoped questions. **The LLM never computes numbers.**

## 3. Facts about the real inputs (already inspected, do not re-derive; see 07 §A)
- **Fire polygons**: GeoJSON EPSG:4326, 235 polygons, only an `id` field, no time attribute, nested/cumulative, 2 056 ha → 19 960 ha, up to 16 767 vertices, 1 invalid geometry. Timing is assumed: evenly spaced from t0 (first polygon) to t0 + 12 h (A-2). Must also accept shapefile (zip) and GeoPackage.
- **Vegetation**: 7 binary (0/1) uint8 rasters, 10 m, EPSG:2154, France-wide, on `//nas70b642/data/vegetation/...`; mutually exclusive classes. Merge into one categorical raster per département (07 §A.1). Canopy height rasters are at `…/vegetation/height/france/2026/`.
- **DEM**: 30 m EPSG:2154 COG on the NAS (`paths.dem`).
- **OSM**: `D:\osm\sf-osm-data-engine\output_data\geojson\by_department\<name>\display_*.geojson` (15 layers, WGS84). Buildings (927k features, 555 MB) and roads are huge: **convert once to GPKG/Parquet, never load the GeoJSON at runtime or in tests**. Roads lack `surface`/`width`/`access` (use `fclass`, A-5). Sensitive sites come from building `type` and accent-insensitive name matching (07 §A.2); **campsites are not handled**. No hydrants: water = water polygons, waterways, flagged swimming pools.
- Département folders are named (`var`, `aude`); cache keys use `department_code` (83, 11).
- Python 3.11 only (3.14 is also installed: do not use it, geo wheels are missing). The RAG's own `.venv` has no geo libs.

## 4. Hard rules
1. **Never modify, move, or write inside** `D:\DATA\firefighter-rag`, `D:\osm\...`, or the NAS `//nas70b642`. All are read-only inputs. Write only inside `D:\DATA\stage_dete`.
2. **Follow `docs/06-implementation-plan.md` in order, one task at a time.** Never start a task before its dependencies are done. Do not combine tasks.
3. **A task is done only when its "done when" check passes and `pytest` and `ruff check .` are green.** Show the output. Commit after each task: `T-<n>: <title>`.
4. **Do not change the schema (doc 05), the API, the requirements, or add a dependency without asking first.** If a doc is wrong or impossible, stop and tell the human; do not silently work around it.
5. **Log every decision not covered by the docs** in `docs/decisions.md` (date, task, decision, reason).
6. **The LLM never computes numbers.** All ETAs, distances, slopes, windows come from deterministic code. Analyses are pure functions with no network or LLM access.
7. All thresholds live in `config.yaml`. No magic numbers, no hardcoded département bounds. Never commit secrets, `data/`, `fixtures/real/`, caches, or any large input.
8. Tests run without GPU, Ollama, Qdrant, NAS or network (use `FakeRetriever`, fake LLM, recorded weather, small synthetic `fixtures/`). Tests touching the real files are marked `@pytest.mark.real` and skipped by default.
9. UI text and generated briefs in French; code, keys, logs in English. Follow `docs/04-design-brief.md`. Files are UTF-8.
10. Missing optional inputs degrade gracefully with a `data_gaps` entry; they never crash (FR-36).
11. Do not invent doctrine, test data presented as real, or features beyond the plan. No dead code, no speculative abstractions.

## 5. Reserved tasks: DO NOT implement
These are done by the human with Claude in a separate session:
**T-2, T-6, T-7, T-9, T-12, T-19, T-26, T-28, T-38.**
When the next task in order depends on one of them, **stop**, record it in `docs/handoff-status.md`, and wait. You may create empty module files and function signatures raising `NotImplementedError` only if asked.
Everything else is yours: T-1, T-3, T-4, T-5, T-8, T-10, T-11, T-13 to T-18, T-20 to T-25, T-27, T-29 to T-37, T-39 (each when its dependencies exist).

## 6. Phase gating
Work **one phase at a time**. At the end of a phase:
1. Run the full suite and the phase demo from the plan.
2. Update `docs/handoff-status.md`: tasks done (commit ids), tests added, test output summary, deviations, new entries in `docs/decisions.md`, blockers, and what is waiting on reserved tasks.
3. **Stop and wait** for the human's go-ahead.

## 7. Quality expectations
- Type hints, Pydantic v2 models, small functions; docstrings only where non-obvious.
- Each loader and each analysis has at least one unit test on a **hand-checkable geometry** (for example a circle growing at 100 m/min gives ETA = distance / 100). Never weaken a test to make it pass; report it.
- Performance targets in NFR-1/NFR-2: the real 235-polygon file must load, validate and build its ToA in ≤ 60 s. Resample perimeters before any per-vertex computation (FR-11).
- Atomic file writes; incident ids `^[0-9a-f]{32}$` validated before any path use; API bound to 127.0.0.1 only.
- NAS rasters and large OSM files are read once into local per-département caches (`data/cache/<dept_code>/`) by `python -m cell.cli build-cache --dept <code>`, never at request time.

## 8. Start
1. Confirm you read all eight documents by listing in one line each: the open questions Q-1 to Q-5 and the assumptions A-1 to A-21.
2. Run **Phase 0: T-1 and T-3** (T-2 is reserved). For T-1, create the `.venv` with Python 3.11, the package skeleton, `config.yaml` with the block from `07-inputs-checklist.md` §6, and the config loader.
3. Write `docs/handoff-status.md`, then stop and wait for the go-ahead before Phase 1.
