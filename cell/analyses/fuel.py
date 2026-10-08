"""Analysis 4: Fuel under the front - classes along head path and continuity breaks (F-5; FR-31).

Identifies vegetation fuel classes along the head spread path hour by hour,
and detects natural or artificial fuel breaks where continuity breaks.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import geopandas as gpd
import pyproj
import rasterio
from shapely.geometry import box

from cell.config import load_config
from cell.incident.spread import SpreadMetrics
from cell.incident.toa import ToAGrid
from cell.layers.fuel import CODE_TO_FUEL_CLASS
from cell.situation.model import Finding, FuelAnalysis, GeometryRef, determine_severity

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


def analyze_fuel(
    toa_grid: ToAGrid,
    spread_metrics: SpreadMetrics | None = None,
    fuel_path: Path | str | None = None,
    continuity_patches: gpd.GeoDataFrame | None = None,
    fuel_breaks: gpd.GeoDataFrame | None = None,
) -> FuelAnalysis:
    """Analyze fuel classes along head path and continuity breaks (FR-31)."""
    cfg = load_config()
    crit_eta = cfg.thresholds.severity.critical_eta_min
    high_eta = cfg.thresholds.severity.high_eta_min
    med_eta = cfg.thresholds.severity.medium_eta_min

    burned_bounds = toa_grid.bounds
    burned_box = box(*burned_bounds)

    # 1. Fuel classes along head path
    head_path_classes: list[dict[str, Any]] = []

    fuel_src = None
    if fuel_path and Path(fuel_path).exists():
        fuel_src = rasterio.open(fuel_path)

    if spread_metrics is not None and fuel_src is not None:
        # Determine origin point from bounds or first polygon
        cx = (burned_bounds[0] + burned_bounds[2]) / 2.0
        cy = (burned_bounds[1] + burned_bounds[3]) / 2.0

        for h, (ros, h_dir) in enumerate(zip(spread_metrics.head_ros_m_min, spread_metrics.head_dir_deg, strict=False), start=1):
            # Distance traveled in hour h
            dist_m = ros * 60.0
            rad = math.radians(h_dir)
            # dx = dist * sin(bearing), dy = dist * cos(bearing)
            px = cx + (dist_m * math.sin(rad))
            py = cy + (dist_m * math.cos(rad))

            try:
                sample_vals = list(fuel_src.sample([(px, py)]))
                code = int(sample_vals[0][0]) if sample_vals else 0
                class_name = CODE_TO_FUEL_CLASS.get(code, "other_unclassified")
            except Exception:
                code = 0
                class_name = "other_unclassified"

            head_path_classes.append({
                "hour": h,
                "head_dir_deg": h_dir,
                "head_ros_m_min": ros,
                "fuel_code": code,
                "fuel_class": class_name,
            })

    if fuel_src:
        fuel_src.close()

    # 2. Continuity breaks / Fuel breaks (FR-31)
    continuity_breaks_findings: list[Finding] = []

    # If explicit fuel break polygons or gaps provided:
    if fuel_breaks is not None and len(fuel_breaks) > 0:
        fb_2154 = fuel_breaks
        if fb_2154.crs is None:
            fb_2154 = fb_2154.set_crs("EPSG:2154")
        elif fb_2154.crs.to_string() != "EPSG:2154":
            fb_2154 = fb_2154.to_crs("EPSG:2154")

        candidate_fb = fb_2154[fb_2154.intersects(burned_box)]

        for idx, fb in candidate_fb.iterrows():
            geom = fb.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)
            sev = determine_severity(
                eta_min=eta_min,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            fb_name = str(fb.get("name") or "Coupure de combustible")
            title = f"{fb_name} (barrière naturelle) atteinte à T+{int(eta_min)}min"

            pt_repr = geom.representative_point()
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            continuity_breaks_findings.append(Finding(
                id=f"fuel:break:{fb.get('break_id') or idx + 1}",
                kind="fuel_break",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="polygon" if geom.geom_type in ("Polygon", "MultiPolygon") else "point",
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="Continuité végétale (garrigue/forêt)",
                details={
                    "name": fb_name,
                    "eta_min": eta_min,
                },
            ))

    continuity_breaks_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    return FuelAnalysis(
        head_path_classes=head_path_classes,
        continuity_breaks=continuity_breaks_findings,
    )
