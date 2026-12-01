"""Analysis 3: Terrain under the front - slope, aspect, thalweg/ridge crossings, and chimney effect (F-5; FR-30).

Computes slope/aspect under the active perimeter per hour, detects thalweg and ridge crossings
with ETA, and flags dangerous chimney-effect alignments with forecast wind (A-14, FR-30).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import geopandas as gpd
import pyproj
import rasterio
from shapely import wkt
from shapely.geometry import box

from cell.config import load_config
from cell.incident.spread import SpreadMetrics
from cell.incident.toa import ToAGrid
from cell.layers.weather import angular_difference_deg
from cell.situation.model import Finding, GeometryRef, TerrainAnalysis, determine_severity

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


def analyze_terrain(
    toa_grid: ToAGrid,
    spread_metrics: SpreadMetrics | None = None,
    thalwegs: gpd.GeoDataFrame | None = None,
    ridges: gpd.GeoDataFrame | None = None,
    slope_path: Path | str | None = None,
    aspect_path: Path | str | None = None,
    weather_data: dict[str, Any] | None = None,
) -> TerrainAnalysis:
    """Analyze terrain under the front, thalwegs, ridges, and chimney candidates (FR-30)."""
    cfg = load_config()
    chimney_slope_thresh = cfg.thresholds.terrain.chimney_slope_deg
    chimney_wind_align = cfg.thresholds.terrain.chimney_wind_alignment_deg
    crit_eta = cfg.thresholds.severity.critical_eta_min
    high_eta = cfg.thresholds.severity.high_eta_min
    med_eta = cfg.thresholds.severity.medium_eta_min

    burned_bounds = toa_grid.bounds
    burned_box = box(*burned_bounds)

    # 1. Front slope & aspect by hour
    slope_by_hour: list[dict[str, Any]] = []

    # If slope / aspect rasters available and spread metrics provided:
    slope_src = None
    aspect_src = None
    if slope_path and Path(slope_path).exists():
        slope_src = rasterio.open(slope_path)
    if aspect_path and Path(aspect_path).exists():
        aspect_src = rasterio.open(aspect_path)

    if spread_metrics is not None and slope_src is not None:
        for h, wkt_str in spread_metrics.active_perimeter_wkt.items():
            if not wkt_str:
                continue
            try:
                line_geom = wkt.loads(wkt_str)
                # Sample points along active perimeter
                length = line_geom.length
                if length == 0:
                    continue
                n_samples = max(5, int(length // 100.0))
                sampled_pts = [line_geom.interpolate(i / n_samples, normalized=True) for i in range(n_samples + 1)]
                coords = [(pt.x, pt.y) for pt in sampled_pts]

                slopes = [val[0] for val in slope_src.sample(coords) if val[0] >= 0]
                aspects = [val[0] for val in aspect_src.sample(coords) if val[0] >= 0] if aspect_src else []

                if slopes:
                    mean_slope = round(float(sum(slopes) / len(slopes)), 1)
                    max_slope = round(float(max(slopes)), 1)
                else:
                    mean_slope = 0.0
                    max_slope = 0.0

                mean_aspect = round(float(sum(aspects) / len(aspects)), 1) if aspects else 0.0

                slope_by_hour.append({
                    "hour": h,
                    "mean_slope_deg": mean_slope,
                    "max_slope_deg": max_slope,
                    "mean_aspect_deg": mean_aspect,
                })
            except Exception:
                continue

    if slope_src:
        slope_src.close()
    if aspect_src:
        aspect_src.close()

    # 2. Thalweg Crossings & Chimney Candidates
    thalweg_findings: list[Finding] = []
    if thalwegs is not None and len(thalwegs) > 0:
        th_2154 = thalwegs
        if th_2154.crs is None:
            th_2154 = th_2154.set_crs("EPSG:2154")
        elif th_2154.crs.to_string() != "EPSG:2154":
            th_2154 = th_2154.to_crs("EPSG:2154")

        candidate_th = th_2154[th_2154.intersects(burned_box)]

        for idx, th in candidate_th.iterrows():
            geom = th.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)

            # Check chimney candidate (steep slope + narrow valley + wind aligned)
            is_chimney = bool(th.get("chimney_candidate", False))
            axis_deg = float(th.get("axis_deg") or 0.0)
            avg_slope = float(th.get("avg_slope_deg") or 0.0)

            # Also check wind alignment at this ETA if weather data provided
            if weather_data and weather_data.get("hourly"):
                hourly = weather_data["hourly"]
                closest_w = min(hourly, key=lambda r: abs(float(r.get("t_min", 0.0)) - eta_min))
                wind_dir = float(closest_w.get("wind_dir_deg", 0.0))
                # Wind blowing from wind_dir pushes towards (wind_dir + 180) % 360
                downwind = (wind_dir + 180.0) % 360.0
                align_diff = angular_difference_deg(axis_deg, downwind)
                if avg_slope >= chimney_slope_thresh and align_diff <= chimney_wind_align:
                    is_chimney = True

            sev = determine_severity(
                eta_min=eta_min,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            # Chimney candidates are high-risk tactical hazards
            if is_chimney and sev in ("medium", "low"):
                sev = "high"
            if is_chimney and eta_min <= crit_eta:
                sev = "critical"

            if is_chimney:
                title = f"Thalweg avec effet cheminée potentiel atteint à T+{int(eta_min)}min (pente {avg_slope:.0f}°)"
            else:
                title = f"Franchissement de thalweg atteint à T+{int(eta_min)}min"

            pt_repr = geom.representative_point()
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            thalweg_findings.append(Finding(
                id=f"terrain:thalweg:{th.get('thalweg_id') or idx + 1}",
                kind="thalweg",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="linestring" if geom.geom_type in ("LineString", "MultiLineString") else "point",
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="DEM 30m analyse hydro-géomorphologique",
                details={
                    "is_chimney": is_chimney,
                    "avg_slope_deg": avg_slope,
                    "axis_deg": axis_deg,
                    "eta_min": eta_min,
                },
            ))

    thalweg_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    # 3. Ridge Crossings
    ridge_findings: list[Finding] = []
    if ridges is not None and len(ridges) > 0:
        rd_2154 = ridges
        if rd_2154.crs is None:
            rd_2154 = rd_2154.set_crs("EPSG:2154")
        elif rd_2154.crs.to_string() != "EPSG:2154":
            rd_2154 = rd_2154.to_crs("EPSG:2154")

        candidate_rd = rd_2154[rd_2154.intersects(burned_box)]

        for idx, rd in candidate_rd.iterrows():
            geom = rd.geometry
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

            title = f"Passage de crête atteint à T+{int(eta_min)}min"
            pt_repr = geom.representative_point()
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            ridge_findings.append(Finding(
                id=f"terrain:ridge:{rd.get('ridge_id') or idx + 1}",
                kind="ridge",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="linestring" if geom.geom_type in ("LineString", "MultiLineString") else "point",
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="DEM 30m analyse morphologique",
                details={
                    "eta_min": eta_min,
                },
            ))

    ridge_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    return TerrainAnalysis(
        front_slope_by_hour=slope_by_hour,
        thalweg_crossings=thalweg_findings,
        ridge_crossings=ridge_findings,
    )
