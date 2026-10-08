# Handoff Status: Wildfire Planning Cell Assistant

## Phase Status Summary

### 1. Tasks Completed
- **Phase 0 (Setup)**:
  - **T-1**: Scaffold repo: pyproject.toml, `cell` package, `config.yaml` with checklist block & documented defaults (A-4..A-8, A-14..A-16), pytest, ruff, CLI skeleton (commit `fe4416e`).
  - **T-3**: Synthetic fixtures: 12-step cumulative circle fire, 235-step cumulative fire (matching Rebaute format), 12-step front fire, tiny OSM layers, tiny DEM (30m EPSG:2154), and tiny fuel raster (10m EPSG:2154) (commit `54207b0`).
- **Phase 1 (Foundations — demo: load polygons, query ETA for any point)**:
  - **T-4**: Polygon loader: formats (GeoJSON, GeoPackage, zipped shapefile with zip-slip safety), time assignment (attribute, step_minutes, duration_min), reprojection to EPSG:2154, and geometry repair via `make_valid` (commit `1b6ba82`).
  - **T-5**: Semantics detection (containment ratio within 1% area tolerance: `cumulative` vs `front`), cumulative union computation, `ValidationReport`, and ignition / `t0` handling (commit `3500478`).
  - **T-6**: ToA raster surface with distance-to-perimeter interpolation, atomic GeoTIFF export, and `arrival_time` for Point/Line/Polygon (commit `7407804`).
  - **T-7**: Spread metrics: area, perimeter, growth, sector ROS (8 sectors), head ROS (95th percentile) and direction, active perimeter WKT, stalls (>= 50% drop) and accelerations (>= 100% rise) (commit `8eb8380`).
  - **T-8**: Incident store (create/list/get/rename/delete under `data/incidents/<id32hex>/`, atomic writes, 32-hex id validation & path traversal protection) and CLI `demo-eta` (commit `1630a1b`).

**Phase 1 is 100% COMPLETE.**

### 2. Phase 1 Demo Verification
`python -m cell.cli demo-eta <file> --lon <lon> --lat <lat>`:
```
Validating fire simulation: fixtures/synthetic/fires/circle_12_cumulative.geojson
Incident validated: 12 steps, semantics: cumulative, duration: 710.0 min
Computing ToA raster surface (50.0 m resolution)...
--- Result ---
Point: lon=2.843689, lat=43.148818
ETA (Arrival Time): 434.2 min after t0 (07h14)
```

### 3. Test Suite Summary
- **Test files**:
  - `tests/test_config.py` (4 tests)
  - `tests/test_fixtures.py` (6 tests)
  - `tests/test_loader.py` (9 unit tests + 1 real file test)
  - `tests/test_validate.py` (6 unit tests + 1 real file test)
  - `tests/test_toa.py` (6 unit tests + 1 real file test)
  - `tests/test_spread.py` (4 unit tests + 1 real file test)
  - `tests/test_store.py` (5 unit tests)
- **Unit test suite (non-real, fast)**:
  - `pytest -m "not real"`: **40 passed** in 2.9s.
  - `ruff check .`: **All checks passed!**
- **Real Rebaute file test (`pytest -m real`)**:
  - **4 passed** in ~60s (loading 235 polygons, validating semantics, ToA generation, and spread metrics computation).

### 4. Next Phase: Phase 2 (Static Layers)
- **T-9**: DEM derivatives (slope, aspect, ridges, thalwegs, chimney candidates, département cache + manifest) — *Originally listed as reserved*.
- **T-10**: Merge 7 binary NAS vegetation rasters into categorical fuel raster per département via `config/fuel_mapping.yaml`.
- **T-11**: OSM ingestion: `display_*` GeoJSON -> projected GPKG/Parquet with spatial index.
- **T-12**: Road graph with truck-usable edges, dead ends, single-access zones — *Originally listed as reserved*.
- **T-13**: WUI polygons and `WaterPointProvider` + OSM implementation.
