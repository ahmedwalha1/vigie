"""Map layer catalog, GeoJSON layers and raster overlays for the web UI (F-9, FR-54)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse, Response

from cell.api.dependencies import IncidentId, app_state
from cell.errors import api_error
from cell.layers import export

router = APIRouter(prefix="/incidents/{incident_id}", tags=["layers"])


def _paths(incident_id: str) -> tuple[Path, Path]:
    inc = app_state.store.get(incident_id)
    return app_state.store.get_incident_dir(incident_id), app_state.store.cache_root(inc)


def _missing(name: str):
    return api_error(404, "layer_unavailable", f"Couche « {name} » indisponible (cache non construit)")


@router.get("/layers")
def list_layers(incident_id: IncidentId) -> dict[str, Any]:
    """Layer catalog with availability and the fire bounding box (EPSG:4326)."""
    inc_dir, cache_root = _paths(incident_id)
    bbox = export.bbox_4326(inc_dir) if (inc_dir / "polygons.gpkg").exists() else None
    return {"bbox": bbox, "layers": export.catalog(inc_dir, cache_root)}


@router.get("/layers/{name}")
def get_layer(
    incident_id: IncidentId,
    name: str,
    bbox: str | None = Query(None, description="west,south,east,north (EPSG:4326): serve the viewport, whole département"),
    zoom: float = Query(12.0),
) -> Response:
    """GeoJSON (EPSG:4326): the fire area (cached) or, with ``bbox``, any viewport of the département."""
    inc_dir, cache_root = _paths(incident_id)
    entry = export.CATALOG.get(name)
    if entry is None or entry["kind"] != "vector":
        raise api_error(404, "unknown_layer", f"Couche inconnue : {name}")
    try:
        if bbox and name != "polygons":
            w, so, e, n = (float(v) for v in bbox.split(","))
            body = export.vector_viewport(name, inc_dir, cache_root, (w, so, e, n), zoom)
            return Response(body, media_type="application/geo+json")
        path = export.vector_path(name, inc_dir, cache_root)
    except FileNotFoundError:
        raise _missing(name) from None
    except ValueError:
        raise api_error(422, "bad_bbox", "bbox invalide") from None
    return FileResponse(path, media_type="application/geo+json")


@router.get("/rasters/{name}/meta")
def get_raster_meta(incident_id: IncidentId, name: str) -> dict[str, Any]:
    """Corner coordinates for a raster overlay image source."""
    inc_dir, cache_root = _paths(incident_id)
    entry = export.CATALOG.get(name)
    if entry is None or entry["kind"] != "raster":
        raise api_error(404, "unknown_layer", f"Couche inconnue : {name}")
    try:
        _, meta = export.raster_files(name, inc_dir, cache_root)
    except FileNotFoundError:
        raise _missing(name) from None
    return json.loads(meta.read_text(encoding="utf-8"))


@router.get("/rasters/{name}.png")
def get_raster_png(
    incident_id: IncidentId,
    name: str,
    bbox: str | None = Query(None, description="west,south,east,north (EPSG:4326): render the viewport, whole département"),
) -> Response:
    inc_dir, cache_root = _paths(incident_id)
    entry = export.CATALOG.get(name)
    if entry is None or entry["kind"] != "raster":
        raise api_error(404, "unknown_layer", f"Couche inconnue : {name}")
    if bbox:
        try:
            w, so, e, n = (float(v) for v in bbox.split(","))
            return Response(export.raster_viewport(name, inc_dir, cache_root, (w, so, e, n)), media_type="image/png")
        except FileNotFoundError:
            raise _missing(name) from None
        except ValueError:
            raise api_error(422, "bad_bbox", "bbox invalide") from None
    try:
        png, _ = export.raster_files(name, inc_dir, cache_root)
    except FileNotFoundError:
        raise _missing(name) from None
    return FileResponse(png, media_type="image/png")
