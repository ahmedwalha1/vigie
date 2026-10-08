"""Tests for Hazards analysis (T-23; FR-34)."""

from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, Point

from cell.analyses.hazards import analyze_hazards
from cell.incident.toa import compute_toa
from cell.incident.validate import validate_incident
from tests.fixtures_gen import ORIGIN_X, ORIGIN_Y, generate_circle_fires


def test_hazards_power_line_crossing_eta(tmp_path: Path) -> None:
    """Test power line crossing ETA calculation and safety notes (T-23; FR-34)."""
    # Circle fire (100 m/min)
    fix_paths = generate_circle_fires(tmp_path)
    validated = validate_incident(fix_paths["circle_12_cumulative"])
    toa_grid = compute_toa(validated, resolution_m=50.0)

    # 1. Power line N-S at x0 + 5000m (closest distance = 5000m -> ETA 50 min)
    power_geom = LineString([
        (ORIGIN_X + 5000.0, ORIGIN_Y - 5000.0),
        (ORIGIN_X + 5000.0, ORIGIN_Y + 5000.0),
    ])

    power_gdf = gpd.GeoDataFrame(
        {
            "osm_id": ["power_1"],
            "name": ["Ligne 63kV"],
            "voltage": ["63000"],
            "geometry": [power_geom],
        },
        crs="EPSG:2154",
    )

    # 2. Gas pipeline at x0 + 7000m -> ETA 70 min
    gas_geom = LineString([
        (ORIGIN_X + 7000.0, ORIGIN_Y - 3000.0),
        (ORIGIN_X + 7000.0, ORIGIN_Y + 3000.0),
    ])
    gas_gdf = gpd.GeoDataFrame(
        {
            "osm_id": ["gas_1"],
            "name": ["Gazoduc Corbières"],
            "geometry": [gas_geom],
        },
        crs="EPSG:2154",
    )

    # 3. Fuel station at x0 + 2000m, y0 + 1000m -> dist = sqrt(2000^2 + 1000^2) ~ 2236m -> ETA ~ 22.4 min
    fs_pt = Point(ORIGIN_X + 2000.0, ORIGIN_Y + 1000.0)
    fs_gdf = gpd.GeoDataFrame(
        {
            "osm_id": ["fs_1"],
            "name": ["Station TotalEnergies"],
            "geometry": [fs_pt],
        },
        crs="EPSG:2154",
    )

    findings = analyze_hazards(
        toa_grid=toa_grid,
        power_lines=power_gdf,
        gas_infrastructure=gas_gdf,
        fuel_stations=fs_gdf,
    )

    assert len(findings) == 3

    # Check power line finding
    pw_f = next(f for f in findings if f.id == "hazard:power:power_1")
    assert pw_f.kind == "hazard"
    # Expected ETA: 50 min +/- 2 min
    assert 48.0 <= pw_f.eta_min <= 52.0
    assert pw_f.severity == "critical"  # <= 60 min -> critical
    assert "arc électrique" in pw_f.details["safety_note"]

    # Check fuel station finding
    fs_f = next(f for f in findings if f.id == "hazard:fuel_station:fs_1")
    assert 21.0 <= fs_f.eta_min <= 24.0
    assert fs_f.severity == "critical"
    assert "BLEVE" in fs_f.details["safety_note"]
