"""Tests for Terrain and Fuel analyses under the front (T-20; FR-30, FR-31)."""

from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, box

from cell.analyses.fuel import analyze_fuel
from cell.analyses.terrain import analyze_terrain
from cell.incident.toa import compute_toa
from cell.incident.validate import validate_incident
from tests.fixtures_gen import ORIGIN_X, ORIGIN_Y, generate_circle_fires


def test_terrain_analysis_thalweg_crossing(tmp_path: Path) -> None:
    """Test thalweg crossing detection and ETA calculation (T-20; FR-30)."""
    # Circle fire (100 m/min)
    fix_paths = generate_circle_fires(tmp_path)
    validated = validate_incident(fix_paths["circle_12_cumulative"])
    toa_grid = compute_toa(validated, resolution_m=50.0)

    # Thalweg line at x = ORIGIN_X + 3500m (closest distance = 3500m -> ETA 35 min)
    thalweg_line = LineString([
        (ORIGIN_X + 3500.0, ORIGIN_Y - 2000.0),
        (ORIGIN_X + 3500.0, ORIGIN_Y + 2000.0),
    ])

    thalwegs_gdf = gpd.GeoDataFrame(
        {
            "thalweg_id": ["th_1"],
            "chimney_candidate": [True],
            "avg_slope_deg": [28.0],
            "axis_deg": [90.0],
            "geometry": [thalweg_line],
        },
        crs="EPSG:2154",
    )

    t_res = analyze_terrain(
        toa_grid=toa_grid,
        thalwegs=thalwegs_gdf,
    )

    assert len(t_res.thalweg_crossings) == 1
    crossing = t_res.thalweg_crossings[0]
    assert crossing.kind == "thalweg"
    assert 33.0 <= crossing.eta_min <= 37.0
    assert crossing.severity == "critical"  # Chimney candidate <= 60 min -> critical
    assert "effet cheminée" in crossing.title


def test_fuel_analysis_break_finding(tmp_path: Path) -> None:
    """Test natural fuel break barrier detection (T-20; FR-31)."""
    fix_paths = generate_circle_fires(tmp_path)
    validated = validate_incident(fix_paths["circle_12_cumulative"])
    toa_grid = compute_toa(validated, resolution_m=50.0)

    # Fuel break at distance 2000m -> ETA 20 min
    fb_poly = box(ORIGIN_X + 1950.0, ORIGIN_Y - 500.0, ORIGIN_X + 2050.0, ORIGIN_Y + 500.0)
    fb_gdf = gpd.GeoDataFrame(
        {
            "break_id": ["fb_1"],
            "name": "Barrière rocheuse",
            "geometry": [fb_poly],
        },
        crs="EPSG:2154",
    )

    f_res = analyze_fuel(
        toa_grid=toa_grid,
        fuel_breaks=fb_gdf,
    )

    assert len(f_res.continuity_breaks) == 1
    fb_f = f_res.continuity_breaks[0]
    assert fb_f.kind == "fuel_break"
    assert 18.0 <= fb_f.eta_min <= 22.0
    assert "Barrière rocheuse" in fb_f.title
