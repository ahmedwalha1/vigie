# 06 — Implementation plan

One task = one AI coding session. After each task: run tests, run the demo if one exists, commit. Tasks are in dependency order. Feature links are to `01-PRD.md`; requirement IDs to `02-requirements.md`.

## 1. Architecture overview
```
stage_dete/
  CLAUDE.md  config.yaml  rules.yaml  pyproject.toml
  config/fuel_mapping.yaml
  docs/
  fixtures/                 # synthetic circle fire + tiny OSM/DEM/veg
  data/                     # gitignored caches and incidents
  cell/
    config.py store.py cli.py
    incident/  loader.py validate.py toa.py spread.py
    layers/    terrain.py fuel.py osm.py roadgraph.py wui.py water.py weather.py
    analyses/  exposure.py access.py terrain.py fuel.py weather.py water.py hazards.py
    situation/ model.py builder.py render.py
    doctrine/  retriever.py triggers.py
    llm/       provider.py ollama.py openai_compat.py prompts.py brief.py chat.py
    export/    markdown.py docx.py
    api/       app.py routes_*.py sse.py
  tests/
  frontend/ (Vite + React + TS + MapLibre)
```
Flow: loader → toa/spread → (layers) → analyses → builder → `situation.json` → triggers → retriever → brief/chat → API → UI.

## 2. Phases and tasks

### Phase 0 — Setup
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-1 | Scaffold repo: pyproject, `cell` package, `config.yaml` loader with documented defaults (A-4…A-8, A-14–A-16), pytest, ruff, CLI skeleton (F-10; FR-60, NFR-12) | `pyproject.toml`, `cell/config.py`, `cell/cli.py`, `config.yaml`, `tests/test_config.py` | — | `pytest` passes; `python -m cell.cli show-config` prints values and hash |
| T-2 | Read `D:\DATA\firefighter-rag` (`rag_engine.py`, `config.py`); write `docs/rag-interface.md`; implement `DoctrineRetriever` + `FakeRetriever` with citation ids (F-6; FR-39, FR-40) | `cell/doctrine/retriever.py`, `docs/rag-interface.md`, `tests/test_retriever.py` | T-1 | Fake tests pass; real retriever returns passages for "chimney effect" in a manual script (needs GPU); resolves Q-4 |
| T-3 | Synthetic fixtures: circle fire (r = 100 m/min × t, 12 h, with 12-step and 235-step variants, cumulative) and a non-nested "front" variant; tiny OSM/DEM/veg fixtures with a school, road, dead end, power line, water point (NFR-5, A-19) | `fixtures/`, `tests/fixtures_gen.py` | T-1 | Fixtures regenerate deterministically; geometry sanity tests pass |

### Phase 1 — Foundations (demo: load polygons, query ETA for any point)
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-4 | Polygon loader: GeoJSON/GPKG/shp-zip, time assignment (attribute, or `step_minutes` + `first_polygon_min`), reprojection to 2154, geometry repair (F-1; FR-1–FR-4) | `cell/incident/loader.py` | T-3 | Tests cover each format, missing CRS, duplicate/out-of-order times; the real 235-polygon Rebaute file loads |
| T-5 | Semantics detection, cumulative union, ValidationReport, ignition/t0 handling (FR-5–FR-7) | `cell/incident/validate.py` | T-4 | AC F-1 scenarios pass |
| T-6 | ToA raster with interpolation and `arrival_time` for point/line/polygon (F-2; FR-8, FR-9, NFR-1) | `cell/incident/toa.py` | T-5 | Circle fire: ETA at 3 km = 30 min ± 1 cell; 20 × 20 km grid < 10 s |
| T-7 | Spread metrics: area, perimeter, growth, sector ROS, head ROS/direction, active perimeter, stalls/accelerations (FR-10, FR-11, FR-13) | `cell/incident/spread.py` | T-6 | Circle fire head ROS 100 ± 5 m/min; stall fixture flagged |
| T-8 | Incident store (create/list/get/rename/delete, atomic writes, id validation) and `cli demo-eta` (F-10; FR-59) | `cell/store.py`, `cell/cli.py` | T-5, T-6 | `python -m cell.cli demo-eta <file> --lon --lat` prints ETA; traversal ids rejected in tests |

### Phase 2 — Static layers (demo: exposure and roads-cut tables for a test fire)
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-9 | DEM derivatives: slope, aspect, ridges, thalwegs, chimney candidates, per-département cache + manifest, from the 30 m NAS DEM clipped to the département + margin (F-3; FR-14, FR-20) | `cell/layers/terrain.py` | T-1, T-3 | Synthetic valley fixture yields one thalweg and chimney flag when wind-aligned; cache skip on 2nd run |
| T-10 | Merge the 7 binary NAS vegetation rasters (10 m) into one categorical fuel raster per département via `config/fuel_mapping.yaml`; continuity; crown-fire flag from canopy height (verify units/nodata first); report overlaps (FR-15) | `cell/layers/fuel.py`, `config/fuel_mapping.yaml` | T-3 | Fuel raster for Aude (and Var) built from the NAS rasters; class shares and overlaps printed |
| T-11 | OSM ingestion: `display_*` GeoJSON → per-département projected GPKG/Parquet with spatial index; derive sensitive sites by the rules in 07 §A.2 (FR-16, FR-20) | `cell/layers/osm.py` | T-1 | `cli build-cache --dept 11 --step osm` produces layers; counts logged |
| T-12 | Road graph with truck-usable edges (by `fclass`, A-5), dead ends, single-access zones (bridges/articulation) (FR-17) | `cell/layers/roadgraph.py` | T-11 | Fixture dead end and bridge detected; unusable track excluded |
| T-13 | WUI polygons and `WaterPointProvider` + OSM implementation (water polygons, waterways, flagged pools; FR-18, FR-19) | `cell/layers/wui.py`, `cell/layers/water.py` | T-10, T-11 | Fixture building next to shrub appears in WUI at 50 m; water provider returns fixture point |

### Phase 3 — Weather (demo: weather timeline joined to ETA timeline)
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-14 | Open-Meteo client (forecast + historical/archive, model choice per A-9 verified against current docs), on-disk cache with `fetched_at`, offline fallback (F-4; FR-21–FR-23) | `cell/layers/weather.py` | T-1 | Recorded-response tests pass offline; cache hit works with network disabled |
| T-15 | Derived events: dryness proxy, wind shifts, gust peaks, RH minima, sunrise/sunset (FR-24–FR-26) | `cell/layers/weather.py` | T-14 | 60° rotation in 2 h → one shift; sunset matches known value ± 2 min |
| T-16 | Join weather with spread: head-direction vs wind consistency notes (FR-12) | `cell/incident/spread.py` | T-7, T-15 | Fixture with 90° mismatch gets a note |

### Phase 4 — Situation Object (demo: situation.json and rendition for a test fire)
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-17 | Pydantic models for Situation, Finding, severity rules; JSON Schema export (F-5; FR-27, FR-35, A-4) | `cell/situation/model.py` | T-1 | Schema file exported; severity table-tests pass |
| T-18 | Analysis 1 Exposure with evacuation windows (FR-28) | `cell/analyses/exposure.py` | T-6, T-13, T-17 | School at 40 min → critical, window −5 min with 45 min evac time |
| T-19 | Analysis 2 Access: roads cut, dead ends, single-access, only-route-cut (FR-29) | `cell/analyses/access.py` | T-12, T-17 | Fixture road crossing at known ETA is cut at that time |
| T-20 | Analyses 3 and 4: terrain and fuel under the front (FR-30, FR-31) | `cell/analyses/terrain.py`, `cell/analyses/fuel.py` | T-7, T-9, T-10, T-17 | Thalweg crossing ETA correct on fixture; fuel break found |
| T-21 | Analysis 5 Weather impact timeline incl. sunset-before-ETA (FR-32) | `cell/analyses/weather.py` | T-15, T-18, T-17 | Fixture with sunset at 150 min and key ETA 200 min emits the finding |
| T-22 | Analysis 6 Water coverage and reachability (FR-33) | `cell/analyses/water.py` | T-12, T-13, T-18 | Uncovered zone listed when nearest water point > 1000 m |
| T-23 | Analysis 7 Hazards: power lines, gas, fuel stations from OSM, optional `paths.hazards_extra` (FR-34) | `cell/analyses/hazards.py` | T-6, T-11, T-17 | Fixture power line crossing ETA correct |
| T-24 | Situation builder: orchestrates steps, writes `situation.json`, provenance, `data_gaps`, `status.json`, deterministic output (FR-36, FR-38, FR-62, NFR-2, NFR-4) | `cell/situation/builder.py` | T-18–T-23 | `cli build <incident>` on fixture twice yields identical JSON (excluding `fetched_at`) |
| T-25 | `render_for_llm` with ranking, token budget and spatial focus (FR-37) | `cell/situation/render.py` | T-24 | 1–2k token output on test fire; focus excludes out-of-scope findings; snapshot test |

### Phase 5 — Doctrine, brief, chat (demo: brief with doctrine citations)
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-26 | Trigger engine and `rules.yaml` (9 rules from the spec, wording validated against corpus with real retriever), caps, dedupe, citation attachment, `doctrine.json` (F-6; FR-41–FR-43) | `cell/doctrine/triggers.py`, `rules.yaml` | T-2, T-24 | Rule tests with fake retriever; manual run shows sensible passages per rule |
| T-27 | LLM provider interface + Ollama + OpenAI-compatible, streaming (F-10; FR-61, NFR-6) | `cell/llm/provider.py`, `ollama.py`, `openai_compat.py` | T-1 | Fake provider tests; manual stream from Ollama |
| T-28 | Prompts (FR-45 rules) and brief generator with versions; Markdown export (F-7; FR-44–FR-47) | `cell/llm/prompts.py`, `brief.py`, `cell/export/markdown.py` | T-25, T-26, T-27 | `cli brief <incident>` prints a seven-section French brief with `[D#]` citations that all exist |
| T-29 | Chat backend with focus handling and history (F-8; FR-50–FR-53) | `cell/llm/chat.py` | T-25, T-26, T-27 | Same question with two different foci yields different prompts (unit test on prompt) |
| T-30 | DOCX export (FR-48) | `cell/export/docx.py` | T-28 | DOCX opens with headings and citations list |

### Phase 6 — API and UI (demo: full workflow in browser)
| ID | Task | Files | Depends | Done when |
|---|---|---|---|---|
| T-31 | FastAPI app: health, config, incidents, build/status, situation, findings, eta, layers, doctrine endpoints; background job; 127.0.0.1 bind; upload caps (F-10; NFR-11) | `cell/api/*` | T-8, T-24, T-26 | API tests via TestClient; OpenAPI lists all routes in `05-backend-schema.md` |
| T-32 | API: weather refresh, brief generate (SSE), briefs list/get/put/export, chat SSE/history (FR-63) | `cell/api/*` | T-28–T-31 | SSE tested with fake LLM; refresh marks briefs outdated |
| T-33 | Frontend scaffold: Vite/React/TS, theme tokens (dark/light), S-1, S-2 with validation report, S-4 (FR-58, FR-59) | `frontend/src/*` | T-31 | Create incident from UI with fixture; theme toggle persists |
| T-34 | Workspace map: MapLibre, polygons by hour, asset layers, layer panel, time slider, ETA tool (FR-54, FR-55) | `frontend/src/map/*` | T-33 | Slider hour 3 highlights assets ETA ≤ 180; keyboard step works |
| T-35 | Findings tab with provenance badges, data gaps, selection ↔ map (FR-56, FR-57) | `frontend/src/panels/Findings*` | T-34 | Click row zooms to feature |
| T-36 | Brief tab: generate (SSE), editor, versions, export, citation side list, outdated banner | `frontend/src/panels/Brief*` | T-32, T-35 | End-to-end brief on fixture with fake or real LLM |
| T-37 | Chat tab with click-to-ask and polygon focus (FR-51–FR-53) | `frontend/src/panels/Chat*` | T-32, T-35 | Focus chip appears and request includes focus |
| T-38 | Candidate routes: `cell/analyses/routes.py`, endpoint, UI tool, default origins from `paths.fire_stations` (F-11; FR-64) | `cell/analyses/routes.py`, API, frontend | T-12, T-19, T-34 | Route avoids road cut at fixture; "no route" reports the blocking edge |
| T-39 | Hardening and demo: the real Rebaute (Aude) polygon file, update docs with discovered formats, README quickstart, Q-1…Q-5 closed or logged (A-19) | `README.md`, docs | T-37, T-38 | Full journey J-1…J-7 passes manually; M-1…M-4 measured and recorded |

## 3. Dependency order
T-1 → (T-2, T-3) → T-4 → T-5 → T-6 → T-7 → T-8; layers T-9…T-13 need T-3 (and T-1); weather T-14 → T-15 → T-16; analyses T-17…T-23 need ToA + layers; T-24 → T-25; T-26/T-27 → T-28/T-29; API T-31/T-32 before UI T-33…T-37; T-38 after routes prerequisites.

## 4. Testing strategy
| Phase | Tests |
|---|---|
| 0–1 | Unit: loader formats, semantics, ToA/ROS on analytic circle fire (NFR-5) |
| 2 | Unit on fixtures (valley, dead end, WUI); cache idempotence |
| 3 | Offline recorded-response tests; no live network in CI |
| 4 | One unit test per analysis; determinism test; rendition snapshot |
| 5 | Fake retriever and fake LLM; prompt-content assertions; manual real-RAG run |
| 6 | API tests with TestClient; `npm run build` type-check; manual checklist J-1…J-7; Playwright smoke optional |
| v2 | LLM evaluation harness (L-3) |

## 5. Environment and deployment
- Setup: `python -m venv .venv`, `pip install -e .[dev]`, `cd frontend && npm install`.
- Env vars (names only): `CELL_DATA_DIR`, `CELL_CONFIG`, `OLLAMA_HOST`, `LLM_API_BASE`, `LLM_API_KEY`, `LLM_MODEL`, `HF_HUB_OFFLINE`.
- Run: `ollama serve`; `python -m uvicorn cell.api.app:app --host 127.0.0.1 --port 8001`; `cd frontend && npm run dev` (proxy `/api` → 8001).
- Close the prototype backend before starting (single-process Qdrant lock, R-1).
- Cache build: `python -m cell.cli build-cache --dept 11`.
- CI: none required (local project); `pytest` + `ruff` + `npm run build` before commit.

## 6. Risks and mitigations
See PRD R-1…R-5. Additional: T-6 and T-9 are the most numerically delicate; keep their analytic tests strict. If cold département caches are too slow, tile by bounding box of the incident (+ margin) rather than whole département (A-14 stays valid).

## 7. Definition of done (v1)
- J-1 to J-7 work end to end on the real Rebaute (Aude) polygon set and the synthetic fires.
- All Must FR and AC satisfied; unit suite green without GPU/network.
- M-1…M-4 measured and noted in `README.md`; open questions Q-1…Q-4 answered or still listed.
- Thresholds documented in `config.yaml`; practitioner validation requested (Q-3).

## 8. Prompting tips for the coding tool
Read `/docs` and `CLAUDE.md` first; do one task at a time, in order; run tests and the phase demo after each; commit after each; ask before changing the schema (05) or adding a dependency; never modify `D:\DATA\firefighter-rag`; record any decision not in the docs in `docs/decisions.md`.
