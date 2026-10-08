# Decisions Log

Every decision not explicitly covered by the docs is logged here with date, task, decision, and rationale.

| Date | Task | Decision | Reason |
|---|---|---|---|
| 2026-10-08 | T-1 | Use Python 3.11 `.venv` created with `--system-site-packages` and install `igraph` | Leverages pre-existing Windows binary builds of GDAL, rasterio, geopandas, and shapely in Python 3.11 environment while isolating project dependencies and editable install. |
| 2026-10-08 | T-1 | Rename initial `fixutures` folder to `fixtures` and ensure `.gitignore` excludes `fixtures/real/` and `data/` | Enforces Rule 7 preventing commit of large simulation files while maintaining standard project layout. |
| 2026-10-08 | T-3 | Store synthetic test fixtures in `fixtures/synthetic/` generated via `tests/fixtures_gen.py` | Allows unit and geometry tests to run deterministically and fast (< 2 s) in CI/local runs without network, GPU, or NAS access (NFR-5, A-19). |
