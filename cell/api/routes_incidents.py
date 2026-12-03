"""Incident management, build orchestration, analysis queries, and layer endpoints (T-31, T-32, T-38)."""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Query, UploadFile
from shapely.geometry import Point, shape

from cell.analyses.routes import compute_candidate_route
from cell.api.dependencies import IncidentId, app_state, load_situation
from cell.auth import require_user
from cell.errors import api_error
from cell.incident.departement import detect_departement
from cell.incident.toa import ToAGrid
from cell.incident.validate import ValidatedIncident, ValidationItem, validate_incident
from cell.layers.cache import build_dept_cache, missing_steps
from cell.layers.roadgraph import load_road_network
from cell.situation.builder import StatusTracker, build_situation
from cell.situation.model import Finding
from cell.situation.render import render_for_llm

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("")
def list_incidents() -> list[dict[str, Any]]:
    """List all incidents with their metadata and current build status (05 §6)."""
    return [i.model_dump() for i in app_state.store.list()]


async def _save_upload(file: UploadFile) -> Path:
    """Stream an upload to a temp file, enforcing the configured size limit."""
    max_bytes = app_state.config.thresholds.app.upload_max_bytes
    suffix = Path(file.filename or "polygons.geojson").suffix or ".geojson"
    too_big = False
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = Path(tmp.name)
        total_size = 0
        while chunk := await file.read(1024 * 1024):
            total_size += len(chunk)
            if total_size > max_bytes:
                too_big = True
                break
            tmp.write(chunk)
    if too_big:
        tmp_path.unlink(missing_ok=True)
        raise api_error(413, "payload_too_large", "Fichier trop volumineux (> 200 Mo)")
    return tmp_path


def _validate_upload(
    path: Path,
    t0: str | None,
    step_minutes: float | None,
    duration_min: float | None,
    ignition_lon: float | None,
    ignition_lat: float | None,
) -> ValidatedIncident:
    ignition = Point(ignition_lon, ignition_lat) if ignition_lon is not None and ignition_lat is not None else None
    validated = validate_incident(
        path,
        t0=datetime.fromisoformat(t0) if t0 else None,
        step_minutes=step_minutes,
        ignition=ignition,
        **({"duration_min": duration_min} if duration_min else {}),
    )
    if not t0:  # FR-6: a defaulted t0 silently gives another day's weather (docs/ribaute-test.md)
        report = validated.report
        report.warnings = [w for w in report.warnings if w.code != "t0_defaulted"]
        report.errors.append(ValidationItem(code="t0_missing", message="Date et heure t0 obligatoires : elles déterminent la météo utilisée."))
        report.is_valid = False
    report = validated.report
    if not validated.gdf_cumulative.empty:  # independent of t0, so the form shows it as soon as the file is chosen
        report.departement = detect_departement(validated.gdf_cumulative.to_crs("EPSG:2154"))
        if report.departement is None:
            report.errors.append(ValidationItem(code="departement_unknown", message="Département introuvable : les polygones sont hors de France métropolitaine, ou le fichier des départements (paths.departements) est absent."))
            report.is_valid = False
    return validated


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
    tmp_path = await _save_upload(file)
    try:
        return _validate_upload(tmp_path, t0, step_minutes, duration_min, ignition_lon, ignition_lat).report.model_dump()
    finally:
        tmp_path.unlink(missing_ok=True)


def _run_build_job(incident_id: str, force: bool = False) -> None:
    """Prepare the département's data on first use (minutes: DEM, fuel, OSM, roads, WUI), then build the situation."""
    dept = str(app_state.store.get(incident_id).departement)
    if missing_steps(dept, app_state.store.root / "cache"):
        # ponytail: no lock, two first fires in one new département build its cache twice; add a per-département lock if that happens
        tracker = StatusTracker(app_state.store.get_incident_dir(incident_id))
        tracker.start_step("dept_cache")
        t = time.perf_counter()
        try:
            build_dept_cache(dept, log=logging.getLogger(__name__).info)
            msg = f"Données du département {dept} préparées"
        except Exception as e:  # NAS or OSM source unreachable: the build goes on and reports the gap
            logging.getLogger(__name__).exception("département %s cache failed", dept)
            msg = f"Préparation des données du département {dept} échouée : {e}"
        tracker.complete_step("dept_cache", time.perf_counter() - t, msg)
    build_situation(incident_id=incident_id, data_dir=app_state.store.root, force=force)


@router.post("")
async def create_incident(
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    file: UploadFile = ...,
    t0: str | None = Form(None),
    step_minutes: float | None = Form(None),
    duration_min: float | None = Form(None),
    ignition_lon: float | None = Form(None),
    ignition_lat: float | None = Form(None),
    user: str = Depends(require_user),
) -> dict[str, Any]:
    """Create incident, store raw file, validate, and start background build (05 §6); records who created it."""
    tmp_path = await _save_upload(file)
    try:
        validated = _validate_upload(tmp_path, t0, step_minutes, duration_min, ignition_lon, ignition_lat)
        if not validated.report.is_valid:
            raise api_error(
                400, "validation_failed", "Erreurs bloquantes dans le fichier", report=validated.report.model_dump()
            )
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    inc = app_state.store.create(name=name, departement=validated.report.departement or "", validated=validated, created_by=user)

    source_dir = app_state.store.get_incident_dir(inc.id) / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tmp_path), str(source_dir / f"polygons{tmp_path.suffix}"))

    background_tasks.add_task(_run_build_job, inc.id)
    return inc.model_dump()


@router.get("/{incident_id}")
def get_incident(incident_id: IncidentId) -> dict[str, Any]:
    """Get incident details and status (05 §6)."""
    return app_state.store.get(incident_id).model_dump()


@router.patch("/{incident_id}")
def rename_incident(incident_id: IncidentId, payload: dict[str, str]) -> dict[str, Any]:
    """Rename incident."""
    new_name = payload.get("name", "").strip()
    if not new_name:
        raise api_error(422, "invalid_payload", "Nom requis")
    try:
        return app_state.store.rename(incident_id, new_name).model_dump()
    except ValueError as e:
        raise api_error(422, "invalid_payload", str(e)) from None


@router.delete("/{incident_id}")
def delete_incident(incident_id: IncidentId) -> dict[str, str]:
    """Delete incident."""
    app_state.store.delete(incident_id)
    return {"status": "deleted"}


@router.post("/{incident_id}/build")
def start_build(incident_id: IncidentId, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Trigger background build for incident."""
    app_state.store.get(incident_id)  # 404 when unknown
    background_tasks.add_task(_run_build_job, incident_id)
    return {"status": "started"}


@router.get("/{incident_id}/status")
def get_build_status(incident_id: IncidentId) -> dict[str, Any]:
    """Get current build status (BuildStatus) (05 §6)."""
    status_file = app_state.store.get_incident_dir(incident_id) / "status.json"
    if not status_file.exists():
        return {"state": "idle", "steps": []}
    with open(status_file, encoding="utf-8") as f:
        return json.load(f)


@router.get("/{incident_id}/situation")
def get_situation(incident_id: IncidentId) -> dict[str, Any]:
    """Get Situation Object (05 §6)."""
    return load_situation(incident_id).model_dump(mode="json")


@router.get("/{incident_id}/situation/render")
def get_situation_render(
    incident_id: IncidentId,
    focus: str | None = Query(None),
) -> dict[str, Any]:
    """Get operational French prompt rendition of the Situation Object (FR-37)."""
    sit = load_situation(incident_id)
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


_SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _urgency(f: Finding) -> tuple[int, float]:
    return _SEVERITY_RANK.get(f.severity, 4), f.eta_min if f.eta_min is not None else 99999


def curate_findings(findings: list[Finding], default_cap: int = 12) -> list[Finding]:
    """Most urgent findings first, capped per kind, with one summary line per capped kind."""
    ranked = sorted(findings, key=_urgency)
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
def get_findings(incident_id: IncidentId, all: bool = Query(False)) -> list[dict[str, Any]]:
    """Findings ranked by urgency, curated for the UI (`?all=true` returns every finding)."""
    sit = load_situation(incident_id)
    findings = sorted(sit.all_findings(), key=_urgency) if all else curate_findings(sit.all_findings())
    return [f.model_dump() for f in findings]


def _toa_grid(incident_id: str) -> ToAGrid:
    toa_tif = app_state.store.get_incident_dir(incident_id) / "toa.tif"
    if not toa_tif.exists():
        raise api_error(404, "no_toa", "Surface ToA non construite")
    return ToAGrid.load(toa_tif)


@router.get("/{incident_id}/eta")
def get_eta_point(
    incident_id: IncidentId,
    lon: float = Query(...),
    lat: float = Query(...),
) -> dict[str, Any]:
    """Query fire arrival time for a specific coordinate (FR-8, F-2)."""
    eta = _toa_grid(incident_id).arrival_time(Point(lon, lat), crs="EPSG:4326").eta_min
    return {"coordinates": [lon, lat], "eta_min": eta}


@router.post("/{incident_id}/eta")
def get_eta_geometry(
    incident_id: IncidentId,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Query first/last contact for an arbitrary GeoJSON geometry (FR-8)."""
    res = _toa_grid(incident_id).arrival_time(shape(payload.get("geometry", payload)), crs="EPSG:4326")
    return {
        "first_contact_min": res.first_contact,
        "last_contact_min": res.last_contact,
        "fraction_burned": res.fraction_reached,
    }


@router.post("/{incident_id}/weather/refresh")
def refresh_weather(incident_id: IncidentId, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Re-fetch weather and invalidate brief as outdated (FR-63)."""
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

    # force: an unforced build returns the cached situation (same config hash) and never refetches weather
    # ponytail: rebuilds every section, not only the weather-dependent ones (FR-63); split the builder if it is too slow
    background_tasks.add_task(_run_build_job, incident_id, True)
    return {"status": "refreshing"}


@router.post("/{incident_id}/routes")
def get_routes(incident_id: IncidentId, payload: dict[str, Any]) -> dict[str, Any]:
    """Calculate candidate truck routes avoiding roads cut before arrival (T-38; FR-64)."""
    origin = payload.get("origin")
    targets = payload.get("targets", [])
    if not origin or not targets:
        raise api_error(422, "invalid_payload", "Origin and targets required")

    graph = load_road_network(app_state.store.cache_root(app_state.store.get(incident_id)))

    # Load roads cut
    roads_cut = load_situation(incident_id).access.roads_cut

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
