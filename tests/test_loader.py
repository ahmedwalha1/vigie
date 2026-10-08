"""Tests for incident polygon loader (T-4; FR-1–FR-4)."""

import zipfile
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import Polygon

from cell.incident.loader import IncidentLoadingError, load_polygons


def test_load_geojson_with_time_attribute():
    """Verify loading GeoJSON with existing time_min attribute (FR-1, FR-2)."""
    p = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    loaded = load_polygons(p)

    assert loaded.is_valid
    assert len(loaded.gdf) == 12
    assert loaded.gdf.crs.to_string() == "EPSG:2154"
    assert "time_min" in loaded.gdf.columns
    assert loaded.gdf["time_min"].iloc[0] == 10.0
    assert loaded.gdf["time_min"].iloc[-1] == 720.0


def test_load_gpkg(tmp_path: Path):
    """Verify loading GeoPackage format (FR-1)."""
    p_json = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    gdf_in = gpd.read_file(p_json)
    gpkg_path = tmp_path / "test_fire.gpkg"
    gdf_in.to_file(gpkg_path, layer="fire_steps", driver="GPKG")

    loaded = load_polygons(gpkg_path, layer="fire_steps")
    assert loaded.is_valid
    assert len(loaded.gdf) == 12
    assert loaded.gdf.crs.to_string() == "EPSG:2154"


def test_load_zipped_shapefile(tmp_path: Path):
    """Verify loading zipped shapefile format with zip-slip safety (FR-1)."""
    p_json = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    gdf_in = gpd.read_file(p_json)

    # Save to shapefile
    shp_dir = tmp_path / "shp"
    shp_dir.mkdir()
    shp_path = shp_dir / "fire.shp"
    gdf_in.to_file(shp_path)

    # Zip the shapefile components
    zip_path = tmp_path / "fire_shp.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for ext in [".shp", ".shx", ".dbf", ".prj"]:
            f = shp_dir / f"fire{ext}"
            if f.exists():
                zf.write(f, arcname=f"fire{ext}")

    loaded = load_polygons(zip_path)
    assert loaded.is_valid
    assert len(loaded.gdf) == 12
    assert loaded.gdf.crs.to_string() == "EPSG:2154"


def test_time_assignment_default_duration():
    """Verify time assignment when only 'id' attribute exists (circle_235; FR-2, A-2)."""
    p = Path("fixtures/synthetic/fires/circle_235_cumulative.geojson")
    loaded = load_polygons(p, duration_min=720.0)

    assert loaded.is_valid
    assert len(loaded.gdf) == 235
    assert loaded.gdf["time_min"].iloc[0] == 0.0
    assert loaded.gdf["time_min"].iloc[-1] == 720.0
    # Step interval is approx 720 / 234 ~ 3.0769
    step_diff = loaded.gdf["time_min"].iloc[1] - loaded.gdf["time_min"].iloc[0]
    assert 3.0 < step_diff < 3.1
    # Check data_gaps flagged
    assert len(loaded.data_gaps) == 1
    assert "Temps par polygone déduit par défaut" in loaded.data_gaps[0]


def test_time_assignment_step_minutes():
    """Verify user-provided step_minutes and first_polygon_min (FR-2)."""
    p = Path("fixtures/synthetic/fires/circle_235_cumulative.geojson")
    loaded = load_polygons(p, step_minutes=5.0, first_polygon_min=10.0)

    assert loaded.is_valid
    assert loaded.gdf["time_min"].iloc[0] == 10.0
    assert loaded.gdf["time_min"].iloc[1] == 15.0
    assert loaded.gdf["time_min"].iloc[2] == 20.0


def test_duplicate_times_blocking_error(tmp_path: Path):
    """Verify duplicate times raise a blocking error (FR-2)."""
    poly = Polygon([(2.6, 43.0), (2.7, 43.0), (2.7, 43.1), (2.6, 43.1)])
    gdf = gpd.GeoDataFrame({
        "time_min": [0.0, 10.0, 10.0, 20.0],
        "geometry": [poly, poly, poly, poly],
    }, crs="EPSG:4326")
    file_path = tmp_path / "dup.geojson"
    gdf.to_file(file_path, driver="GeoJSON")

    with pytest.raises(IncidentLoadingError) as exc_info:
        load_polygons(file_path)
    assert any(e["code"] == "duplicate_times" for e in exc_info.value.errors)


def test_out_of_order_times_blocking_error(tmp_path: Path):
    """Verify out-of-order times raise a blocking error (FR-2)."""
    poly = Polygon([(2.6, 43.0), (2.7, 43.0), (2.7, 43.1), (2.6, 43.1)])
    gdf = gpd.GeoDataFrame({
        "time_min": [0.0, 30.0, 20.0, 40.0],
        "geometry": [poly, poly, poly, poly],
    }, crs="EPSG:4326")
    file_path = tmp_path / "order.geojson"
    gdf.to_file(file_path, driver="GeoJSON")

    with pytest.raises(IncidentLoadingError) as exc_info:
        load_polygons(file_path)
    assert any(e["code"] == "out_of_order_times" for e in exc_info.value.errors)


def test_missing_crs_inference_and_override(tmp_path: Path):
    """Verify missing CRS handling: auto-inference from France bounds and explicit override (FR-3)."""
    # Shapefile without .prj has raw_gdf.crs is None
    poly_wgs84 = Polygon([(2.6, 43.0), (2.7, 43.0), (2.7, 43.1), (2.6, 43.1)])
    gdf = gpd.GeoDataFrame({"geometry": [poly_wgs84]})
    shp_path = tmp_path / "nocrs.shp"
    gdf.to_file(shp_path)

    # Load with auto-inference
    loaded = load_polygons(shp_path)
    assert loaded.is_valid
    assert loaded.crs_inferred
    assert any(w["code"] == "inferred_crs" for w in loaded.warnings)
    assert loaded.gdf.crs.to_string() == "EPSG:2154"

    # Load with explicit override
    loaded_override = load_polygons(shp_path, crs_override="EPSG:4326")
    assert loaded_override.is_valid
    assert not loaded_override.crs_inferred
    assert loaded_override.source_crs == "EPSG:4326"

    # Out-of-bounds missing CRS cannot be inferred and raises blocking error
    poly_unknown = Polygon([(5000000.0, 1000000.0), (5000100.0, 1000000.0), (5000100.0, 1000100.0), (5000000.0, 1000100.0)])
    gdf_unknown = gpd.GeoDataFrame({"geometry": [poly_unknown]})
    unknown_shp = tmp_path / "unknown_crs.shp"
    gdf_unknown.to_file(unknown_shp)

    with pytest.raises(IncidentLoadingError) as exc_info:
        load_polygons(unknown_shp)
    assert any(e["code"] == "missing_crs" for e in exc_info.value.errors)


def test_geometry_repair(tmp_path: Path):
    """Verify self-intersecting polygon is repaired and repair logged (FR-4)."""
    # Self-intersecting bow-tie polygon
    bowtie = Polygon([(2.6, 43.0), (2.7, 43.1), (2.7, 43.0), (2.6, 43.1), (2.6, 43.0)])
    assert not bowtie.is_valid

    gdf = gpd.GeoDataFrame({
        "time_min": [10.0],
        "geometry": [bowtie],
    }, crs="EPSG:4326")
    file_path = tmp_path / "invalid.geojson"
    gdf.to_file(file_path, driver="GeoJSON")

    loaded = load_polygons(file_path)
    assert loaded.is_valid
    assert len(loaded.repairs) == 1
    assert loaded.repairs[0]["step"] == 1
    assert loaded.gdf.geometry.iloc[0].is_valid


@pytest.mark.real
def test_real_rebaute_235_polygons_load():
    """Verify loading the real 235-polygon Rebaute (Aude 11) test file (FR-1–FR-4, A-2, A-21)."""
    real_file = Path("fixtures/real/rebaute_real_inHeight_MNH_mean.geojson")
    if not real_file.exists():
        pytest.skip(f"Fichier réel absent: {real_file}")

    loaded = load_polygons(real_file)
    assert loaded.is_valid
    assert len(loaded.gdf) == 235
    assert loaded.gdf.crs.to_string() == "EPSG:2154"
    assert loaded.gdf["time_min"].iloc[0] == 0.0
    assert loaded.gdf["time_min"].iloc[-1] == 720.0
    # Exactly one invalid geometry is known in this file and repaired
    assert len(loaded.repairs) == 1
    assert len(loaded.data_gaps) == 1
