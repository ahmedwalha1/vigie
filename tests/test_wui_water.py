"""Tests for WUI polygons and OSMWaterPointProvider (T-13; FR-18, FR-19, A-7)."""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString, Point, Polygon, box

from cell.layers.water import OSMWaterPointProvider
from cell.layers.wui import (
    build_wui_cache,
    classify_wui_buildings,
    derive_wui_polygons,
)


def test_wui_derivation_and_buffering() -> None:
    """Test WUI classification and polygon derivation on synthetic buildings and fuel."""
    # Building 1: at x=100, y=100, size 10x10 (bounds 95..105)
    bldg1 = box(95, 95, 105, 105)
    # Shrub patch 1: at x=135..160, y=95..105 -> distance = 30m <= 50m (inner WUI)
    fuel1 = box(135, 95, 160, 105)

    # Building 2: at x=300, y=300, size 10x10 (bounds 295..305)
    bldg2 = box(295, 295, 305, 305)
    # Shrub patch 2: at x=375..400, y=295..305 -> distance = 70m <= 100m (outer WUI)
    fuel2 = box(375, 295, 400, 305)

    # Building 3: at x=1000, y=1000 -> distance > 100m (no WUI)
    bldg3 = box(995, 995, 1005, 1005)

    gdf_bldg = gpd.GeoDataFrame(
        {
            "osm_id": ["b1", "b2", "b3"],
            "name": ["House Near Shrub", "House 70m Shrub", "Isolated House"],
            "geometry": [bldg1, bldg2, bldg3],
        },
        crs="EPSG:2154",
    )

    gdf_fuel = gpd.GeoDataFrame(
        {
            "patch_id": [1, 2],
            "fuel_class": ["shrub_garrigue", "shrub_garrigue"],
            "geometry": [fuel1, fuel2],
        },
        crs="EPSG:2154",
    )

    # 1. Classification
    classified = classify_wui_buildings(
        buildings=gdf_bldg,
        fuel_patches=gdf_fuel,
        buffer_inner_m=50.0,
        buffer_outer_m=100.0,
    )

    row1 = classified[classified["osm_id"] == "b1"].iloc[0]
    row2 = classified[classified["osm_id"] == "b2"].iloc[0]
    row3 = classified[classified["osm_id"] == "b3"].iloc[0]

    assert row1.wui_status == "inner"
    assert row1.fuel_distance_m == pytest.approx(30.0, abs=1.0)

    assert row2.wui_status == "outer"
    assert row2.fuel_distance_m == pytest.approx(70.0, abs=1.0)

    assert row3.wui_status == "none"

    # 2. Polygon derivation
    wui_polys = derive_wui_polygons(
        buildings=gdf_bldg,
        fuel_patches=gdf_fuel,
        buffer_inner_m=50.0,
        buffer_outer_m=100.0,
    )

    assert len(wui_polys) >= 2
    inner_zones = wui_polys[wui_polys["zone_type"] == "inner"]
    outer_zones = wui_polys[wui_polys["zone_type"] == "outer"]

    assert len(inner_zones) == 1
    assert inner_zones.iloc[0]["buffer_m"] == 50.0
    assert inner_zones.iloc[0]["building_count"] == 1
    assert inner_zones.iloc[0].geometry.contains(bldg1)

    assert len(outer_zones) >= 1
    assert outer_zones.iloc[0]["buffer_m"] == 100.0


def test_water_point_provider() -> None:
    """Test water point classifications, and geometries."""
    # Water polygon (Lake)
    lake = Polygon([(1000, 1000), (1200, 1000), (1200, 1200), (1000, 1200)])
    # Waterway (River line)
    river = LineString([(2000, 1000), (2000, 2000)])
    # Swimming pool private (Point)
    pool_pt = Point(500, 500)

    raw_water = gpd.GeoDataFrame(
        {
            "osm_id": ["lake_1", "river_1", "pool_1"],
            "name": ["Lac de Test", "Rivière Sauvage", None],
            "fclass": ["water", "river", "swimming_pool"],
            "access": [None, None, "private"],
            "amenity": [None, None, "swimming_pool"],
            "geometry": [lake, river, pool_pt],
        },
        crs="EPSG:2154",
    )

    provider = OSMWaterPointProvider(water_source=raw_water)

    pts = provider.get_water_points()
    assert len(pts) == 3
    assert all(geom.geom_type == "Point" for geom in pts.geometry)

    lake_pt = pts[pts["water_id"] == "lake_1"].iloc[0]
    assert lake_pt["source_type"] == "water_polygon"
    assert lake_pt["confidence"] == "high"
    assert not lake_pt["is_private"]
    assert lake.contains(lake_pt.geometry)

    river_pt = pts[pts["water_id"] == "river_1"].iloc[0]
    assert river_pt["source_type"] == "waterway"
    assert river_pt["confidence"] == "medium"
    assert not river_pt["is_private"]

    pool_row = pts[pts["water_id"] == "pool_1"].iloc[0]
    assert pool_row["source_type"] == "swimming_pool"
    assert pool_row["confidence"] == "low"
    assert pool_row["is_private"]

    # Test bounding box query
    sub_pts = provider.get_water_points(bbox=(900, 900, 1300, 1300))
    assert len(sub_pts) == 1
    assert sub_pts.iloc[0]["water_id"] == "lake_1"


def test_wui_cache_idempotence(tmp_path: Path) -> None:
    """Test WUI cache generation and manifest recording."""
    dept_dir = tmp_path / "11"
    osm_dir = dept_dir / "osm"
    fuel_dir = dept_dir / "fuel"
    osm_dir.mkdir(parents=True)
    fuel_dir.mkdir(parents=True)

    bldg = box(100, 100, 110, 110)
    fuel = box(120, 100, 150, 110)

    gpd.GeoDataFrame({"osm_id": ["b1"], "geometry": [bldg]}, crs="EPSG:2154").to_file(
        osm_dir / "buildings.gpkg", layer="buildings", driver="GPKG"
    )
    gpd.GeoDataFrame({"patch_id": [1], "geometry": [fuel]}, crs="EPSG:2154").to_file(
        fuel_dir / "continuity.gpkg", layer="continuity", driver="GPKG"
    )

    wui_file = build_wui_cache(dept_code="11", cache_dir=tmp_path)
    assert wui_file.exists()

    # Second run should skip
    wui_file_2 = build_wui_cache(dept_code="11", cache_dir=tmp_path)
    assert wui_file_2 == wui_file


def test_wui_rebuilds_when_another_layer_already_has_the_new_hash(tmp_path: Path, monkeypatch) -> None:
    """Each layer keeps its own config hash: after a threshold change, osm rebuilding first must not hide a stale WUI."""
    import json

    import cell.layers.wui as wui

    test_wui_cache_idempotence(tmp_path)
    manifest_path = tmp_path / "11" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["config_hash"] = "new"  # what the old shared hash looked like after osm rebuilt
    manifest["osm"] = {"config_hash": "new"}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    monkeypatch.setattr(wui, "compute_config_hash", lambda _cfg: "new")
    build_wui_cache(dept_code="11", cache_dir=tmp_path)

    rebuilt = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert rebuilt["wui"]["config_hash"] == "new"
    assert rebuilt["osm"] == {"config_hash": "new"}  # other layers' entries are kept
    assert "config_hash" not in rebuilt
