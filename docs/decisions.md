# Decisions Log

Every decision not explicitly covered by the docs is logged here with date, task, decision, and rationale.

| Date | Task | Decision | Reason |
|---|---|---|---|
| 2026-10-08 | T-1 | Use Python 3.11 `.venv` created with `--system-site-packages` and install `igraph` | Leverages pre-existing Windows binary builds of GDAL, rasterio, geopandas, and shapely in Python 3.11 environment while isolating project dependencies and editable install. |
| 2026-10-08 | T-1 | Rename initial `fixutures` folder to `fixtures` and ensure `.gitignore` excludes `fixtures/real/` and `data/` | Enforces Rule 7 preventing commit of large simulation files while maintaining standard project layout. |
| 2026-10-08 | T-3 | Store synthetic test fixtures in `fixtures/synthetic/` generated via `tests/fixtures_gen.py` | Allows unit and geometry tests to run deterministically and fast (< 2 s) in CI/local runs without network, GPU, or NAS access (NFR-5, A-19). |
| 2026-10-08 | T-4 | Auto-infer EPSG:4326 from coordinate bounding box if CRS is omitted, and enforce zip-slip protection on shapefile archives | Gracefully handles unprojected WGS84 GeoJSON/Shapefiles with warning (FR-3) and prevents directory traversal vulnerabilities during archive unpacking (NFR-11). |
| 2026-10-08 | T-5 | Default naive `t0` to Europe/Paris and compute centroid of polygon 1 in EPSG:2154 reprojected to WGS84 for ignition fallback | Guarantees timezone-aware datetime required for weather joins (FR-6) and deterministic WGS84 coordinates for ignition fallback (FR-6, A-2). |
| 2026-10-08 | T-6 | Distance-to-perimeter linear interpolation on ToA surface with local boundary bounding boxes | Meets strict performance budgets (NFR-1: < 0.4s on 20x20 km synthetic, ~40s on 235-step Rebaute) and analytical ETA accuracy (< 0.25 min at 3 km, AC F-2). |
| 2026-10-08 | T-7 | Compute outward normal ROS on resampled current perimeter using distance to previous perimeter | Accurately assigns spread rate and outward vector to the active advancing front across all 8 sectors, handling initial point ignition and expansion dynamics (FR-11, FR-13, A-15). |
| 2026-10-08 | T-8 | Strict 32-hex ID validation regex `^[0-9a-f]{32}$` with path containment check and atomic temporary file writes | Guarantees prevention of directory traversal attacks on filesystem operations (FR-59, NFR-11) and ensures write atomicity. |

