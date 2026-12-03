# CLAUDE.md

**Wildfire Planning Cell Assistant.** Desktop tool for a fire-service planning cell. Input: a time series of precomputed cumulative fire polygons (real test: 235 polygons). Code computes a deterministic **Situation Object** (ETAs, exposure, roads, terrain, fuel, weather, water, hazards). Trigger rules turn findings into French doctrine queries to an existing RAG engine. An LLM writes a French SAOIECL brief and answers scoped questions. **The LLM never computes numbers.** Scope v1: per-département pipelines (dev data Var 83; first real test fire is the Rebaute fire, Aude 11), single user, local.

## Read first
`docs/01-PRD.md` → `02-requirements.md` → `03-app-flow.md` → `04-design-brief.md` → `05-backend-schema.md` → `06-implementation-plan.md` → `07-inputs-checklist.md` (real data paths and inspection findings). Follow the plan in order (T-1…T-39). Assumptions are listed in PRD §9 (A-1…A-21).

## Stack
Python ≥ 3.11, FastAPI, Pydantic v2, GeoPandas, Shapely 2, rasterio, pyproj, igraph, numpy/scipy, PyYAML, httpx, python-docx, pytest, ruff.
Frontend: Vite + React + TypeScript + MapLibre GL, plain CSS variables. No database: files under `data/`.
LLM: provider interface, default Ollama (`gemma4:e4b`). Weather: Open-Meteo (cached). RAG: in-repo `rag_cards` index (`RagCardsRetriever`, or the `rag_service` container when `rag.url` is set).

## Layout
`cell/` (incident, layers incl. `layers/export.py` = map layer export, analyses, situation, doctrine, llm, export, api), `tests/`, `fixtures/`, `frontend/` (see `frontend/README.md`: `api/`, `components/`, `features/{map,findings,brief,chat,incidents}`, `lib/`, `styles/`), `config.yaml`, `rules.yaml`, `config/fuel_mapping.yaml`, `data/` (gitignored).

## Commands
- Install: `pip install -e .[dev]` ; `cd frontend && npm install`
- Test: `pytest` (no GPU/network/Ollama needed) ; lint: `ruff check .`
- Cache: `python -m cell.cli build-cache --dept 11`
- Run: `ollama serve` ; `cd frontend && npm run build` ; `python -m uvicorn cell.api.app:app --host 127.0.0.1 --port 8001` (serves API + UI on :8001) ; UI dev: `cd frontend && npm run dev`
- Docker: `docker compose up -d --build` (one container, API + UI on 127.0.0.1:8001, restarts with Docker Desktop; uses the host's Ollama; mounts `data/`, `D:/osm`, the département shapefile)
- Type-check UI: `cd frontend && npm run build`

## Conventions
- Analyses are pure functions `(incident, layers) -> section`; no network, no LLM inside.
- Working CRS EPSG:2154; display EPSG:4326; times are timezone-aware; ETAs are minutes since t0.
- Every finding has severity, eta_min, geometry_ref, data_quality. Every external fact has source + fetched_at.
- All thresholds in `config.yaml`; no magic numbers in code. No hardcoded département bounds.
- UI text and generated briefs in French; code, keys, logs in English.
- Files written atomically; incident ids are 32-hex and validated before use.
- Small functions, one test per analysis on a hand-checkable geometry.

## Rules
- NEVER modify `D:\DATA\firefighter-rag` (read-only reference; the app no longer uses it).
- Ask before changing the schema (doc 05) or adding a dependency; never commit secrets or `data/`.
- Doctrine must be cited by `citation_id`; never invent doctrine; frame output as decision support.
- Update `/docs` when a decision changes; log unplanned decisions in `docs/decisions.md`.
