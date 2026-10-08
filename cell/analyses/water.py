"""Analysis 6: Water coverage, flanking points, and uncovered gaps (F-5; FR-33).

Identifies water points within 500m of active fire flanks, and flags critical
exposed zones and sensitive sites lacking any water point within 1000m (uncovered gap).
"""

from __future__ import annotations

from typing import Any

import geopandas as gpd
import pyproj
from shapely import wkt
from shapely.geometry import Point

from cell.config import load_config
from cell.incident.spread import SpreadMetrics
from cell.situation.model import Finding, WaterAnalysis

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)
transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def analyze_water(
    water_points: gpd.GeoDataFrame,
    exposure_findings: list[Finding] | None = None,
    spread_metrics: SpreadMetrics | None = None,
) -> WaterAnalysis:
    """Analyze water coverage, near-flank drafting points, and hydraulic gaps (FR-33)."""
    cfg = load_config()
    near_flank_dist = cfg.thresholds.water.near_flank_m
    uncovered_gap_dist = cfg.thresholds.water.uncovered_gap_m

    wp_2154 = water_points
    if wp_2154.crs is None:
        wp_2154 = wp_2154.set_crs("EPSG:2154")
    elif wp_2154.crs.to_string() != "EPSG:2154":
        wp_2154 = wp_2154.to_crs("EPSG:2154")

    # 1. Water points near active flanks per hour (<= 500m)
    near_flanks: list[dict[str, Any]] = []

    if spread_metrics is not None and len(wp_2154) > 0:
        wp_sindex = wp_2154.sindex

        for h, wkt_str in spread_metrics.active_perimeter_wkt.items():
            if not wkt_str:
                continue
            try:
                flank_line = wkt.loads(wkt_str)
                flank_buf = flank_line.buffer(near_flank_dist)

                possible_wp = list(wp_sindex.intersection(flank_buf.bounds)) if wp_sindex else list(range(len(wp_2154)))
                for idx in possible_wp:
                    row = wp_2154.iloc[idx]
                    geom = row.geometry
                    dist = float(flank_line.distance(geom))
                    if dist <= near_flank_dist:
                        near_flanks.append({
                            "hour": h,
                            "water_id": str(row.get("water_id") or idx + 1),
                            "name": str(row.get("name") or "Point d'eau"),
                            "source_type": str(row.get("source_type") or "water_polygon"),
                            "distance_m": round(dist, 1),
                            "confidence": str(row.get("confidence") or "medium"),
                            "is_private": bool(row.get("is_private", False)),
                        })
            except Exception:
                continue

    # 2. Uncovered Exposed Zones (> 1000m to nearest water point)
    uncovered_findings: list[Finding] = []

    if exposure_findings:
        for exp in exposure_findings:
            # Only analyze spatial exposures
            ref = exp.geometry_ref
            if not ref.coordinates:
                continue

            lon, lat = ref.coordinates[0], ref.coordinates[1]
            x_2154, y_2154 = transformer_4326_to_2154.transform(lon, lat)
            exp_pt = Point(x_2154, y_2154)

            # Compute min distance to available water points (excluding private swimming pools if possible)
            if len(wp_2154) == 0:
                min_dist = 99999.0
            else:
                distances = wp_2154.distance(exp_pt)
                min_dist = float(distances.min())

            if min_dist > uncovered_gap_dist:
                title = (
                    f"Déficit hydraulique : aucun point d'eau à moins de {int(min_dist)}m "
                    f"de {exp.title}"
                )

                uncovered_findings.append(Finding(
                    id=f"water:gap:{exp.id}",
                    kind="water_gap",
                    severity="high" if exp.severity in ("critical", "high") else "medium",
                    eta_min=exp.eta_min,
                    title=title,
                    geometry_ref=exp.geometry_ref,
                    data_quality="OSM points d'eau et ToA",
                    details={
                        "nearest_water_distance_m": round(min_dist, 1),
                        "gap_threshold_m": uncovered_gap_dist,
                        "exposure_id": exp.id,
                    },
                ))

    uncovered_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    return WaterAnalysis(
        near_flanks=near_flanks,
        uncovered_exposed_zones=uncovered_findings,
    )
