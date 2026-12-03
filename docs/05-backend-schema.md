# 05 — Backend schema (files, models, API)

## 1. Architecture summary
- One FastAPI process (127.0.0.1:8001), Python package `cell`. No database, no auth (A-12).
- Doctrine comes from the in-repo `rag_cards` index: in-process `RagCardsRetriever`, or `RagHttpRetriever` to the `rag_service` container when `rag.url` is set. `rag.enabled: false` gives `DisabledRetriever` (doctrine reported unavailable). All RAG and LLM GPU calls pass through one `asyncio.Lock`.
- State is files under `CELL_DATA_DIR` (default `./data`). Writes are atomic (temp file + rename) and serialized per incident.
- Analyses are pure functions; only `layers/weather.py`, `doctrine/`, and `llm/` do I/O at build/answer time.

## 2. Storage layout
```
data/
  cache/
    <dept_code>/              # per département (11, 83, …), built lazily (FR-20)
      manifest.json           # source hashes, config hash, built_at
      dem/slope.tif aspect.tif ridges.gpkg thalwegs.gpkg
      fuel/fuel.tif continuity.gpkg
      osm/roads.gpkg buildings.gpkg sites.gpkg power.gpkg gas.gpkg water.gpkg
      graph/roads.pkl         # igraph + edge table
      wui/wui.gpkg
    weather/<sha1>.json       # raw Open-Meteo responses keyed by request
  incidents/<id32hex>/
    incident.json             # Incident model
    validation.json           # ValidationReport
    polygons.gpkg             # layers: steps, cumulative (EPSG:2154)
    source/                   # uploaded originals
    toa.tif                   # minutes since t0, nodata = unreached
    spread.json
    weather.json              # normalized weather + provenance
    situation.json            # Situation Object
    doctrine.json             # triggered queries + passages
    briefs/<n>.json          # versions
    chat.json
    status.json               # build job steps
```

## 3. Entities
### Incident (`incident.json`)
| Field | Type | Constraints / description |
|---|---|---|
| id | str | 32-hex, directory name |
| scenario_id | str | default `"default"` (reserved, L-6) |
| name | str | 1–120 chars |
| departement | str | e.g. `"83"`; detected from the polygons (`paths.departements`, GADM level 2); never taken from the client (it becomes a cache path) |
| t0 | datetime | timezone-aware |
| ignition | {lon, lat} | WGS84; `ignition_defaulted: bool` |
| polygons_semantics | `cumulative`\|`front` | detected (FR-5) |
| n_steps | int | number of polygons (1–1000) |
| step_minutes | float | minutes between polygons; derived as `duration_min` / (n_steps − 1) when not given |
| first_polygon_min | float | time of the first polygon after t0 (default 0 = initial burned area at t0) |
| duration_min | float | derived from the last polygon time |
| created_at / updated_at | datetime | |
| config_hash | str | hash of effective config at last build |
| created_by | str | username of the creator, set by `POST /incidents`; `""` for incidents created before it was recorded |

### ValidationReport
`errors[]`, `warnings[]` (each: `code`, `message`, `step?`), `crs_in`, `crs_inferred: bool`, `times_min[]`, `repairs[]`, `semantics`.

### SpreadMetrics (`spread.json`)
`step[]`, `time_min[]`, `area_ha[]`, `perimeter_m[]`, `growth_ha_per_h[]`, `head_ros_m_min[]`, `head_dir_deg[]`, `sectors[hour] -> [{start_deg,end_deg,kind,ros}]`, `active_perimeter_wkt[hour]`, `events[] -> {hour, kind: stall|acceleration, value}`, `consistency_notes[]`.

### Weather (`weather.json`)
`point`, `grid[]?`, `hourly[] -> {t, wind_kmh, wind_dir_deg, gust_kmh, temp_c, rh_pct, precip_mm}`, `history_15d`, `provenance {source, model, fetched_at}`, `dryness {class, days_since_rain, tmax_7d_mean, rh_min}`, `wind_shifts[]`, `gust_peaks[]`, `rh_minima[]`, `sunrise_local`, `sunset_local`.

### Finding (common base for all analyses; FR-35)
| Field | Type | Description |
|---|---|---|
| id | str | stable within a build, e.g. `exp:school:W123` |
| kind | str | `exposure`, `road_cut`, `dead_end`, `single_access`, `thalweg`, `ridge`, `fuel_break`, `weather_event`, `water_gap`, `hazard`, … |
| severity | `critical`\|`high`\|`medium`\|`low` | by A-4 |
| eta_min | float \| null | minutes since t0 |
| evac_window_min | float \| null | sensitive sites only |
| title | str | short French label for UI |
| geometry_ref | {type, wkt_4326 or osm_id} | for map link |
| data_quality | str | e.g. "OSM uniquement" |
| doctrine | str[] | citation ids attached by the trigger engine |

### Situation Object (`situation.json`, schema_version "1.0")
Exactly the skeleton of the spec, extended with the Finding base:
`incident`, `provenance[]`, `spread`, `weather`, `exposure[Finding]`, `access {roads_cut[], dead_ends_affected[], single_access_zones[], routes[]}`, `terrain {front_slope_by_hour[], thalweg_crossings[], ridge_crossings[]}`, `fuel {head_path_classes[], continuity_breaks[]}`, `water {near_flanks[], uncovered_exposed_zones[]}`, `hazards[]`, `safety[]` (always empty in v1), `data_gaps[]`, `config_hash`, `software_version`.
JSON Schema exported to `docs/situation.schema.json` by `python -m cell.cli export-schema`.

### DoctrinePassage / doctrine.json
`citation_id` (`D<n>`), `text`, `source_file`, `title`, `section`, `cosine_score`, `rerank_score`, `query`, `rule_id`, `finding_ids[]`. File also stores `queries[] -> {rule_id, query, priority, passage_ids[]}` and `retrieved_at`.

### Brief (`briefs/<n>.json`)
`version` (int), `created_at`, `source` (`generated`\|`edited`), `markdown`, `model`, `provider`, `situation_hash`, `doctrine_hash`, `outdated: bool`, `rendition_tokens`, `horizon_min: float | null` (analysis window the note was written for, minutes since t0; null = whole simulation; an edit keeps it).

### Accounts (profile)
`POST /auth/password {current, new}` changes the signed-in user's password (403 when `current` is wrong, 422 when `new` < 8 characters; failures count toward the login lockout). `POST /auth/photo` (multipart `file`, ≤ 2 MB, PNG/JPEG/WebP recognised from the bytes) stores one photo per user under `data/avatars/`; `GET /auth/photo` returns it (404 if none). `GET /auth/me` → `{username, has_photo}`.

### ChatMessage (`chat.json`)
`id`, `role` (`user`\|`assistant`), `text`, `created_at`, `focus?` ({type: point\|polygon, geojson, radius_m}), `citations[]`, `finding_ids[]`.

### BuildStatus (`status.json`)
`state` (`idle\|running\|done\|failed`), `steps[] -> {name, state, started_at, duration_s, message}`; step names: `validate, toa, spread, static_layers, weather, analyses, doctrine`.

## 4. Relationships
```mermaid
erDiagram
  INCIDENT ||--|| VALIDATION_REPORT : has
  INCIDENT ||--|| SPREAD_METRICS : has
  INCIDENT ||--|| WEATHER : has
  INCIDENT ||--|| SITUATION : has
  SITUATION ||--o{ FINDING : contains
  FINDING }o--o{ DOCTRINE_PASSAGE : cites
  INCIDENT ||--o{ BRIEF : versions
  INCIDENT ||--o{ CHAT_MESSAGE : has
  DEPARTEMENT_CACHE ||--o{ INCIDENT : serves
```

## 5. Integrity rules
- Incident ids validated `^[0-9a-f]{32}$` before any path use; uploads extracted into `source/` with zip-slip protection.
- `situation.json` is rewritten wholesale on build; `briefs/` is append-only (edits create a new version).
- `outdated` is set on all briefs whose `situation_hash` ≠ current.
- Deleting an incident removes its directory only; caches are untouched.

## 6. API (all JSON unless noted; errors `{error:{code,message}}`)
| Method | Route | Description | Errors |
|---|---|---|---|
| GET | `/health` | RAG loaded, Qdrant lock, Ollama reachable, caches per département | — |
| GET | `/config` | Effective config + hash | — |
| GET | `/incidents` | List | — |
| POST | `/incidents/validate` | multipart polygons + t0 + ignition → ValidationReport (no save), with `departement` detected from the polygons (error `departement_unknown` outside France) | 400 |
| POST | `/incidents` | multipart create (`departement` always detected server-side, not accepted from the form); saves, starts build job, which first builds any missing département cache step (status step `dept_cache`) | 400 validation, 413 size |
| GET | `/incidents/{id}` | Incident + status | 404 |
| PATCH | `/incidents/{id}` | rename | 404, 422 |
| DELETE | `/incidents/{id}` | delete | 404 |
| POST | `/incidents/{id}/build` | (re)start build; body `{from_step?}` | 404, 409 running |
| GET | `/incidents/{id}/status` | BuildStatus | 404 |
| GET | `/incidents/{id}/situation` | Situation Object | 404, 409 not built |
| GET | `/incidents/{id}/situation/render?focus=` | LLM rendition text + token estimate | 404, 409 |
| GET | `/incidents/{id}/findings` | Findings sorted by urgency | 404 |
| GET | `/incidents/{id}/eta?lon=&lat=` | `{eta_min \| null}` | 404 |
| POST | `/incidents/{id}/eta` | body GeoJSON geometry → first/last contact, fraction | 404, 422 |
| GET | `/incidents/{id}/layers/{name}` | GeoJSON (4326): `polygons`, `exposure`, `roads_cut`, `water`, `hazards`, `wui`, `terrain_flags`, `context_roads` | 404 |
| POST | `/incidents/{id}/weather/refresh` | refetch weather, rebuild dependent steps | 404, 502 |
| POST | `/incidents/{id}/routes` | `{origin, targets[]}` → routes (F-11) | 404, 422 |
| POST | `/incidents/{id}/brief/generate?horizon_min=` | SSE: `progress`, `token`, `done {version}`; optional `horizon_min` = analysis window (only what happens up to then is given to the model) | 404, 409, 503 LLM |
| GET | `/incidents/{id}/briefs` | version list | 404 |
| GET | `/incidents/{id}/briefs/{n}` | one version | 404 |
| PUT | `/incidents/{id}/briefs` | `{markdown}` → new `edited` version | 404, 422 |
| GET | `/incidents/{id}/briefs/{n}/export?format=md\|docx` | file download | 404, 422 |
| GET | `/incidents/{id}/doctrine` | queries and passages | 404 |
| POST | `/incidents/{id}/chat` | SSE answer; body `{question, focus?, horizon_min?}` | 404, 409, 503 |
| GET | `/incidents/{id}/chat` | history | 404 |
| DELETE | `/incidents/{id}/chat` | clear | 404 |

## 7. External services
| Service | Use | Notes |
|---|---|---|
| Open-Meteo forecast / historical / archive | weather (FR-21, FR-22) | no key, rate-limit aware, on-disk cache, timeouts 10 s |
| Ollama `/api/chat` | default LLM | `OLLAMA_HOST`, streaming |
| OpenAI-compatible API | optional LLM | `LLM_API_BASE`, `LLM_API_KEY` |
| RAG engine | doctrine passages | in-process, GPU lock |

## 8. Data lifecycle
- Cache build: `python -m cell.cli build-cache --dept 11` (idempotent via `manifest.json`).
- No migrations: files carry `schema_version`; loaders refuse unknown major versions with a clear error.
- Backups: none automatic; incidents are plain folders, copy to back up. Retention: user-controlled.
- Seed data: `fixtures/` synthetic circle fire and tiny OSM/DEM fixtures for tests (no network).

## 9. Example payloads
**`POST /incidents` response**
```json
{"id":"9f1c7dc792e64b69a64ef61d9db87faf","name":"Rebaute","departement":"11","n_steps":235,"step_minutes":3.08,
 "polygons_semantics":"cumulative","status":{"state":"running","steps":[{"name":"validate","state":"done"}]},
 "validation":{"errors":[],"warnings":[{"code":"ignition_defaulted","message":"Ignition = centroïde de l'heure 1"}]}}
```
**Finding in `exposure`**
```json
{"id":"exp:school:w1234","kind":"exposure","severity":"critical","eta_min":40.0,"evac_window_min":-5.0,
 "title":"École Les Pins atteinte à 40 min","geometry_ref":{"type":"osm","osm_id":"way/1234"},
 "data_quality":"OSM uniquement","doctrine":["D2","D5"]}
```
**LLM rendition excerpt (`render_for_llm`)**
```
[CRITIQUE] École Les Pins (école) — atteinte à 40 min — fenêtre d'évacuation : −5 min (dépassée) — OSM [D2 D5]
[ÉLEVÉ] Vent : rotation de 70° à 180 min (de 270° à 340°) — source Open-Meteo, récupérée il y a 12 min [D4]
LACUNES : points d'eau issus d'OSM uniquement ; incertitude des polygones inconnue.
```
**SSE brief stream**
```
event: progress
data: {"step":"retrieval","done":3,"total":6}

event: token
data: {"text":"SITUATION\n"}

event: done
data: {"version":1}
```
