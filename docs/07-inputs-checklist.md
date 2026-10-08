# 07 — Inputs checklist (what you must provide)

Fill in the **Your value** column, set Status to `ready`, then copy the paths into `config.yaml` (key names given). Never write passwords or API keys in this file: use environment variables (names only).
Status: `todo` / `ready` / `n/a` / `partial`. Priority: **M** = needed before the task shown, **S** = should have, **C** = could.
Items marked ✔ were **inspected on 2026-10-08** (see §A for findings).

## 1. Existing code and services
| # | Item | Config key | Needed by | Pri | Your value | Status |
|---|---|---|---|---|---|---|
| 1 | Path to the RAG repo (read-only) | `rag.repo_path` | T-2 | M | `D:\DATA\firefighter-rag` | ready |
| 2 | Python env able to import the RAG (torch + CUDA, sentence-transformers, qdrant-client). Its `.venv` has **no rasterio/geopandas**; system Python 3.11 has them but not necessarily torch. Decide: one venv with everything (recommended) or install geo libs into the RAG venv | `rag.python` | T-2 | M | | todo |
| 3 | Qdrant dir and collection (read from RAG `config.py`; confirm if `QDRANT_DIR` is relative) | `rag.qdrant_dir` | T-2 | M | | todo |
| 4 | GPU model and VRAM | — | T-2 | S | | todo |
| 5 | Ollama host and model | `llm.ollama_host`, `llm.model` | T-27 | M | `http://127.0.0.1:11434`, `qwen2.5:7b-instruct` | todo |
| 6 | Optional API LLM: base URL, model (key in env `LLM_API_KEY`) | `llm.api_base`, `llm.api_model` | T-27 | C | | n/a |

## 2. Geospatial data (Var first)
| # | Item | Config key | Needed by | Pri | Your value | Status |
|---|---|---|---|---|---|---|
| 7 ✔ | **Fire polygons**: `C:/Users/lenovo/Downloads/rebaute_real_inHeight_MNH_mean.geojson` (see §A.7). Loader must accept GeoJSON, shapefile or GPKG | `paths.test_incidents` | T-4, T-39 | M | copy to `fixtures/real/rebaute_real_inHeight_MNH_mean.geojson` (gitignored, 90 MB) | ready (timing assumed: 12 h evenly spaced, A-2) |
| 8 | **t0 (date, time, timezone) of the Rebaute run**, needed for weather (unknown; enter in the incident form). Ignition point unknown: defaults to centroid of polygon 1. Polygon timing: 12 h evenly spaced (A-2, Q-5 open) | incident form | T-5, T-14 | M | | todo |
| 9 ✔ | **DEM** France, 30 m, EPSG:2154 COG (not opened, from filename) | `paths.dem` | T-9 | M | `//nas70b642/data/terrain/dem/france/2015/terrain_dem_france_20260417_30m_epsg2154_cog.tif` | ready |
| 10 ✔ | **Vegetation** 7 binary rasters (§A.1) | `paths.vegetation` (map below) | T-10 | M | see §6 | ready |
| 11 ✔ | **Vegetation legend**: not needed, the raster *is* the class (0/1 per type). Mapping to fuel classes in §A.1 | `config/fuel_mapping.yaml` | T-10 | M | n/a | ready |
| 12 ✔ | **Canopy height** France 10 m EPSG:2154: `height` (2025-12-03), `heightmean`, `heightp95` (2026-04-27) | `paths.canopy_height` | T-10 | S | `//nas70b642/data/vegetation/height/france/2026/vegetation_heightp95_france_20260427_10m_epsg2154_cog.tif` (+ `heightmean`, `height` in `…/height/france/2026/`) | ready (values/units to verify in T-10) |
| 13 ✔ | **OSM extracts** Var: 15 `display_*` GeoJSON layers, WGS84, dated 2026-10-06 (§A.2) | `paths.osm_dir` | T-11 | M | `D:/osm/sf-osm-data-engine/output_data/geojson/by_department/var` | partial (gaps in §A.2) |
| 14 | Département boundaries to auto-detect département | `paths.departements` | T-8 | S | not found; the OSM export is already split `by_department/<name>` (96 folders) | todo |
| 15 | Bounding box check: DEM/vegetation cover Var (veg raster verified near Draguignan) | — | T-9 | S | | partial |
| 16 ✔ | Past fires for evaluation (v2): BDIFF 2017–2023 | `paths.eval_incidents` | L-3 | C | `//nas70b642/data/other/historic_fire/origin/bdiff2017…2023.geojson` and `…/projected/` (contents not inspected) | ready |
| 17 ✔ | PEI/DFCI water points: **not available**. NAS `DFCI/` holds only DFCI grid squares (`CARRO_DFCI_1X1/2X2/20X20/100X100.geojson`), not water points | `paths.pei` | L-5 | C | `//nas70b642/data/other/DFCI/` (grid only) | n/a |
| 17b ✔ | **Sensitive sites** are derived from the buildings layer (`type` + name matching, §A.2): schools, hospitals, care homes, hotels, other ERP. Campsites are **dropped** (decision 2026-10-08) | `paths.sensitive_sites` | T-11, T-18 | S | buildings layer (see rules in §A.2) | ready |
| 17c ✔ | Hazard infrastructure (RTE lines/stations, GRT gas network, GNV stations) on NAS `pointSensible/` (optional higher-quality alternative to OSM power/gas) | `paths.hazards_extra` | T-23 | C | `//nas70b642/data/other/pointSensible/{electric,gazLine,gazStation}/` | ready |
| 17d ✔ | Fire stations (110 in Var OSM; NAS `fireStation/Fire_Station_point.geojson`): default base points for routes (F-11) | `paths.fire_stations` | T-38 | S | `//nas70b642/data/other/fireStation/Fire_Station_point.geojson` | ready |

## 3. Operational content and validation
| # | Item | Needed by | Pri | Your value | Status |
|---|---|---|---|---|---|
| 18 | **Brief template or a past real brief** (SAOIECL or the cell's own), to replace A-3 | T-28 | M | | todo |
| 19 | Header/footer wording for the brief (unit name, "document d'aide à la décision", classification) | T-28, T-30 | S | | todo |
| 20 | Practitioner reviewer (role only) to validate thresholds A-4…A-8 | T-39 | S | | todo |
| 21 | Fire truck specs: minimum width, max slope, speed by road class (CCF/CCFM). Road **width is not in the OSM extract**, so the width rule cannot be applied unless you provide it | T-12 | S | | todo |
| 22 | Time zone and locale (default `Europe/Paris`, `fr-FR`) | T-14 | S | `Europe/Paris`, `fr-FR` | ready |
| 23 | 3–5 example questions the cell really asks, to tune trigger queries | T-26 | S | | todo |

## 4. Branding and UI assets
Put files in `frontend/public/brand/` and list them below. Keep originals; copies are resized.
| # | Asset | Spec | Used in | Pri | File name | Status |
|---|---|---|---|---|---|---|
| 24 | Organisation logo, **light-background** version | SVG preferred; else PNG ≥ 512 px wide, transparent | Top bar (light), S-1, DOCX header | M | `logo-light.svg` | todo |
| 25 | Organisation logo, **dark-background** version | same | Top bar (dark, default) | M | `logo-dark.svg` | todo |
| 26 | Square icon / favicon | SVG or PNG ≥ 256 px | Browser tab | S | `icon.svg` | todo |
| 27 | Product name to display and tagline (default "Assistant cellule de planification") | text | Top bar, S-1, exports | S | | todo |
| 28 | Brand colours (hex) if they must replace doc 04 palette | hex | Theme tokens | C | | n/a |
| 29 | Corporate font files (licence allows bundling) | TTF/WOFF2 | Typography | C | | n/a |
| 30 | Partner/ministry logos for the footer | SVG/PNG | Footer, DOCX | C | | n/a |
| 31 | Logo usage constraints (clear space, recolouring, permission) | text | Design | S | | todo |

Config keys for branding: `branding.name`, `branding.logo_light`, `branding.logo_dark`, `branding.icon`, `branding.footer_text`.

## 5. Environment
| # | Item | Needed by | Pri | Your value | Status |
|---|---|---|---|---|---|
| 32 | Python ≥ 3.11 and Node ≥ 20: Python 3.11.9 present (system), 3.14 also present (avoid, wheels for geo libs); Node not checked | T-1, T-33 | M | Python 3.11.9 | partial |
| 33 | Disk space for caches (Var rasters and OSM graph; ≥ 20 GB free) | T-9–T-12 | S | | todo |
| 34 | Network access to Open-Meteo (proxy? give `HTTPS_PROXY` name only) | T-14 | M | | todo |
| 35 | Does the deployment machine differ from this PC (GPU, offline)? **The NAS (`//nas70b642`) must be reachable; if not, copy the Var windows locally** (cache build reads from it) | T-39 | S | | todo |

## 6. Config block (T-1 creates it in `config.yaml`)
```yaml
rag:      {repo_path: "D:/DATA/firefighter-rag", python: null, qdrant_dir: null}
llm:      {provider: ollama, ollama_host: "http://127.0.0.1:11434", model: "qwen2.5:7b-instruct", api_base: null, api_model: null}
paths:
  dem: "//nas70b642/data/terrain/dem/france/2015/terrain_dem_france_20260417_30m_epsg2154_cog.tif"
  canopy_height: "//nas70b642/data/vegetation/height/france/2026/vegetation_heightp95_france_20260427_10m_epsg2154_cog.tif"
  osm_dir: "D:/osm/sf-osm-data-engine/output_data/geojson/by_department"   # + /<departement_name>: var, aude (checked)
  vegetation:
    pin:       {raster: "//nas70b642/data/vegetation/pin/france/2022/vegetation_pin_france_20260417_10m_epsg2154_cog.tif", kind: forest}
    chene:     {raster: "//nas70b642/data/vegetation/chene/france/2022/vegetation_chene_france_20260417_10m_epsg2154_cog.tif", kind: forest}
    conifere:  {raster: "//nas70b642/data/vegetation/conifers/france/2022/vegetation_conifers_france_20260417_10m_epsg2154_cog.tif", kind: forest}
    feuillus:  {raster: "//nas70b642/data/vegetation/feuillus/france/2022/vegetation_feuillus_france_20260417_10m_epsg2154_cog.tif", kind: forest}
    mixte:     {raster: "//nas70b642/data/vegetation/mixed/france/2022/vegetation_mixed_france_20260417_10m_epsg2154_cog.tif", kind: forest}
    shrubland: {raster: "//nas70b642/data/vegetation/shrubland/france/2022/vegetation_shrubland_france_20260417_10m_epsg2154_cog.tif", kind: shrub}
    grassland: {raster: "//nas70b642/data/vegetation/grassland/france/2022/vegetation_grassland_france_20260417_10m_epsg2154_cog.tif", kind: grass}
  fire_stations: "//nas70b642/data/other/fireStation/Fire_Station_point.geojson"
  hazards_extra: "//nas70b642/data/other/pointSensible"
  sensitive_sites: null
  test_incidents: "fixtures/real/rebaute_real_inHeight_MNH_mean.geojson"
  eval_incidents: "//nas70b642/data/other/historic_fire"
branding: {name: "Assistant cellule de planification", logo_light: "brand/logo-light.svg", logo_dark: "brand/logo-dark.svg", icon: "brand/icon.svg", footer_text: ""}
```
Use forward slashes in YAML. Missing optional paths degrade gracefully and add a `data_gaps` entry, never crash (FR-36).

## 7. Minimum to start
Phases 0–1: items 1, 5, 32 (+ synthetic fixtures). Phase 2: 9, 10, 13, and an answer to 17b. First real demo: 7 and 8. Item 18 can wait until Phase 5.

---

## A. Inspection findings (2026-10-08)

### A.1 Vegetation (✔ 7 rasters)
- All: EPSG:2154, **10 m**, 106 391 × 114 325 px (France), `uint8`, nodata 0, COG with overviews 2/4/8. Values are **binary 0/1 presence masks**, one raster per type.
- In a 10 × 10 km window near Draguignan the classes are **mutually exclusive** (0 % of cells with 2+ classes) and cover **67 %** of cells; the other 33 % belong to no layer (urban, cropland, bare soil, water).
- Mapping to the internal taxonomy (stored in `config/fuel_mapping.yaml`):
  | Raster | Fuel class |
  |---|---|
  | pin, conifers | `forest_conifer` (pine kept as a sub-flag `pine`) |
  | chene, feuillus | `forest_broadleaf` |
  | mixed | `forest_mixed` **(added to the taxonomy)** |
  | shrubland | `shrub_garrigue` |
  | grassland | `grass` |
  | none of the 7 | `other_unclassified` (treated as non-fuel unless refined) |
- Optional refinement rasters exist on the NAS but only in EPSG:4326 (10 m): `cropland`, `baresoil`, `terrain/urban`, `terrain/water`; also `lai`, `biomass`, `beta`. Not used in v1.
- The 7-layer stack is 7 reads per window; T-10 must merge them into one categorical `fuel.tif` per département cache (do not read the NAS at runtime).

### A.2 OSM extract (✔ 15 `display_*` layers, Var, 2026-10-06)
All GeoJSON, EPSG:4326, `department_code`/`department_name` columns. Counts: buildings **927 336** (555 MB), roads **187 437** (146 MB), swimming pools 42 392 pts + 42 321 polys, water polygons 1 643, waterways 7 969, electric lines 1 304, substations 2 451 pts + 2 189 polys, transformers 124, gas lines 99, fuel stations 207, fire stations 110, railways 1 056, train stations 33.
- **Do not read the GeoJSON at runtime.** T-11 converts once to per-département GPKG/Parquet (projected to 2154, spatially indexed).
- **Roads** have only `fclass`, `maxspeed` (≈ 8 % non-zero), `oneway`, `ref`, `name`, `bridge`, `tunnel`, `layer`. **No `surface`, `width`, `access`.** `tracktype` is encoded in `fclass` (`track_grade1`…`track_grade5`, plain `track`). Impact: A-5 becomes "fclass in motorway…residential/unclassified/service, track_grade1–2; width rule not applicable → `data_gaps`".
- **Buildings** (927 336): `fclass` = `building` for all, 117 distinct `type` values, but only ~3 % have a `type`; `code` is constant. There is **no separate sensitive-sites layer**, but sensitive sites are derivable from `type` and `name`:
  | Site kind | Rule | Count (Var) | Evacuation time (A-6) |
  |---|---|---|---|
  | school | `type` in school, kindergarten, college, university | 543 + 68 + 1 + 40 | 45 min |
  | hospital | `type` = hospital, or name matches hôpital/clinique | 69 (+ ~14 by name) | 240 min |
  | care_home | name matches `ehpad`, `maison de retraite`, `résidence sénior` (type never says nursing home) | ~18 by name only | 180 min |
  | lodging | `type` in hotel, dormitory | 291 + 11 | 90 min (new, Assumption) |
  | other_erp | `type` in church, chapel, cathedral, civic, public, government, sports_centre, sports_hall, stadium, museum, mall, supermarket | ~800 | 60 min |
  Care-home coverage depends on naming and is reported in `data_gaps`. Campsites are not handled. Name matching must be accent-insensitive.
- **Water**: polygons (`water`, `reservoir`, `riverbank`, `wetland*`) and waterways (`stream`, `river`, `canal`, `drain`; `width` is mostly 0). **No hydrants, tanks or `fire_hydrant` tags.** Swimming pools are ~85k features, ~90 % `access=private`: treated as low-confidence water points, flagged as such, not as PEI.
- **Hazards**: lines have `power` (line/minor_line/cable) and `voltage`; **no towers**; gas network = `gaz_lines` (pipelines); `gaz_stations` are in fact **fuel stations** (`amenity=fuel`). Higher-quality alternatives exist on the NAS (§2, 17c).
- **Fire stations** (110) are usable as default origins for candidate routes.

### A.3 DEM and canopy
- DEM is 30 m (coarser than the 25 m ToA grid; narrow thalwegs may be missed: add as a known limitation in `data_gaps`).
- Canopy height rasters (10 m) exist; value ranges not yet verified (the check failed on file naming). T-10 verifies units and nodata before using them for crown-fire potential.

### A.4 Not reachable / not found
No fire polygons, no sensitive-site layer, no PEI points, no département boundary file, no logos.

### A.5 NAS dependency
All raster inputs are on `//nas70b642/data/...`. The cache build reads them once; the running app reads only local caches.

### A.6 Historic fires
`historic_fire/origin/` and `/projected/` hold BDIFF 2017–2023 GeoJSON (7 files each). Contents (attributes, geometry type) not inspected: first candidates for evaluation scenarios (L-3); may help with test polygons if they are fire perimeters.

### A.7 Simulation file `rebaute_real_inHeight_MNH_mean.geojson` (✔ inspected)
- GeoJSON, EPSG:4326, 89.9 MB, one layer, **235 Polygon features**, single field `id` (text-sorted; numbers 5…239). **No time attribute.**
- **Not 12 hourly polygons.** The step interval is unknown (Q-5); the user only knows the full simulation is 12 h, so polygons are spaced evenly from t0 (first polygon) to t0 + 12 h (last), ≈ 3.08 min per step. A-2, FR-2, FR-8, the slider and the docs were generalised to N polygons with a time per polygon.
- **Cumulative/nested:** each polygon is ≥ 99.77 % contained in the next; area increases monotonically from **2 056 ha** (first polygon) to **19 960 ha** (last), growth 10–250 ha per step (median 69). The first polygon is a fire already burning, not an ignition point: cells inside it are `pre_burned`.
- 234/235 geometries valid (1 needs repair); single-part; up to 1 hole; vertices grow from 227 to 16 767, so perimeters must be resampled before ROS (FR-11).
- **Location: Aude (11)**, Corbières: bbox lon 2.588–2.879, lat 42.942–43.121 (≈ 24 × 20 km). It is **not in the Var**. The first real test needs the Aude caches (OSM folder `by_department/aude` exists; vegetation and DEM are France-wide). The Var remains available for other checks.
- Département folder names (`var`, `aude`) differ from codes (83, 11): the cache keys on `department_code` found in the OSM columns.
