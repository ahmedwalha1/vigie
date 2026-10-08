"""Tests for road network graph, truck-usability, dead ends, and single-access zones (T-12; FR-17)."""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString, Point

from cell.layers.roadgraph import (
    build_road_graph,
    build_road_graph_cache,
    detect_dead_ends,
    detect_single_access_zones,
    filter_truck_usable_roads,
)


@pytest.fixture
def synthetic_roads_and_buildings():
    """Create test road network with a through-road, a dead end, a bridge, and an unusable track."""
    # Node 0 (653000, 6240000) -> Node 1 (653000, 6251000) (Through road, secondary)
    # Node 1 -> Node 2 (652000, 6251000) (Dead end impasse, residential)
    # Node 1 -> Node 3 (654000, 6251000) (Bridge, bridge='T') -> Node 4 (655000, 6251000)
    # Unusable track: Node 0 -> Node 5 (track_grade4)
    roads = [
        {
            "osm_id": "r1",
            "fclass": "secondary",
            "name": "D123",
            "bridge": "F",
            "geometry": LineString([(653000, 6240000), (653000, 6251000)]),
        },
        {
            "osm_id": "r2",
            "fclass": "residential",
            "name": "Impasse des Cèdres",
            "bridge": "F",
            "geometry": LineString([(653000, 6251000), (652000, 6251000)]),
        },
        {
            "osm_id": "r3",
            "fclass": "tertiary",
            "name": "Pont du Moulin",
            "bridge": "T",
            "geometry": LineString([(653000, 6251000), (654000, 6251000)]),
        },
        {
            "osm_id": "r4",
            "fclass": "residential",
            "name": "Rue du Moulin",
            "bridge": "F",
            "geometry": LineString([(654000, 6251000), (655000, 6251000)]),
        },
        {
            "osm_id": "r5_unusable",
            "fclass": "track_grade4",
            "name": "Sentier pédestre",
            "bridge": "F",
            "geometry": LineString([(653000, 6240000), (653500, 6240000)]),
        },
    ]
    gdf_roads = gpd.GeoDataFrame(roads, crs="EPSG:2154")

    # Buildings at dead end (Node 2) and beyond bridge (Node 4)
    buildings = [
        {"osm_id": "b1", "type": "residential", "name": "Maison 1", "geometry": Point(652010, 6251010)},
        {"osm_id": "b2", "type": "residential", "name": "Maison Moulin", "geometry": Point(655010, 6251010)},
    ]
    gdf_buildings = gpd.GeoDataFrame(buildings, crs="EPSG:2154")

    return gdf_roads, gdf_buildings


def test_truck_usability_filtering(synthetic_roads_and_buildings):
    """Verify unusable track_grade4 is excluded while secondary/residential are kept (A-5, FR-17)."""
    gdf_roads, _ = synthetic_roads_and_buildings

    usable, excluded = filter_truck_usable_roads(gdf_roads)

    assert len(usable) == 4
    assert len(excluded) == 1
    assert excluded.iloc[0]["fclass"] == "track_grade4"
    assert "track_grade4" not in set(usable["fclass"])


def test_dead_end_and_bridge_detection(synthetic_roads_and_buildings):
    """Verify detection of dead end and bridge-isolated single-access zone (T-12 Done When)."""
    gdf_roads, gdf_buildings = synthetic_roads_and_buildings

    usable, _ = filter_truck_usable_roads(gdf_roads)
    graph, edges_gdf = build_road_graph(usable)

    # 1. Dead end detection
    dead_ends = detect_dead_ends(graph, edges_gdf, gdf_buildings=gdf_buildings)
    assert len(dead_ends) >= 1

    # Impasse des Cèdres detected with building
    cedres_de = dead_ends[dead_ends["name"] == "Impasse des Cèdres"]
    assert len(cedres_de) == 1
    assert cedres_de.iloc[0]["buildings_count"] >= 1

    # 2. Bridge & Single-Access Zone detection
    single_access = detect_single_access_zones(graph, edges_gdf, gdf_buildings=gdf_buildings)
    assert len(single_access) >= 1

    # Pont du Moulin detected as cut edge / bridge isolating Rue du Moulin and Maison Moulin
    moulin_zone = single_access[single_access["bridge_name"] == "Pont du Moulin"]
    assert len(moulin_zone) == 1
    assert moulin_zone.iloc[0]["buildings_count"] >= 1


def test_road_graph_cache_idempotence(tmp_path: Path, synthetic_roads_and_buildings):
    """Verify graph pickle caching and skip on second run (FR-20)."""
    gdf_roads, gdf_buildings = synthetic_roads_and_buildings
    cache_dir = tmp_path / "cache"

    res1 = build_road_graph_cache("99", gdf_roads, gdf_buildings, cache_dir=cache_dir)
    assert res1["skipped"] is False
    assert res1["roads_pkl"].exists()
    assert res1["dead_ends"].exists()
    assert res1["single_access"].exists()

    # Second run skips
    res2 = build_road_graph_cache("99", gdf_roads, gdf_buildings, cache_dir=cache_dir)
    assert res2["skipped"] is True
