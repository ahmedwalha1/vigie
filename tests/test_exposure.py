"""Tests for Exposure analysis (T-18; FR-28, A-4, A-6)."""

from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from cell.analyses.exposure import analyze_exposure
from cell.incident.toa import compute_toa
from cell.incident.validate import validate_incident
from tests.fixtures_gen import ORIGIN_X, ORIGIN_Y, generate_circle_fires


def test_exposure_school_evacuation_window(tmp_path: Path) -> None:
    """Test school reached at 40 min with 45 min evac time -> critical, window -5 min (T-18; FR-28)."""
    # 1. Generate circle fire fixture (r = 100 m/min * t)
    fix_paths = generate_circle_fires(tmp_path)
    validated = validate_incident(fix_paths["circle_12_cumulative"])
    toa_grid = compute_toa(validated, resolution_m=50.0)

    # 2. School at x = ORIGIN_X + 4000m (reached at 40 min)
    school_geom = box(ORIGIN_X + 3950, ORIGIN_Y - 50, ORIGIN_X + 4050, ORIGIN_Y + 50)
    sites_gdf = gpd.GeoDataFrame(
        {
            "osm_id": ["school_1"],
            "name": ["École Les Pins"],
            "site_kind": ["school"],
            "evac_time_min": [45.0],
            "geometry": [school_geom],
        },
        crs="EPSG:2154",
    )

    # 3. WUI zone at x = ORIGIN_X + 2500m (reached at 25 min)
    wui_geom = box(ORIGIN_X + 2450, ORIGIN_Y - 50, ORIGIN_X + 2550, ORIGIN_Y + 50)
    wui_gdf = gpd.GeoDataFrame(
        {
            "wui_id": ["wui_1"],
            "zone_type": ["inner"],
            "building_count": [5],
            "area_ha": [2.5],
            "geometry": [wui_geom],
        },
        crs="EPSG:2154",
    )

    findings = analyze_exposure(
        toa_grid=toa_grid,
        sensitive_sites=sites_gdf,
        wui_zones=wui_gdf,
    )

    assert len(findings) == 2

    # Verify school finding
    school_f = next(f for f in findings if f.id == "exp:site:school_1")
    assert school_f.kind == "exposure"
    assert school_f.severity == "critical"
    # Reached at ~40 min
    assert 38.0 <= school_f.eta_min <= 42.0
    # Evacuation window = ETA - 45 min = ~ -5 min
    assert school_f.evac_window_min <= 0.0
    assert -7.0 <= school_f.evac_window_min <= -3.0

    # Verify WUI finding
    wui_f = next(f for f in findings if f.id == "exp:wui:wui_1")
    assert wui_f.kind == "exposure"
    assert wui_f.severity == "critical"  # ETA 25 min <= 60 min -> critical
    assert 23.0 <= wui_f.eta_min <= 27.0
