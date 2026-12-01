# 01 — PRD: Wildfire Planning Cell Assistant

## 1. Overview
**Name:** Wildfire Planning Cell Assistant (working name; repo `stage_dete`).
**Pitch:** A desktop tool for a fire-service planning cell that turns a precomputed fire-spread simulation (a time series of cumulative polygons) plus geospatial and weather context into a deterministic **Situation Object**, drives doctrine retrieval from it, and has an LLM write a French operational brief (SAOIECL) and answer questions grounded in both.

## 2. Problem statement
- Planning cells (not field commanders) receive a series of simulated fire polygons but must manually work out what they mean: which houses, campsites, roads, water points and teams are hit, and when.
- A plain RAG over doctrine returns textbook answers because it knows nothing about the actual fire.
- Alternatives today: manual GIS work, phone calls, experience. Slow, inconsistent, hard to audit.
- Existing asset: a working doctrine RAG engine (`D:\DATA\firefighter-rag`) and a prototype web app there (shapefile upload, weather, OSM layers, scenario chat).

## 3. Goals and non-goals
**Goals (v1)**
- G-1 Compute every number (ETA, distance, slope, evacuation window) in code, never in the LLM.
- G-2 Build a ranked, compact situation rendition (~1–2k tokens) that makes LLM answers situation-specific.
- G-3 Retrieve doctrine automatically from findings (trigger rules) and cite it.
- G-4 Produce a French SAOIECL brief and scoped Q&A, framed as decision support.
- G-5 Work per département (Var 83 has dev data, Aude 11 hosts the first real test fire); no hardcoded bounds, France-wide later.

**Non-goals (v1):** running a fire simulation; what-if scenario comparison; field/mobile use; accounts and multi-user; modifying the RAG engine internals; team-safety module, decision log, automated LLM evaluation, France-wide performance work (see §7).

## 4. Personas
| Persona | Context | Needs |
|---|---|---|
| **Planning-cell analyst** (primary) | Desktop in a command post, decent connectivity, simulated polygons delivered before the app runs | Fast, auditable picture of what the fire hits and when; a draft brief to edit; ability to ask "what about this valley / this campsite?" |
| **Commander / reader** (indirect) | Reads the exported brief | Short, prioritised, cited, clearly marked as decision support |

## 5. Feature list
| ID | Feature | Priority | Description |
|---|---|---|---|
| F-1 | Incident loader & validation | Must | Load a time series of N polygons (GeoJSON/GPKG/zipped shapefile; the real test file has 235) with a time per polygon, reproject to EPSG:2154, repair, detect cumulative vs front, report. |
| F-2 | ToA surface & spread metrics | Must | Time-of-arrival raster, `arrival_time(geometry)`, area/perimeter/ROS by sector, active perimeter, stalls, wind consistency check. |
| F-3 | Static layers | Must | DEM derivatives, fuel mapping/continuity, OSM layers, road graph, WUI, `WaterPointProvider` (OSM), cached per département. |
| F-4 | Weather | Must | Open-Meteo client with cache; wind shifts, gust peaks, humidity minima, dryness proxy, sunrise/sunset. |
| F-5 | Situation Object & analyses | Must | Pydantic schema v1.0; analyses 1–7 as pure functions; findings with severity/ETA; `render_for_llm(situation, focus)`. |
| F-6 | Doctrine retrieval & trigger engine | Must | `DoctrineRetriever` wrapping the RAG; YAML rules → French queries → passages with citation ids attached to findings. |
| F-7 | Brief generator | Must | SAOIECL brief in French; editable; export Markdown (Must), DOCX (Should), PDF via print (Could). |
| F-8 | Chat Q&A with click-to-ask | Must | Question + focused situation + doctrine → streamed answer; spatial scope from a clicked point or drawn sector. |
| F-9 | Map UI | Must | Layers, time slider over the whole simulated duration, findings list by urgency, provenance badges with age, dark/light themes. |
| F-10 | Incident management & config | Must | Create/open/rename/delete incidents (file-based), one `config.yaml` of thresholds, swappable LLM provider, build status. |
| F-11 | Candidate routes | Should | From a clicked base point to key areas, excluding roads cut before arrival, with travel estimate. |

## 6. User stories
- US-1 (F-1) As an analyst, I load the 12 polygons and see whether they are valid and cumulative, so I trust the input.
- US-2 (F-2) As an analyst, I click any point and get its ETA in minutes, so I can sanity-check the simulation.
- US-3 (F-5, F-9) As an analyst, I see assets reached, sorted by ETA and evacuation window, so I know what is most urgent.
- US-4 (F-4) As an analyst, I see wind shifts, gust peaks and sunset on the same timeline as the ETAs.
- US-5 (F-6, F-7) As an analyst, I generate a French SAOIECL brief whose doctrine statements cite retrieved passages.
- US-6 (F-8) As an analyst, I click a valley or a school and ask a question; the answer uses only that area's findings.
- US-7 (F-7) As an analyst, I edit the brief and export it to Markdown/DOCX for the commander.
- US-8 (F-5, F-9) As an analyst, I see what data is missing or stale (weather age, OSM-only water) instead of silent guesses.
- US-9 (F-11) As an analyst, I click a base point and get candidate routes to key areas that avoid roads cut early.
- US-10 (F-10) As an analyst, I tune thresholds in one config file and switch the LLM provider without code changes.

## 7. Out of scope / later (v2+)
| ID | Item |
|---|---|
| L-1 | Safety (LCES-style) module with team positions (spec analysis 8) |
| L-2 | Resources on scene and decisions log (main courante) fed back into context |
| L-3 | LLM evaluation harness (numbers-in-situation, citation, data-gap and scenario-sensitivity checks), 10–20 scenarios |
| L-4 | France-wide scaling: profiling, lazy per-département loading, tile caching |
| L-5 | Météo-France IFM, PEI/DFCI water points, smoke-path corridor for hazards |
| L-6 | What-if scenarios (`scenario_id` field is reserved in the data model now) |
| L-7 | Overseas territories (EPSG:2154 is metropolitan only) |

## 8. Success metrics
| ID | Metric | Target |
|---|---|---|
| M-1 | ETA accuracy on synthetic constant-rate circle fire | within ±1 grid cell of analytic value |
| M-2 | Raw polygons → Situation Object for a 20 × 20 km incident (the real Rebaute file), caches warm | ≤ 60 s |
| M-3 | Brief generated on a test fire | ≤ 90 s with local 7B model; every triggered rule yields ≥ 1 cited passage or an explicit "not covered" |
| M-4 | Numbers in brief that are absent from the situation rendition (manual check in v1) | 0 |
| M-5 | Planning-cell reviewer rating of brief usefulness on 3 test fires | ≥ 4 / 5 |

## 9. Assumptions, risks, constraints, open questions
**Constraints (from the user):** per-département pipelines (Var and Aude data on hand); French doctrine RAG exists and is not modified; precomputed polygons only; free weather API; OSM-only water points; single polygon set per incident; desktop with decent connectivity; cache everything fetched; LLM provider swappable.

**Decisions made in interview:** new repo wrapping the RAG in-process; swappable LLM, default local Ollama; MVP = spec phases 1–6; single-user local app; both themes; real polygons, DEM and vegetation files exist.

### Assumptions (one place; review all)
| ID | Assumption |
|---|---|
| A-1 | New repo root is `D:\DATA\stage_dete`; docs in `docs/`. The prototype in `firefighter-rag/backend` is a source of reusable code only. |
| A-2 | Each polygon is a cumulative fire state at a known time after t0. Time comes from an attribute (`time`, `t`, `minutes`, `hours`, `datetime`) else from file order with a user-supplied `step_minutes` and `first_polygon_min`. If neither is given, the total simulated duration is used (`duration_min`, default 720 = 12 h): the first polygon is the state at t0 (initial burned area, `first_polygon_min` = 0) and the last is at t0 + duration, evenly spaced (real 235-polygon file: ≈ 3.08 min per step). This default is an assumption, reported in `data_gaps`; all ROS values depend on it. |
| A-3 | Brief format is SAOIECL (Situation, Anticipation, Objectifs, Idée de manœuvre, Exécution, Commandement, Logistique) until a cell template is supplied. |
| A-4 | Severity by time: `critical` ETA ≤ 60 min or evacuation window ≤ 0; `high` ≤ 180 or evacuation window ≤ 30 min; `medium` ≤ 360; `low` otherwise. All in config (`thresholds.severity`). |
| A-5 | Truck-usable roads by `fclass`: motorway…residential, unclassified, service, living_street, and `track_grade1`–`track_grade2`. The width rule (≥ 3.0 m) is not applicable because the OSM extract has no `width`; this is reported in `data_gaps`. Speeds per class in config. |
| A-6 | Default evacuation times (min): school 45, care home 180, hospital 240, lodging (hotel/dormitory) 90, other ERP 60, residential cluster 60. To be validated by a practitioner. |
| A-7 | WUI buffers 50 m and 100 m (building ↔ flammable fuel adjacency). |
| A-8 | Wind shift = direction change ≥ 45° within 3 h; gust peak flag ≥ 50 km/h. |
| A-9 | Open-Meteo is queried with the Météo-France model if available (verify model names/limits in current docs at implementation), else `best_match`. Past incidents use the historical/archive endpoints. |
| A-10 | Inputs are inspected (see `07-inputs-checklist.md` §A): OSM = per-département `display_*` GeoJSON in WGS84; DEM 30 m and vegetation 10 m binary rasters (EPSG:2154 COG) on `//nas70b642`; canopy height 10 m. Sensitive sites are derived from the buildings layer (`type` + name matching), with weak coverage for campsites and care homes; PEI/hydrants are absent. Both are reported as `data_gaps` (07 items 17, 17b). |
| A-11 | Local `qwen2.5:7b-instruct` may produce weak SAOIECL briefs; the provider interface allows a bigger local or API model. |
| A-12 | Single user, no authentication; backend binds to 127.0.0.1. |
| A-13 | Dryness proxy = class from days since ≥ 2 mm rain, 7-day mean max temperature, minimum RH; class boundaries in config. |
| A-14 | Grid 25 m; working CRS EPSG:2154; display CRS EPSG:4326. |
| A-15 | Active perimeter = segments whose ROS ≥ 50 % of head ROS; head ROS is the 95th percentile of vertex ROS. |
| A-16 | At most 8 doctrine queries per brief, top 3 passages each (RAG default `FINAL_TOP_K`). |
| A-17 | Frontend: Vite + React + TypeScript + MapLibre GL, plain CSS variables (no component library). |
| A-18 | DOCX export with `python-docx`; PDF via browser print stylesheet. |
| A-19 | A synthetic test fire is built first; real polygons plug in once their format is known. |
| A-20 | Dark theme default; light theme toggle; UI and brief in French; code and identifiers in English. |
| A-21 | The first real test fire is the **Rebaute fire in the Aude (11)**, not the Var: 235 cumulative polygons from 2 056 ha to about 19 960 ha. OSM exists for all 96 départements and vegetation/DEM are France-wide, so Aude is built through the same per-département caches. Campsites are dropped from the sensitive-site set. |

### Risks
| ID | Risk | Mitigation |
|---|---|---|
| R-1 | Qdrant is single-process: the prototype or any other RAG consumer running at the same time blocks the app. | Document it; clear error in the UI health check. |
| R-2 | The RAG engine needs CUDA and imports `config` from its own repo. | `DoctrineRetriever` isolates it; `FakeRetriever` for tests and CPU-only dev. |
| R-3 | 7B model ignores prompt rules (invents numbers/doctrine). | Compact rendition, strict prompt, v2 automated checks; manual number check in v1. |
| R-4 | Simulation polygon semantics or CRS are unknown. | Loader detects and reports; blocking errors are explicit. |
| R-5 | Overpass/Open-Meteo limits or outages. | Cache; stale-data warnings; data_gaps entries. |

### Open questions
- Q-1 Does the planning cell have a brief template/sample to replace A-3?
- Q-2 Real polygon file format and attributes (resolve by inspection).
- Q-3 Practitioner validation of A-4…A-8 thresholds.
- Q-4 Is `QDRANT_DIR` in `firefighter-rag/config.py` relative (affects how the engine is imported)?
- Q-5 (open) Real time per polygon and real t0 of the Rebaute run. Known: the full simulation lasts 12 h. Unknown: step, first-polygon time, ignition point and date. A-2 equal-spacing default applies; ignition defaults to the centroid of polygon 1 (lon 2.670, lat 43.094) with a warning; t0 (date/time, needed for weather) must be entered by the user.
