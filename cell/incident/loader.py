"""Polygon loader for the Wildfire Planning Cell Assistant (F-1; FR-1–FR-4).

Loads fire polygons from GeoJSON, GeoPackage, or zipped shapefiles.
Assigns times (FR-2, A-2), repairs invalid geometries (FR-4),
and reprojects to EPSG:2154 (FR-3).
"""

from __future__ import annotations

import datetime
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon


class IncidentLoadingError(Exception):
    """Raised when a blocking error occurs during polygon loading."""

    def __init__(self, message: str, errors: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.errors = errors


@dataclass
class LoadedIncident:
    """Result of loading fire polygon dataset."""

    gdf: gpd.GeoDataFrame
    source_crs: str | None
    crs_inferred: bool = False
    repairs: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    data_gaps: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Return True if no blocking errors occurred."""
        return len(self.errors) == 0


def _extract_zip_shapefile(zip_path: Path, temp_dir: Path) -> Path:
    """Extract a zipped shapefile safely and return path to the .shp file."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            # Zip slip protection
            target_path = (temp_dir / member).resolve()
            if not str(target_path).startswith(str(temp_dir.resolve())):
                raise ValueError(f"Tentative d'extraction non autorisée détectée dans l'archive zip: {member}")
        zf.extractall(temp_dir)

    shp_files = list(temp_dir.glob("*.shp"))
    if not shp_files:
        shp_files = list(temp_dir.rglob("*.shp"))
    if not shp_files:
        raise FileNotFoundError(f"Aucun fichier .shp trouvé dans l'archive {zip_path.name}")
    return shp_files[0]


def _read_raw_gdf(
    source: str | Path | list[Path],
    layer: str | None = None,
) -> tuple[gpd.GeoDataFrame, Path | None]:
    """Read raw GeoDataFrame from file(s) and return GDF and optional temp dir to clean up."""
    temp_dir_to_clean: Path | None = None

    if isinstance(source, list):
        # Multiple files provided
        dfs = []
        for p in source:
            sub_gdf = gpd.read_file(p, layer=layer)
            dfs.append(sub_gdf)
        if not dfs:
            raise ValueError("Liste de fichiers vide fournie.")
        raw_gdf = pd.concat(dfs, ignore_index=True)
        if not isinstance(raw_gdf, gpd.GeoDataFrame):
            raw_gdf = gpd.GeoDataFrame(raw_gdf, geometry="geometry", crs=dfs[0].crs)
        return raw_gdf, None

    path = Path(source)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable: {path}")

    suffix = path.suffix.lower()
    if suffix == ".zip":
        temp_dir = Path(tempfile.mkdtemp(prefix="cell_shp_"))
        temp_dir_to_clean = temp_dir
        shp_path = _extract_zip_shapefile(path, temp_dir)
        raw_gdf = gpd.read_file(shp_path)
    elif suffix in (".gpkg", ".geopackage"):
        raw_gdf = gpd.read_file(path, layer=layer)
    elif suffix in (".geojson", ".json"):
        raw_gdf = gpd.read_file(path)
    elif suffix == ".shp":
        raw_gdf = gpd.read_file(path)
    else:
        # Attempt generic read
        raw_gdf = gpd.read_file(path, layer=layer)

    return raw_gdf, temp_dir_to_clean


def _infer_crs_from_bounds(gdf: gpd.GeoDataFrame) -> str | None:
    """Infer CRS if missing by checking coordinate bounding box."""
    minx, miny, maxx, maxy = gdf.total_bounds
    # Check if bounds are in WGS84 coordinates (France lon -5 to 10, lat 41 to 52)
    if -180.0 <= minx <= 180.0 and -180.0 <= maxx <= 180.0 and -90.0 <= miny <= 90.0 and -90.0 <= maxy <= 90.0:
        return "EPSG:4326"
    # Check if bounds are in French Lambert-93 coordinates (~100,000 to 1,300,000 / 6,000,000 to 7,200,000)
    if 50000.0 <= minx <= 1500000.0 and 5500000.0 <= miny <= 7500000.0:
        return "EPSG:2154"
    return None


def _repair_geometry(geom: Any, step: int) -> tuple[Any, dict[str, Any] | None]:
    """Repair invalid geometry using shapely.make_valid (FR-4)."""
    if geom is None or geom.is_empty:
        return geom, None

    if geom.is_valid:
        return geom, None

    repaired = shapely.make_valid(geom)
    repair_info = {
        "step": step,
        "message": f"Géométrie invalide à l'étape {step} réparée via make_valid",
    }

    # Extract polygon portions if a collection is produced
    if isinstance(repaired, GeometryCollection):
        polys = [g for g in repaired.geoms if isinstance(g, (Polygon, MultiPolygon))]
        if polys:
            repaired = shapely.unary_union(polys)
    return repaired, repair_info


def load_polygons(
    source: str | Path | list[Path],
    layer: str | None = None,
    crs_override: str | None = None,
    step_minutes: float | None = None,
    first_polygon_min: float = 0.0,
    duration_min: float = 720.0,
    t0: datetime.datetime | None = None,
    raise_on_error: bool = True,
) -> LoadedIncident:
    """Load, validate time, reproject, and repair fire simulation polygons (FR-1–FR-4)."""
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    repairs: list[dict[str, Any]] = []
    data_gaps: list[str] = []

    temp_cleanup: Path | None = None
    try:
        raw_gdf, temp_cleanup = _read_raw_gdf(source, layer=layer)
    except Exception as exc:
        err = {"code": "load_failed", "message": f"Impossible de lire le fichier: {exc}"}
        errors.append(err)
        if raise_on_error:
            raise IncidentLoadingError(err["message"], errors) from exc
        empty_gdf = gpd.GeoDataFrame(columns=["step", "time_min", "geometry"])
        return LoadedIncident(
            gdf=empty_gdf,
            source_crs=None,
            errors=errors,
        )
    finally:
        if temp_cleanup and temp_cleanup.exists():
            import shutil
            shutil.rmtree(temp_cleanup, ignore_errors=True)

    if len(raw_gdf) == 0:
        err = {"code": "empty_dataset", "message": "Le fichier ne contient aucun polygone."}
        errors.append(err)
        if raise_on_error:
            raise IncidentLoadingError(err["message"], errors)
        return LoadedIncident(gdf=raw_gdf, source_crs=None, errors=errors)

    # 1. CRS detection and reprojection (FR-3)
    source_crs = crs_override or (raw_gdf.crs.to_string() if raw_gdf.crs is not None else None)
    crs_inferred = False

    if source_crs is None:
        inferred = _infer_crs_from_bounds(raw_gdf)
        if inferred is not None:
            source_crs = inferred
            crs_inferred = True
            warnings.append({
                "code": "inferred_crs",
                "message": f"CRS absent du fichier d'origine ; {source_crs} déduit des coordonnées géographiques.",
            })
        else:
            errors.append({
                "code": "missing_crs",
                "message": "CRS manquant et impossible à déduire automatiquement des coordonnées. Veuillez spécifier un CRS.",
            })

    if source_crs is not None:
        raw_gdf = raw_gdf.set_crs(source_crs, allow_override=True)

    # 2. Time assignment (FR-2, A-2)
    # Search for candidate time column (case-insensitive)
    time_col = None
    col_map = {c.lower(): c for c in raw_gdf.columns}
    for candidate in ["time_min", "time", "t", "minutes", "hours", "datetime"]:
        if candidate in col_map:
            time_col = col_map[candidate]
            break

    n_polygons = len(raw_gdf)
    times: list[float] = []

    if time_col is not None:
        col_lower = time_col.lower()
        if col_lower == "hours":
            times = [float(v) * 60.0 for v in raw_gdf[time_col]]
        elif col_lower == "datetime":
            for val in raw_gdf[time_col]:
                if isinstance(val, str):
                    dt = pd.to_datetime(val)
                else:
                    dt = val
                if t0 is not None:
                    delta_min = (dt - t0).total_seconds() / 60.0
                    times.append(float(delta_min))
                else:
                    times.append(float(dt.timestamp() / 60.0))
        else:
            times = [float(v) for v in raw_gdf[time_col]]
    elif step_minutes is not None:
        times = [first_polygon_min + i * float(step_minutes) for i in range(n_polygons)]
    else:
        # Default duration evenly distributed
        if n_polygons == 1:
            times = [first_polygon_min]
        else:
            step_calc = float(duration_min) / float(n_polygons - 1)
            times = [first_polygon_min + i * step_calc for i in range(n_polygons)]

        # Check if file has only "id" (or no time)
        attr_cols = [c for c in raw_gdf.columns if c.lower() != "geometry"]
        if attr_cols == ["id"] or not attr_cols:
            data_gaps.append(
                f"Temps par polygone déduit par défaut : durée simulée de {duration_min} min "
                f"répartie uniformément sur {n_polygons} polygones (A-2). Les vitesses de propagation en dépendent."
            )

    # Validate strictly increasing times
    for i in range(len(times) - 1):
        t_curr = times[i]
        t_next = times[i + 1]
        if t_next == t_curr:
            errors.append({
                "code": "duplicate_times",
                "step": i + 2,
                "message": f"Temps en double détecté aux étapes {i + 1} et {i + 2} (t = {t_curr:.2f} min).",
            })
        elif t_next < t_curr:
            errors.append({
                "code": "out_of_order_times",
                "step": i + 2,
                "message": f"Temps non croissants détectés : étape {i + 2} (t = {t_next:.2f}) < étape {i + 1} (t = {t_curr:.2f}).",
            })

    # 3. Geometry repair and reprojection to EPSG:2154 (FR-3, FR-4)
    repaired_geoms = []
    for idx, geom in enumerate(raw_gdf.geometry):
        step_num = idx + 1
        rep_geom, rep_info = _repair_geometry(geom, step_num)
        if rep_info:
            repairs.append(rep_info)
            warnings.append({
                "code": "repaired_geometry",
                "step": step_num,
                "message": rep_info["message"],
            })
        repaired_geoms.append(rep_geom)

    raw_gdf["geometry"] = repaired_geoms

    # Reproject to EPSG:2154 if valid CRS
    if source_crs is not None and "missing_crs" not in [e["code"] for e in errors]:
        try:
            raw_gdf = raw_gdf.to_crs("EPSG:2154")
        except Exception as exc:
            errors.append({
                "code": "reprojection_failed",
                "message": f"Échec de reprojection vers EPSG:2154: {exc}",
            })

    # Build final standardized GeoDataFrame
    raw_gdf["step"] = [i + 1 for i in range(n_polygons)]
    raw_gdf["time_min"] = [round(t, 4) for t in times]

    # Reorder columns: step, time_min, geometry, ...
    cols = ["step", "time_min", "geometry"] + [c for c in raw_gdf.columns if c not in ("step", "time_min", "geometry")]
    final_gdf = raw_gdf[cols]

    result = LoadedIncident(
        gdf=final_gdf,
        source_crs=source_crs,
        crs_inferred=crs_inferred,
        repairs=repairs,
        warnings=warnings,
        errors=errors,
        data_gaps=data_gaps,
    )

    if raise_on_error and not result.is_valid:
        error_msgs = "; ".join(e["message"] for e in errors)
        raise IncidentLoadingError(f"Erreurs bloquantes lors du chargement des polygones: {error_msgs}", errors)

    return result
