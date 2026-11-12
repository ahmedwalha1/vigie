"""Incident management, build orchestration, analysis queries, and layer endpoints (T-31, T-32, T-38)."""

from __future__ import annotations

import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Query, UploadFile
from shapely.geometry import Point, shape

from cell.analyses.routes import compute_candidate_route
from cell.api.dependencies import app_state, resolve_incident_file, validate_incident_id
from cell.incident.toa import ToAGrid
from cell.incident.validate import validate_incident
from cell.layers.roadgraph import load_road_network
from cell.situation.builder import build_situation
from cell.situation.model import Finding, SituationObject
from cell.situation.render import render_for_llm

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("")
def list_incidents() -> list[dict[str, Any]]:
    """List all incidents with their metadata and current build status (05 §6)."""
    return [i.model_dump() for i in app_state.store.list()]


@router.post("/validate")
async def validate_incident_file(
    file: UploadFile,
    t0: str | None = Form(None),
    step_minutes: float | None = Form(None),
    duration_min: float | None = Form(None),
    ignition_lon: float | None = Form(None),
    ignition_lat: float | None = Form(None),
) -> dict[str, Any]:
    """Validate incident polygons without saving (05 §6)."""
    # Check max size (200MB)
    max_bytes = app_state.config.thresholds.app.upload_max_bytes
    suffix = Path(file.filename or "polygons.geojson").suffix or ".geojson"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = Path(tmp.name)
        total_size = 0
        while chunk := await file.read(1024 * 1024):
            total_size += len(chunk)
            if total_size > max_bytes:
                tmp_path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail={"error": {"code": "payload_too_large", "message": "Fichier trop volumineux (> 200 Mo)"}})
            tmp.write(chunk)

    try:
        t0_dt = datetime.fromisoformat(t0) if t0 else None
        ignition_pt = Point(ignition_lon, ignition_lat) if (ignition_lon is not None and ignition_lat is not None) else None
        report = validate_incident(
            tmp_path,
            t0=t0_dt,
            step_minutes=step_minutes,
            ignition=ignition_pt,
            **({"duration_min": duration_min} if duration_min else {}),
        )
        return report.report.model_dump()
    finally:
        tmp_path.unlink(missing_ok=True)


def _run_build_job(incident_id: str) -> None:
    """Synchronous worker function to run the full SituationBuilder pipeline."""
    data_dir = app_state.store.base_dir.parent
    build_situation(
        incident_id=incident_id,
        data_dir=data_dir,
    )


@router.post("")
async def create_incident(
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    departement: str = Form(...),
    file: UploadFile = ...,
    t0: str | None = Form(None),
    step_minutes: float | None = Form(None),
    duration_min: float | None = Form(None),
    ignition_lon: float | None = Form(None),
    ignition_lat: float | None = Form(None),
) -> dict[str, Any]:
    """Create incident, store raw file, validate, and start background build (05 §6)."""
    max_bytes = app_state.config.thresholds.app.upload_max_bytes
    suffix = Path(file.filename or "polygons.geojson").suffix or ".geojson"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = Path(tmp.name)
        total_size = 0
        while chunk := await file.read(1024 * 1024):
            total_size += len(chunk)
            if total_size > max_bytes:
                tmp_path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail={"error": {"code": "payload_too_large", "message": "Fichier trop volumineux (> 200 Mo)"}})
            tmp.write(chunk)

    t0_dt = datetime.fromisoformat(t0) if t0 else None
    ignition_pt = Point(ignition_lon, ignition_lat) if (ignition_lon is not None and ignition_lat is not None) else None

    # Validate first
    report = validate_incident(
        tmp_path,
        t0=t0_dt,
        step_minutes=step_minutes,
        ignition=ignition_pt,
        **({"duration_min": duration_min} if duration_min else {}),
    )

    if not report.report.is_valid:
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "validation_failed", "message": "Erreurs bloquantes dans le fichier", "report": report.report.model_dump()}},
        )

    # Create in store
    inc = app_state.store.create(
        name=name,
        departement=departement,
        validated=report,
    )

    # Move raw file to source folder
    source_dir = app_state.store.get_incident_dir(inc.id) / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    dest_path = source_dir / f"polygons{suffix}"
    shutil.move(str(tmp_path), str(dest_path))

    # Trigger background build
    background_tasks.add_task(_run_build_job, inc.id)

    return inc.model_dump()


@router.get("/{incident_id}")
def get_incident(incident_id: str) -> dict[str, Any]:
    """Get incident details and status (05 §6)."""
    validate_incident_id(incident_id)
    try:
        inc = app_state.store.get(incident_id)
        return inc.model_dump()
    except Exception:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Incident introuvable"}})


@router.patch("/{incident_id}")
def rename_incident(incident_id: str, payload: dict[str, str]) -> dict[str, Any]:
    """Rename incident."""
    validate_incident_id(incident_id)
    new_name = payload.get("name", "").strip()
    if not new_name:
        raise HTTPException(status_code=422, detail={"error": {"code": "invalid_payload", "message": "Nom requis"}})
    try:
        inc = app_state.store.rename(incident_id, new_name)
        return inc.model_dump()
    except Exception:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Incident introuvable"}})


@router.delete("/{incident_id}")
def delete_incident(incident_id: str) -> dict[str, str]:
    """Delete incident."""
    validate_incident_id(incident_id)
    try:
        app_state.store.delete(incident_id)
        return {"status": "deleted"}
    except Exception:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Incident introuvable"}})


@router.post("/{incident_id}/build")
def start_build(incident_id: str, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Trigger background build for incident."""
    validate_incident_id(incident_id)
    inc = app_state.store.get(incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Incident introuvable"}})
    background_tasks.add_task(_run_build_job, incident_id)
    return {"status": "started"}


@router.get("/{incident_id}/status")
def get_build_status(incident_id: str) -> dict[str, Any]:
    """Get current build status (BuildStatus) (05 §6)."""
    validate_incident_id(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)
    status_file = resolve_incident_file(inc_dir, "status.json")
    if not status_file.exists():
        return {"state": "idle", "steps": []}
    with open(status_file, encoding="utf-8") as f:
        return json.load(f)


@router.get("/{incident_id}/situation")
def get_situation(incident_id: str) -> dict[str, Any]:
    """Get Situation Object (05 §6)."""
    validate_incident_id(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)
    sit_file = resolve_incident_file(inc_dir, "situation.json")
    if not sit_file.exists():
        raise HTTPException(status_code=404, detail={"error": {"code": "not_built", "message": "Situation non construite"}})
    with open(sit_file, encoding="utf-8") as f:
        return json.load(f)


@router.get("/{incident_id}/situation/render")
def get_situation_render(
    incident_id: str,
    focus: str | None = Query(None),
) -> dict[str, Any]:
    """Get operational French prompt rendition of the Situation Object (FR-37)."""
    sit_data = get_situation(incident_id)
    sit = SituationObject.model_validate(sit_data)
    focus_dict = json.loads(focus) if focus else None
    rendered_text = render_for_llm(sit, focus=focus_dict)
    tokens_est = len(rendered_text) // 4
    return {
        "text": rendered_text,
        "tokens_est": tokens_est,
        "focus_active": focus_dict is not None,
    }


# Findings shown per kind in the UI list; the rest stay on the map and in the situation object.
_KIND_CAPS = {"road_cut": 10, "dead_end": 8, "single_access": 8, "hazard": 8, "thalweg": 4, "ridge": 0, "water_gap": 6}
_KIND_LABELS = {
    "road_cut": "routes coupées", "dead_end": "culs-de-sac menacés", "single_access": "zones à accès unique",
    "hazard": "dangers", "wui": "quartiers en lisière de forêt", "thalweg": "passages de thalweg", "ridge": "passages de crête", "water_gap": "zones sans point d'eau",
}


def curate_findings(findings: list[Finding], default_cap: int = 12) -> list[Finding]:
    """Most urgent findings first, capped per kind, with one summary line per capped kind."""
    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    ranked = sorted(findings, key=lambda f: (sev_rank.get(f.severity, 4), f.eta_min if f.eta_min is not None else 99999))
    seen: dict[str, int] = {}
    kept: list[Finding] = []
    hidden: dict[str, list[Finding]] = {}
    for f in ranked:
        key = "wui" if f.id.startswith("exp:wui") else f.kind
        n = seen.get(key, 0)
        seen[key] = n + 1
        if n < (_KIND_CAPS.get(f.kind, default_cap) if key != "wui" else 5):
            kept.append(f)
        else:
            hidden.setdefault(key, []).append(f)
    for kind, rest in hidden.items():
        label = _KIND_LABELS.get(kind, kind)
        kept.append(Finding(
            id=f"summary:{kind}", kind="summary", severity="low", eta_min=None,
            title=f"+ {len(rest)} autres {label} non listés (voir la carte)",
            geometry_ref=rest[0].geometry_ref, data_quality="agrégé",
        ))
    return kept


@router.get("/{incident_id}/findings")
def get_findings(incident_id: str, all: bool = Query(False)) -> list[dict[str, Any]]:
    """Findings ranked by urgency, curated for the UI (`?all=true` returns every finding)."""
    sit_data = get_situation(incident_id)
    sit = SituationObject.model_validate(sit_data)
    findings = sit.all_findings()
    if not all:
        findings = curate_findings(findings)
    else:
        sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        findings.sort(key=lambda f: (sev_rank.get(f.severity, 4), f.eta_min if f.eta_min is not None else 99999))
    return [f.model_dump() for f in findings]


@router.get("/{incident_id}/eta")
def get_eta_point(
    incident_id: str,
    lon: float = Query(...),
    lat: float = Query(...),
) -> dict[str, Any]:
    """Query fire arrival time for a specific coordinate (FR-8, F-2)."""
    validate_incident_id(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)
    toa_tif = resolve_incident_file(inc_dir, "toa.tif")
    if not toa_tif.exists():
        raise HTTPException(status_code=404, detail={"error": {"code": "no_toa", "message": "Surface ToA non construite"}})
    grid = ToAGrid.load(toa_tif)
    eta = grid.arrival_time(Point(lon, lat), crs="EPSG:4326").eta_min
    return {
        "coordinates": [lon, lat],
        "eta_min": eta,
    }


@router.post("/{incident_id}/eta")
def get_eta_geometry(
    incident_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Query first/last contact for an arbitrary GeoJSON geometry (FR-8)."""
    validate_incident_id(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)
    toa_tif = resolve_incident_file(inc_dir, "toa.tif")
    if not toa_tif.exists():
        raise HTTPException(status_code=404, detail={"error": {"code": "no_toa", "message": "Surface ToA non construite"}})
    grid = ToAGrid.load(toa_tif)
    geom_dict = payload.get("geometry", payload)
    geom = shape(geom_dict)
    first_eta, last_eta, fraction = grid.geometry_arrival(geom, input_crs="EPSG:4326")
    return {
        "first_contact_min": first_eta,
        "last_contact_min": last_eta,
        "fraction_burned": fraction,
    }


def get_layer_geojson(
    incident_id: str,
    layer_name: str,
) -> Any:
    """Return map layer as GeoJSON in EPSG:4326 (05 §6)."""
    validate_incident_id(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)

    # 1. Polygons layer
    if layer_name == "polygons":
        poly_gpkg = resolve_incident_file(inc_dir, "polygons.gpkg")
        if not poly_gpkg.exists():
            raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Layer not found"}})
        gdf = gpd.read_file(poly_gpkg, layer="steps").to_crs("EPSG:4326")
        return json.loads(gdf.to_json())

    # 2. Findings-based layers
    sit_file = resolve_incident_file(inc_dir, "situation.json")
    if not sit_file.exists():
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Situation non construite"}})
    sit = SituationObject.model_validate_json(sit_file.read_text(encoding="utf-8"))

    findings_to_export: list[Finding] = []
    if layer_name == "exposure":
        findings_to_export = sit.exposure
    elif layer_name == "roads_cut":
        findings_to_export = sit.access.roads_cut + sit.access.dead_ends_affected
    elif layer_name == "hazards":
        findings_to_export = sit.hazards
    elif layer_name == "terrain_flags":
        findings_to_export = sit.terrain.thalweg_crossings + sit.terrain.ridge_crossings
    else:
        # Default empty GeoJSON FeatureCollection
        return {"type": "FeatureCollection", "features": []}

    features = []
    for f in findings_to_export:
        coords = f.geometry_ref.coordinates
        if coords:
            geom_type = f.geometry_ref.type.capitalize()
            if geom_type.lower() == "point":
                geom = {"type": "Point", "coordinates": coords}
            elif geom_type.lower() in ("linestring", "line"):
                geom = {"type": "LineString", "coordinates": coords}
            else:
                geom = {"type": "Point", "coordinates": coords[:2]}
            features.append({
                "type": "Feature",
                "id": f.id,
                "geometry": geom,
                "properties": {
                    "id": f.id,
                    "kind": f.kind,
                    "severity": f.severity,
                    "title": f.title,
                    "eta_min": f.eta_min,
                    "evac_window_min": f.evac_window_min,
                    "doctrine": f.doctrine,
                },
            })

    return {"type": "FeatureCollection", "features": features}


@router.post("/{incident_id}/weather/refresh")
def refresh_weather(incident_id: str, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Re-fetch weather and invalidate brief as outdated (FR-63)."""
    validate_incident_id(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)

    # Invalidate briefs
    briefs_dir = inc_dir / "briefs"
    if briefs_dir.exists():
        for b_file in briefs_dir.glob("*.json"):
            try:
                data = json.loads(b_file.read_text(encoding="utf-8"))
                data["outdated"] = True
                b_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
            except Exception:
                pass

    # Trigger rebuild
    background_tasks.add_task(_run_build_job, incident_id)
    return {"status": "refreshing"}


@router.post("/{incident_id}/routes")
def get_routes(incident_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Calculate candidate truck routes avoiding roads cut before arrival (T-38; FR-64)."""
    validate_incident_id(incident_id)
    origin = payload.get("origin")
    targets = payload.get("targets", [])
    if not origin or not targets:
        raise HTTPException(status_code=422, detail={"error": {"code": "invalid_payload", "message": "Origin and targets required"}})

    inc = app_state.store.get(incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Incident not found"}})

    # Load road graph
    dept_dir = app_state.store.base_dir.parent / "cache" / inc.departement
    graph = load_road_network(dept_dir)

    # Load roads cut
    sit_data = get_situation(incident_id)
    sit = SituationObject.model_validate(sit_data)
    roads_cut = sit.access.roads_cut

    results = []
    for tgt in targets:
        res = compute_candidate_route(
            graph=graph,
            origin_4326=tuple(origin),
            target_4326=tuple(tgt),
            roads_cut=roads_cut,
        )
        results.append(res)

    return {"origin": origin, "routes": results}
