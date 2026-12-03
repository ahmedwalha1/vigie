"""Incident validation and semantics detection (F-1; FR-5–FR-7).

Tests containment of polygon k in k+1 (cumulative vs front, FR-5).
Handles t0 timezone validation and default ignition centroid (FR-6).
Produces ValidationReport and builds cumulative burned area GeoDataFrame (FR-7).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

import geopandas as gpd
import pyproj
import shapely
from pydantic import BaseModel, Field
from shapely.geometry import Point

from cell.incident.loader import LoadedIncident, load_polygons

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


class ValidationItem(BaseModel):
    """Validation issue item (error or warning)."""

    code: str
    message: str
    step: int | None = None


class ValidationReport(BaseModel):
    """Validation report stored with incident and returned to client (FR-7)."""

    errors: list[ValidationItem] = Field(default_factory=list)
    warnings: list[ValidationItem] = Field(default_factory=list)
    crs_in: str | None = None
    crs_inferred: bool = False
    times_min: list[float] = Field(default_factory=list)
    repairs: list[dict[str, Any]] = Field(default_factory=list)
    semantics: Literal["cumulative", "front"] = "cumulative"
    is_valid: bool = True
    departement: str | None = None  # detected from the polygons (cell.incident.departement)


@dataclass
class ValidatedIncident:
    """Fully validated and standardized incident representation."""

    report: ValidationReport
    gdf_steps: gpd.GeoDataFrame
    gdf_cumulative: gpd.GeoDataFrame
    t0: datetime.datetime
    ignition: dict[str, float]  # {"lon": float, "lat": float}
    ignition_defaulted: bool
    semantics: Literal["cumulative", "front"]
    step_minutes: float
    first_polygon_min: float
    duration_min: float
    n_steps: int
    data_gaps: list[str] = field(default_factory=list)


def detect_semantics(
    gdf_2154: gpd.GeoDataFrame,
    tolerance: float = 0.01,
) -> Literal["cumulative", "front"]:
    """Detect whether polygons are cumulative or front increments (FR-5).

    Tests containment of polygon k in k+1 within tolerance (default 1% area).
    If for all consecutive pairs k is nested within tolerance, returns 'cumulative'.
    Otherwise returns 'front'.
    """
    n = len(gdf_2154)
    if n <= 1:
        return "cumulative"

    for i in range(n - 1):
        g_curr = gdf_2154.geometry.iloc[i]
        g_next = gdf_2154.geometry.iloc[i + 1]

        if g_curr is None or g_curr.is_empty:
            continue
        if g_next is None or g_next.is_empty:
            return "front"

        if not g_curr.is_valid:
            g_curr = shapely.make_valid(g_curr)
        if not g_next.is_valid:
            g_next = shapely.make_valid(g_next)

        curr_area = g_curr.area
        if curr_area == 0:
            continue

        intersection_area = g_curr.intersection(g_next).area
        containment_ratio = intersection_area / curr_area

        # If more than (1 - tolerance) of polygon k is outside polygon k+1, it's not nested
        if containment_ratio < (1.0 - tolerance):
            return "front"

    return "cumulative"


def build_cumulative_gdf(
    gdf_steps_2154: gpd.GeoDataFrame,
    semantics: Literal["cumulative", "front"],
) -> gpd.GeoDataFrame:
    """Build cumulative burned area polygons (FR-5).

    If semantics is 'cumulative', each polygon is already cumulative.
    If 'front', cumulative area at step k is the unary union of steps 1..k.
    """
    if semantics == "cumulative":
        gdf_cum = gdf_steps_2154.copy()
        gdf_cum["area_ha"] = gdf_cum.geometry.area / 10000.0
        return gdf_cum

    # Front semantics: accumulate union
    cum_geoms = []
    current_union = None
    for geom in gdf_steps_2154.geometry:
        if current_union is None:
            current_union = geom
        else:
            current_union = shapely.unary_union([current_union, geom])
        cum_geoms.append(current_union)

    gdf_cum = gdf_steps_2154.copy()
    gdf_cum["geometry"] = cum_geoms
    gdf_cum["area_ha"] = gdf_cum.geometry.area / 10000.0
    return gdf_cum


def validate_incident(
    source_or_loaded: str | Path | list[Path] | LoadedIncident,
    t0: datetime.datetime | None = None,
    ignition: dict[str, float] | tuple[float, float] | Point | None = None,
    layer: str | None = None,
    crs_override: str | None = None,
    step_minutes: float | None = None,
    first_polygon_min: float = 0.0,
    duration_min: float = 720.0,
    tolerance: float = 0.01,
) -> ValidatedIncident:
    """Validate fire polygons, detect semantics, handle t0 & ignition (FR-5–FR-7)."""
    if isinstance(source_or_loaded, LoadedIncident):
        loaded = source_or_loaded
    else:
        loaded = load_polygons(
            source=source_or_loaded,
            layer=layer,
            crs_override=crs_override,
            step_minutes=step_minutes,
            first_polygon_min=first_polygon_min,
            duration_min=duration_min,
            t0=t0,
            raise_on_error=False,
        )

    errors = [ValidationItem(**e) for e in loaded.errors]
    warnings = [ValidationItem(**w) for w in loaded.warnings]

    # Validate t0 (FR-6)
    if t0 is None:
        # Default t0 to current time in Europe/Paris
        tz_paris = ZoneInfo("Europe/Paris")
        effective_t0 = datetime.datetime.now(tz_paris)
        warnings.append(ValidationItem(
            code="t0_defaulted",
            message=f"Date et heure t0 non fournies ; t0 défini par défaut à l'heure actuelle ({effective_t0.isoformat()}).",
        ))
    else:
        if t0.tzinfo is None:
            # Force timezone to Europe/Paris
            tz_paris = ZoneInfo("Europe/Paris")
            effective_t0 = t0.replace(tzinfo=tz_paris)
            warnings.append(ValidationItem(
                code="t0_timezone_assumed",
                message="Fuseau horaire de t0 absent ; Europe/Paris appliqué par défaut.",
            ))
        else:
            effective_t0 = t0

    # Validate ignition (FR-6)
    ignition_defaulted = False
    effective_ignition: dict[str, float]

    if ignition is not None:
        if isinstance(ignition, Point):
            effective_ignition = {"lon": float(ignition.x), "lat": float(ignition.y)}
        elif isinstance(ignition, (tuple, list)):
            effective_ignition = {"lon": float(ignition[0]), "lat": float(ignition[1])}
        elif isinstance(ignition, dict):
            effective_ignition = {"lon": float(ignition["lon"]), "lat": float(ignition["lat"])}
        else:
            effective_ignition = {"lon": 0.0, "lat": 0.0}
    else:
        # Default ignition to centroid of polygon 1 (FR-6)
        if len(loaded.gdf) > 0 and loaded.gdf.geometry.iloc[0] is not None and not loaded.gdf.geometry.iloc[0].is_empty:
            poly1_2154 = loaded.gdf.geometry.iloc[0]
            centroid_2154 = poly1_2154.centroid
            lon, lat = transformer_2154_to_4326.transform(centroid_2154.x, centroid_2154.y)
            effective_ignition = {"lon": round(float(lon), 6), "lat": round(float(lat), 6)}
            ignition_defaulted = True
            warnings.append(ValidationItem(
                code="ignition_defaulted",
                message=f"Point d'allumage non fourni ; défini par défaut sur le centroïde du polygone 1 (lon: {effective_ignition['lon']}, lat: {effective_ignition['lat']}).",
            ))
        else:
            effective_ignition = {"lon": 0.0, "lat": 0.0}
            ignition_defaulted = True

    # Detect semantics (FR-5)
    semantics: Literal["cumulative", "front"] = "cumulative"
    if len(loaded.gdf) > 0 and len(errors) == 0:
        semantics = detect_semantics(loaded.gdf, tolerance=tolerance)

    # Build cumulative geometries (FR-5)
    if len(loaded.gdf) > 0 and len(errors) == 0:
        gdf_cumulative = build_cumulative_gdf(loaded.gdf, semantics=semantics)
    else:
        gdf_cumulative = loaded.gdf.copy()

    # Derived time properties
    n_steps = len(loaded.gdf)
    times = loaded.gdf["time_min"].tolist() if "time_min" in loaded.gdf.columns else []
    first_min = times[0] if times else first_polygon_min
    last_min = times[-1] if times else duration_min
    derived_duration = last_min - first_min if times else duration_min
    derived_step = (derived_duration / (n_steps - 1)) if n_steps > 1 else 0.0

    report = ValidationReport(
        errors=errors,
        warnings=warnings,
        crs_in=loaded.source_crs,
        crs_inferred=loaded.crs_inferred,
        times_min=times,
        repairs=loaded.repairs,
        semantics=semantics,
        is_valid=(len(errors) == 0),
    )

    return ValidatedIncident(
        report=report,
        gdf_steps=loaded.gdf,
        gdf_cumulative=gdf_cumulative,
        t0=effective_t0,
        ignition=effective_ignition,
        ignition_defaulted=ignition_defaulted,
        semantics=semantics,
        step_minutes=round(derived_step, 4),
        first_polygon_min=round(first_min, 4),
        duration_min=round(derived_duration, 4),
        n_steps=n_steps,
        data_gaps=list(loaded.data_gaps),
    )
