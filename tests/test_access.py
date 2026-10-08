"""Tests for Access analysis: roads cut, dead ends, and single-access zones (T-19; FR-29)."""

from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, Point, box

from cell.analyses.access import analyze_access
from cell.incident.toa import compute_toa
from cell.incident.validate import validate_incident
from tests.fixtures_gen import ORIGIN_X, ORIGIN_Y, generate_circle_fires


def test_access_roads_cut_and_single_access(tmp_path: Path) -> None:
    """Test road cut at known ETA (30 min for road at 3 km) and single-access zone detection (T-19; FR-29)."""
    # 1. Circle fire (100 m/min)
    fix_paths = generate_circle_fires(tmp_path)
    validated = validate_incident(fix_paths["circle_12_cumulative"])
    toa_grid = compute_toa(validated, resolution_m=50.0)

    # 2. Road crossing N-S at x0 + 3000m -> closest distance = 3000m -> cut at 30 min
    road_geom = LineString([
        (ORIGIN_X + 3000.0, ORIGIN_Y - 5000.0),
        (ORIGIN_X + 3000.0, ORIGIN_Y + 5000.0),
    ])

    edges_gdf = gpd.GeoDataFrame(
        {
            "edge_id": [1],
            "osm_id": ["way_main"],
            "fclass": ["secondary"],
            "name": ["D123"],
            "geometry": [road_geom],
        },
        crs="EPSG:2154",
    )

    # 3. Dead end at x0 + 3000m, y0 + 1000m
    dead_end_pt = Point(ORIGIN_X + 3000.0, ORIGIN_Y + 1000.0)
    dead_ends_gdf = gpd.GeoDataFrame(
        {
            "dead_end_id": ["de_1"],
            "edge_id": [1],
            "name": ["Impasse des Cèdres"],
            "buildings_count": [4],
            "geometry": [dead_end_pt],
        },
        crs="EPSG:2154",
    )

    # 4. Single access zone isolated by bridge edge 1
    zone_poly = box(ORIGIN_X + 2800.0, ORIGIN_Y + 800.0, ORIGIN_X + 3200.0, ORIGIN_Y + 1200.0)
    single_access_gdf = gpd.GeoDataFrame(
        {
            "zone_id": ["saz_1"],
            "bridge_edge_id": [1],
            "bridge_name": ["Pont du Moulin"],
            "buildings_count": [12],
            "geometry": [zone_poly],
        },
        crs="EPSG:2154",
    )

    analysis = analyze_access(
        toa_grid=toa_grid,
        edges_gdf=edges_gdf,
        dead_ends=dead_ends_gdf,
        single_access_zones=single_access_gdf,
    )

    # 1. Road cut
    assert len(analysis.roads_cut) == 1
    rc = analysis.roads_cut[0]
    assert rc.kind == "road_cut"
    # Expected ETA: 30 min +/- 2 min
    assert 28.0 <= rc.eta_min <= 32.0
    assert rc.severity == "critical"  # <= 60 min -> critical

    # 2. Dead end affected
    assert len(analysis.dead_ends_affected) == 1
    de = analysis.dead_ends_affected[0]
    assert de.kind == "dead_end"
    assert "Impasse des Cèdres" in de.title
    assert 28.0 <= de.eta_min <= 35.0

    # 3. Single access zone
    assert len(analysis.single_access_zones) == 1
    saz = analysis.single_access_zones[0]
    assert saz.kind == "single_access"
    assert saz.details["cut_before_horizon"] is True
    assert saz.severity in ("critical", "high")
