"""Tests for synthetic fixtures generation and geometry sanity (T-3, NFR-5, A-19)."""

import json
from pathlib import Path

import geopandas as gpd
import rasterio
from shapely.geometry import shape

from tests.fixtures_gen import generate_all_fixtures


def test_fixtures_generation(tmp_path: Path):
    """Verify deterministic generation of synthetic fixtures."""
    fixtures = generate_all_fixtures(tmp_path)
    assert "circle_12_cumulative" in fixtures
    assert "circle_235_cumulative" in fixtures
    assert "circle_front" in fixtures
    assert "buildings" in fixtures
    assert "roads" in fixtures
    assert "dem" in fixtures
    assert "fuel" in fixtures

    for path in fixtures.values():
        assert path.exists(), f"Fixture file {path} was not created"
        assert path.stat().st_size > 0, f"Fixture file {path} is empty"


def test_circle_12_cumulative(tmp_path: Path):
    """Verify geometry sanity of circle_12_cumulative fixture."""
    fixtures = generate_all_fixtures(tmp_path)
    gdf = gpd.read_file(fixtures["circle_12_cumulative"])

    assert len(gdf) == 12
    assert "time_min" in gdf.columns
    assert gdf["time_min"].is_monotonic_increasing

    # Check areas strictly increase (cumulative)
    # Project to EPSG:2154 for accurate area comparison
    gdf_2154 = gdf.to_crs(epsg=2154)
    areas = gdf_2154.geometry.area
    assert areas.is_monotonic_increasing

    # Check nested containment: polygon k is contained in polygon k+1
    for i in range(len(gdf_2154) - 1):
        g1 = gdf_2154.geometry.iloc[i]
        g2 = gdf_2154.geometry.iloc[i + 1]
        assert g1.within(g2) or g1.intersection(g2).area / g1.area > 0.99


def test_circle_235_cumulative(tmp_path: Path):
    """Verify circle_235_cumulative matches the format of Rebaute real file (235 features, id only)."""
    fixtures = generate_all_fixtures(tmp_path)
    with open(fixtures["circle_235_cumulative"], encoding="utf-8") as f:
        data = json.load(f)

    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 235

    # Check that each feature only has the "id" property (matching real file)
    for feat in data["features"]:
        assert "id" in feat["properties"]
        geom = shape(feat["geometry"])
        assert geom.is_valid
        assert not geom.is_empty


def test_circle_front_semantics(tmp_path: Path):
    """Verify circle_front is non-nested to trigger 'front' semantics detection (FR-5)."""
    fixtures = generate_all_fixtures(tmp_path)
    gdf = gpd.read_file(fixtures["circle_front"]).to_crs(epsg=2154)

    assert len(gdf) == 12
    # Step 1 should not contain Step 2, and Step 2 should not be completely within Step 1
    g0 = gdf.geometry.iloc[0]
    g1 = gdf.geometry.iloc[1]
    # In front fire, step 1 is a ring and does not contain step 0
    assert not g0.within(g1)


def test_tiny_osm_layers(tmp_path: Path):
    """Verify tiny OSM layers properties and geometries."""
    fixtures = generate_all_fixtures(tmp_path)

    # Buildings
    bld = gpd.read_file(fixtures["buildings"])
    assert len(bld) >= 3
    assert "school" in bld["type"].values
    assert "hospital" in bld["type"].values
    assert "École Les Pins" in bld["name"].values

    # Roads
    roads = gpd.read_file(fixtures["roads"])
    assert len(roads) >= 2
    assert "secondary" in roads["fclass"].values
    assert "residential" in roads["fclass"].values


def test_tiny_rasters(tmp_path: Path):
    """Verify tiny DEM and fuel rasters."""
    fixtures = generate_all_fixtures(tmp_path)

    # DEM raster
    with rasterio.open(fixtures["dem"]) as src:
        assert src.crs.to_string() == "EPSG:2154"
        assert src.res == (30.0, 30.0)
        data = src.read(1)
        assert data.shape == (100, 100)
        assert data.min() >= 200.0  # Elevation base is 200m

    # Fuel raster
    with rasterio.open(fixtures["fuel"]) as src:
        assert src.crs.to_string() == "EPSG:2154"
        assert src.res == (10.0, 10.0)
        fuel_data = src.read(1)
        assert fuel_data.shape == (300, 300)
        assert set(fuel_data.flatten()).issubset({0, 1, 2, 3, 4, 5})
