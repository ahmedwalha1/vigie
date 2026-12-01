# 02 — Requirements

IDs: FR = functional, NFR = non-functional, AC = acceptance criteria. "F-n" refers to features in `01-PRD.md`.

## 1. Functional requirements

### F-1 Incident loader
| ID | Requirement |
|---|---|
| FR-1 | The system shall load polygons from GeoJSON, GeoPackage, or zipped shapefile (single file with one feature per time step, or several files; for GeoPackage the layer is selectable). |
| FR-2 | The system shall assign each polygon a time in minutes after t0 per A-2: from a time attribute (`time`, `t`, `minutes`, `hours`, `datetime`) if present, else from file order using `step_minutes` and `first_polygon_min` (default 0), or `duration_min` (default 720) spread evenly from the first to the last polygon. Times must be strictly increasing; duplicates and out-of-order times are blocking errors. Files with only an `id` field use the `duration_min` default and the result is flagged in `data_gaps`. |
| FR-3 | The system shall reproject all geometry to EPSG:2154 and fail with a blocking error if the CRS is missing and cannot be inferred (the user may then specify one). |
| FR-4 | The system shall repair invalid geometries (`make_valid`) and list each repair as a warning. |
| FR-5 | The system shall test containment of polygon *k* in *k+1*; if nested within tolerance 1 % area it records `cumulative`, else `front` and builds the cumulative burned area by union. |
| FR-6 | The system shall require t0 as a timezone-aware datetime and an ignition point; if no ignition is given, it shall default to the centroid of polygon 1 and flag this as a warning. |
| FR-7 | The system shall produce a `ValidationReport` (errors block, warnings do not) shown to the user and stored with the incident. |

### F-2 ToA and spread
| ID | Requirement |
|---|---|
| FR-8 | The system shall rasterize cumulative polygons to a ToA grid (resolution from config, default 25 m) with linear interpolation between consecutive perimeters (distance-to-perimeter). Cells inside the first polygon are `pre_burned` with ToA = `first_polygon_min` (default 0: already burning at t0). Unburned cells are nodata. |
| FR-9 | `arrival_time(geometry) -> minutes since t0 \| None` shall support points, lines (returning first and last contact) and polygons (first contact and area-weighted fraction reached). |
| FR-10 | The system shall compute area (ha), perimeter (m) and growth rate per step and per hour (hourly values interpolated). |
| FR-11 | The system shall compute per-vertex outward normal ROS (m/min) between consecutive perimeters, classify sectors head/flank/rear, and output head ROS (A-15) and head direction per hour. Perimeters shall be resampled to a fixed vertex spacing (config, default 100 m) first; input polygons may exceed 15 000 vertices and 200 time steps. |
| FR-12 | The system shall compare head direction to forecast wind per hour and add a `consistency_notes` entry (data-quality note, not an error) when they differ by more than the config angle (default 60°). |
| FR-13 | The system shall identify the active perimeter per hour (A-15) and flag stalls (head ROS drop ≥ 50 % between consecutive hours) and accelerations (rise ≥ 100 %). |

### F-3 Static layers
| ID | Requirement |
|---|---|
| FR-14 | From the DEM the system shall compute slope, aspect, ridgelines and thalwegs (flow accumulation or curvature) and flag chimney candidates: slope ≥ config (default 25°), narrow valley, axis within ±30° of the wind direction. |
| FR-15 | The system shall merge the per-type binary vegetation rasters (pin, chene, conifers, feuillus, mixed, shrubland, grassland; 10 m, EPSG:2154) into one categorical fuel raster using the internal taxonomy (`forest_conifer` with `pine` flag, `forest_broadleaf`, `forest_mixed`, `shrub_garrigue`, `grass`, `other_unclassified`) via `config/fuel_mapping.yaml`; cells in no layer are `other_unclassified`, and overlaps are reported. It shall derive patch continuity and, from the canopy height rasters, a crown-fire potential flag. |
| FR-16 | The system shall load the per-département `display_*` OSM layers (Var and Aude checked) (roads with `fclass` incl. `track_gradeN`, `maxspeed`, `oneway`, `bridge`, `tunnel`; buildings with `type`; water polygons and waterways; swimming pools; electric lines/substations/transformers; gas lines; fuel stations; fire stations; railways) from GeoJSON, convert them once to per-département projected GPKG/Parquet, and record absent attributes (`surface`, `width`, `access`, power towers, hydrants, campsites/care homes/hospitals) as `data_gaps`. Sensitive sites are derived from the buildings layer by the rules in `07-inputs-checklist.md` §A.2 (`type` values and accent-insensitive name matching, plus caravan clusters as campsite proxy), merged with `paths.sensitive_sites` when provided; reduced coverage for campsites and care homes is reported in `data_gaps`. |
| FR-17 | The system shall build a routable road graph, derive dead ends and single-access zones (bridges/articulation points whose smaller side contains buildings), and mark truck-usable edges (A-5). |
| FR-18 | The system shall derive WUI polygons from building–fuel adjacency using the configured buffers (A-7). |
| FR-19 | Water points shall be obtained through a `WaterPointProvider` interface; the OSM implementation covers water polygons (lakes, reservoirs), waterways and swimming pools (pools are low-confidence and flagged `private` when `access=private`); hydrants/tanks are absent from the current extract and reported in `data_gaps`. |
| FR-20 | Static layers shall be cached per département (e.g. `data/cache/11/`, `data/cache/83/`), built lazily on first use, rebuilt only when source file hash or config mapping changes, with no hardcoded bounds. |

### F-4 Weather
| ID | Requirement |
|---|---|
| FR-21 | The system shall fetch hourly 10 m wind speed, direction, gusts, temperature, relative humidity and precipitation from Open-Meteo for the simulated window (t0 to t0 + duration) at the incident centroid, plus a coarse 5–10 km grid if the fire's bounding box exceeds config size (default 10 km). |
| FR-22 | The system shall fetch the last 15 days of precipitation and recent conditions via the historical/archive endpoint. |
| FR-23 | Every weather fact shall carry `source` and `fetched_at`; responses are cached on disk keyed by request. A failed fetch shall fall back to cache with a staleness entry in `data_gaps`. |
| FR-24 | The system shall compute the dryness proxy (A-13). |
| FR-25 | The system shall detect wind shifts (A-8), gust peaks and humidity minima over the window. |
| FR-26 | The system shall compute sunrise and sunset in local time at the incident location. |

### F-5 Situation Object and analyses
| ID | Requirement |
|---|---|
| FR-27 | The system shall define the Situation Object with Pydantic (`schema_version` "1.0"), export JSON Schema, and include `scenario_id` (default `"default"`). |
| FR-28 | **Exposure:** buildings, WUI and sensitive sites reached, each with `eta_min`; sensitive sites also `evac_window_min` = ETA − evacuation time by type (negative = already too late). |
| FR-29 | **Access:** roads cut with cut time; dead ends and single-access zones affected; flag zones whose only route is cut before the configured time (default 120 min). |
| FR-30 | **Terrain under the front:** slope and aspect per hourly front segment; thalweg/ridge crossings with ETA; chimney-effect flag when aligned with wind. |
| FR-31 | **Fuel under the front:** fuel classes along the head path and where continuity breaks (natural barriers). |
| FR-32 | **Weather impact timeline:** wind shifts, gust peaks, humidity minima and sunset overlaid on ETAs, including "sunset before ETA of key exposure" findings. |
| FR-33 | **Water:** water points within config distance (default 500 m) of active flanks and exposed zones, reachable via truck-usable edges; exposed zones with no water point within config distance (default 1000 m). |
| FR-34 | **Hazards:** power lines crossed (ETA; towers are absent from the extract), gas infrastructure and fuel stations in the path (ETA), each with `safety_note`. |
| FR-35 | Every finding shall have `id`, `kind`, `severity` (A-4), `eta_min`, `geometry_ref`, `data_quality`, and `doctrine` (list of citation ids, initially empty). |
| FR-36 | The Situation Object shall list `data_gaps` (missing/stale inputs, OSM-only water, unknown polygon uncertainty) and `provenance` per layer. |
| FR-37 | `render_for_llm(situation, focus=None)` shall return a compact French-labelled text (target 1–2k tokens), findings ranked by severity then smallest ETA / evacuation window; with `focus` (point+radius or polygon) it shall keep only findings within scope plus global weather/spread headlines and data gaps. |
| FR-38 | Each analysis shall be a pure function `(incident, layers) -> section` with no network or LLM access. |

### F-6 Doctrine and triggers
| ID | Requirement |
|---|---|
| FR-39 | A doctrine retriever `retrieve(query, k) -> list[DoctrinePassage]` shall query the `rag_cards` index (in-process or via the rag service). A `FakeRetriever` shall exist for tests only. |
| FR-40 | `DoctrinePassage` shall carry `citation_id` (stable `D<n>` per source_file + title + section within a run), `text`, `source_file`, `title`, `section`, `cosine_score`, `rerank_score`. |
| FR-41 | Trigger rules shall be declared in `rules.yaml`: `id`, `when` (selector + condition over the Situation Object), `query` (French template), `priority`, optional `topic_filter` (ignored when the RAG has no filters; currently it has none). |
| FR-42 | The engine shall evaluate all rules, deduplicate identical queries, cap at A-16, order by priority then finding severity, call the retriever, and attach citation ids to the triggering findings. |
| FR-43 | RAG calls shall be serialized (one GPU lock). The result of a build is cached in `doctrine.json`. |

### F-7 Brief
| ID | Requirement |
|---|---|
| FR-44 | The system shall generate a French brief with the seven SAOIECL sections (A-3) from the situation rendition and retrieved passages. |
| FR-45 | The system prompt shall enforce: only numbers from the rendition; doctrine claims only from passages, cited by `citation_id`, else state "non couvert par la doctrine"; state data gaps and staleness; decision-support framing; lead with the smallest ETA/evacuation window. |
| FR-46 | Generated briefs shall be stored as versions; the user can edit the text and save a new version. |
| FR-47 | The system shall export a brief to Markdown. |
| FR-48 | The system should export a brief to DOCX. |
| FR-49 | The system could provide a print stylesheet for PDF export. |

### F-8 Chat
| ID | Requirement |
|---|---|
| FR-50 | The chat prompt shall contain the focused rendition, doctrine passages retrieved for the question (plus those attached to in-scope findings), and the question; the same prompt rules as FR-45 apply. |
| FR-51 | The user shall set a focus by clicking a point (radius from config, default 1000 m) or drawing a polygon; the focus is shown on the map and in the chat header and clearable. |
| FR-52 | Chat history shall be persisted per incident. |
| FR-53 | Answers shall stream (SSE) with cited passages listed under each answer. |

### F-9 Map UI
| ID | Requirement |
|---|---|
| FR-54 | The map shall show toggleable layers: fire polygons by hour, assets coloured by ETA, roads cut, water points, hazards, WUI, terrain flags. |
| FR-55 | A time slider covering the whole simulated duration (one tick per polygon, labelled in hours, with play/pause) shall animate the fire and show which assets are reached at the selected hour. |
| FR-56 | A findings list sorted by urgency shall select/zoom to a finding on click. |
| FR-57 | Provenance badges shall show source and age ("météo : récupérée il y a 12 min"). |
| FR-58 | A dark/light theme toggle shall persist in localStorage; default dark. |

### F-10 Incident management and config
| ID | Requirement |
|---|---|
| FR-59 | The user shall create, list, open, rename and delete incidents; ids are 32-hex and validated before touching disk. |
| FR-60 | All thresholds shall live in one `config.yaml` with documented defaults (evacuation times, truck road rules, WUI buffers, wind-shift angle, severity bands, distances, grid resolution, doctrine caps). |
| FR-61 | The LLM provider (`ollama` \| `openai_compatible`) and model shall be selectable in config, with no code change. |
| FR-62 | Building a situation shall run as a background job with step-wise progress readable via the status endpoint. |
| FR-63 | Refreshing weather shall rebuild only the dependent sections and invalidate the stored brief as "outdated". (v1: the whole situation is rebuilt, see `decisions.md` 2026-12-01.) |

### F-11 Routes
| ID | Requirement |
|---|---|
| FR-64 | Given a clicked origin, the system shall compute shortest truck-usable routes to selected key areas (exposed sites, single-access zones), excluding roads cut before the estimated arrival time at that edge, with a travel-time estimate and the first cut edge when no route exists. |

## 2. Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-1 | ToA for a 20 × 20 km fire at 25 m builds in ≤ 10 s on a laptop-class CPU; the real 235-polygon file (≈ 24 × 20 km, 90 MB) loads, validates and builds its ToA in ≤ 60 s. |
| NFR-2 | Situation build with warm static caches ≤ 60 s (M-2); cold département caches are built once by a CLI command, progress logged. |
| NFR-3 | Brief ≤ 90 s end to end with the local 7B model; chat first token ≤ 10 s. |
| NFR-4 | Determinism: same inputs and cached weather give an identical Situation JSON (excluding `fetched_at`). |
| NFR-5 | Every analysis has a unit test on a hand-checkable geometry (e.g. circle growing at constant rate); the suite runs in < 2 min with no GPU, Ollama, Qdrant or network. |
| NFR-6 | Privacy: incident data leaves the machine only as (a) coordinates/time to Open-Meteo, (b) prompts to an API LLM provider if configured; the UI shows an "external LLM" badge in that case. |
| NFR-7 | Offline tolerance: cached weather/layers are used with a staleness warning when the network is down. |
| NFR-8 | Platform: Windows 11, Python ≥ 3.11, Node ≥ 20, CUDA GPU for the RAG; Chromium/Firefox current, desktop viewport ≥ 1440 × 900. |
| NFR-9 | Accessibility: text contrast ≥ 4.5:1, severity never conveyed by colour alone, visible focus, keyboard-operable slider. |
| NFR-10 | Language: UI and generated text in French; code, config keys and logs in English. |
| NFR-11 | Security: bind 127.0.0.1 only; reject path traversal; upload size cap (default 200 MB); no secrets in repo. |
| NFR-12 | Observability: structured logs per build step with durations; each Situation Object records config hash and software version. |

## 3. Acceptance criteria (Must features)
- **F-1:** Given nested polygons (12 or 235) in a shapefile with CRS 4326, when loaded, then the report says `cumulative`, CRS reprojected, 0 errors. Given non-nested polygons, then `front` and cumulative union area equals sum of hourly increments ± 1 %. Given an out-of-order or duplicate time, then a blocking error names it.
- **F-2:** Given a circle with r(t) = 100 m/min × t, when querying a point at 3 km, then ETA = 30 min ± one cell/ROS; head ROS = 100 ± 5 m/min; stall flag absent.
- **F-3:** Given Var or Aude data, when the cache is built twice, then the second run skips rebuilds; given an unmapped vegetation class, then it appears in the report.
- **F-4:** Given a cached weather response and no network, then the timeline loads and `data_gaps` mentions the cache age. Given a 60° wind rotation in 2 h, then one wind shift is reported.
- **F-5:** Given a test fire with a school reached at 40 min, then exposure contains it with `severity=critical`, correct `evac_window_min`, and the rendition lists it first. Removing weather adds a `data_gaps` entry.
- **F-6:** Given a WUI exposure with ETA < 90 min, then the matching rule fires, the retriever is called with the French query, and the finding gets ≥ 1 citation id (or an explicit no-result note).
- **F-7:** Given a built situation, then a brief with seven SAOIECL headings is produced, every `[D#]` cited exists in the retrieved set, and the first lines address the smallest ETA.
- **F-8:** Given a focus on a valley, then the prompt excludes findings outside scope and the global headlines remain.
- **F-9:** Given the slider at hour 3, then only assets with ETA ≤ 180 min are highlighted as reached and the polygon for hour 3 is shown.
- **F-10:** Given a modified threshold in `config.yaml`, when rebuilding, then severities reflect it and the config hash changes.

## 4. Tech stack and constraints
Python 3.11+, FastAPI, Uvicorn, Pydantic v2, GeoPandas, Shapely 2, rasterio, pyproj, igraph (or NetworkX), numpy, scipy, `python-docx`, PyYAML, httpx, pytest. Frontend: Vite, React, TypeScript, MapLibre GL JS. Storage: GeoPackage/Parquet/GeoTIFF/JSON files; no database (PostGIS only if L-4 demands). LLM: Ollama (default), OpenAI-compatible HTTP. RAG: `FirefighterRAGEngine` imported in-process from the path configured in `config.yaml` (`rag.repo_path`).

## 5. Data requirements
| Input | Format | Notes |
|---|---|---|
| Fire polygons | GeoJSON/GPKG/shp(zip), 12 features | A-2, FR-1…FR-7; unknown CRS/semantics |
| Ignition, t0 | form | t0 with timezone |
| DEM | raster (format detected) | resolution detected, tiled per département |
| Vegetation | raster/vector | class mapping in `config/fuel_mapping.yaml` |
| OSM | PBF or GPKG extracts | per-département GPKG built by ingestion |
| Weather | Open-Meteo JSON | cached, never committed |
| Doctrine | via RAG | read-only |
Retention: incidents are kept until deleted by the user; caches may be deleted any time. No personal data expected; team positions arrive in v2.

## 6. Integrations and environment
- Open-Meteo (no key), Ollama at `OLLAMA_HOST` (default `http://127.0.0.1:11434`), optional API LLM (`LLM_API_BASE`, `LLM_API_KEY`, `LLM_MODEL` env var names), `HF_HUB_OFFLINE=1` for the RAG models, `CELL_DATA_DIR` (default `./data`), `CELL_CONFIG` (default `./config.yaml`).

## 7. Glossary
| Term | Meaning |
|---|---|
| SAOIECL | French orders format: Situation, Anticipation, Objectifs, Idée de manœuvre, Exécution, Commandement, Logistique |
| ToA | Time of arrival of the fire front at a location, minutes since t0 |
| ROS | Rate of spread, m/min |
| WUI (ZAI) | Wildland–urban interface |
| PEI / DFCI | Points d'eau incendie / Défense des forêts contre l'incendie |
| ERP | Établissement recevant du public |
| IFM | Indice forêt météo |
| LCES | Lookouts, Communications, Escape routes, Safety zones |
| Thalweg | Valley floor line; fire accelerates up narrow thalwegs (chimney effect) |
| Main courante | Operations log |
| GDO/GTO | Guide de doctrine / technique opérationnelle (RAG corpus) |
