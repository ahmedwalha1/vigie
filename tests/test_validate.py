"""Tests for incident validation, semantics detection, and cumulative union (T-5; FR-5–FR-7, AC F-1)."""

import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import geopandas as gpd
import pytest
from shapely.geometry import Polygon

from cell.incident.validate import detect_semantics, validate_incident


def test_cumulative_detection_12_and_235():
    """Verify cumulative nested detection on 12-step and 235-step circle fires (AC F-1, FR-5)."""
    p12 = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    val12 = validate_incident(p12)
    assert val12.report.is_valid
    assert val12.report.semantics == "cumulative"
    assert val12.semantics == "cumulative"
    assert len(val12.report.errors) == 0

    p235 = Path("fixtures/synthetic/fires/circle_235_cumulative.geojson")
    val235 = validate_incident(p235)
    assert val235.report.is_valid
    assert val235.report.semantics == "cumulative"
    assert val235.n_steps == 235


def test_front_semantics_and_cumulative_union():
    """Verify front detection on non-nested polygons and cumulative union calculation (AC F-1, FR-5)."""
    p_front = Path("fixtures/synthetic/fires/circle_front.geojson")
    val_front = validate_incident(p_front)

    assert val_front.report.is_valid
    assert val_front.report.semantics == "front"
    assert val_front.semantics == "front"

    # In front fire, gdf_steps has individual increments, while gdf_cumulative has accumulated unions
    gdf_cum = val_front.gdf_cumulative
    assert len(gdf_cum) == 12
    # Verify cumulative area is monotonically increasing
    areas = gdf_cum.geometry.area
    assert areas.is_monotonic_increasing

    # The final cumulative union should cover the sum of disjoint increments (+- 1%)
    step_areas = val_front.gdf_steps.geometry.area
    sum_increments = step_areas.sum()
    final_cum_area = areas.iloc[-1]
    diff_ratio = abs(final_cum_area - sum_increments) / final_cum_area
    assert diff_ratio < 0.01


def test_ignition_defaulting_and_custom():
    """Verify ignition defaulting to polygon 1 centroid and custom ignition (FR-6)."""
    p = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")

    # 1. Ignition not provided -> defaults to polygon 1 centroid with warning
    val_default = validate_incident(p, ignition=None)
    assert val_default.ignition_defaulted
    assert any(w.code == "ignition_defaulted" for w in val_default.report.warnings)
    # Check ignition coordinates are close to the known origin (lon ~ 2.85, lat ~ 43.14 in WGS84 for x=650000, y=6250000)
    assert 2.0 < val_default.ignition["lon"] < 4.0
    assert 42.0 < val_default.ignition["lat"] < 44.0

    # 2. Ignition provided explicitly
    custom_ignition = {"lon": 2.75, "lat": 43.05}
    val_custom = validate_incident(p, ignition=custom_ignition)
    assert not val_custom.ignition_defaulted
    assert val_custom.ignition["lon"] == 2.75
    assert val_custom.ignition["lat"] == 43.05


def test_t0_timezone_handling():
    """Verify t0 validation and timezone assumption (FR-6)."""
    p = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")

    # 1. Naive datetime -> assumed Europe/Paris with warning
    naive_t0 = datetime.datetime(2026, 7, 15, 14, 0, 0)
    val_naive = validate_incident(p, t0=naive_t0)
    assert val_naive.t0.tzinfo is not None
    assert str(val_naive.t0.tzinfo) == "Europe/Paris"
    assert any(w.code == "t0_timezone_assumed" for w in val_naive.report.warnings)

    # 2. Timezone-aware datetime -> preserved
    aware_t0 = datetime.datetime(2026, 7, 15, 14, 0, 0, tzinfo=ZoneInfo("Europe/Paris"))
    val_aware = validate_incident(p, t0=aware_t0)
    assert val_aware.t0 == aware_t0
    assert not any(w.code == "t0_timezone_assumed" for w in val_aware.report.warnings)


def test_validation_report_blocking_errors(tmp_path: Path):
    """Verify ValidationReport catches and reports blocking errors (AC F-1, FR-7)."""
    poly = Polygon([(2.6, 43.0), (2.7, 43.0), (2.7, 43.1), (2.6, 43.1)])
    gdf = gpd.GeoDataFrame({
        "time_min": [0.0, 10.0, 10.0],
        "geometry": [poly, poly, poly],
    }, crs="EPSG:4326")
    dup_file = tmp_path / "dup.geojson"
    gdf.to_file(dup_file, driver="GeoJSON")

    val_res = validate_incident(dup_file)
    assert not val_res.report.is_valid
    assert len(val_res.report.errors) > 0
    assert any(e.code == "duplicate_times" for e in val_res.report.errors)


def test_detect_semantics_boundary():
    """Unit test for detect_semantics helper function."""
    poly1 = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
    # 99.5% contained: poly2 covers x in [0.05, 10], y in [0, 10]
    poly2 = Polygon([(0.05, 0), (10, 0), (10, 10), (0.05, 10)])
    # intersection area is (10 - 0.05) * 10 = 99.5, poly1 area is 100 -> ratio 0.995 >= 0.99
    gdf_cum = gpd.GeoDataFrame({"geometry": [poly1, poly2]}, crs="EPSG:2154")
    assert detect_semantics(gdf_cum, tolerance=0.01) == "cumulative"

    # Only 80% contained -> front
    poly3 = Polygon([(2, 0), (12, 0), (12, 10), (2, 10)])
    gdf_front = gpd.GeoDataFrame({"geometry": [poly1, poly3]}, crs="EPSG:2154")
    assert detect_semantics(gdf_front, tolerance=0.01) == "front"


@pytest.mark.real
def test_real_rebaute_validation():
    """Verify validation on the real 235-polygon Rebaute file (AC F-1)."""
    real_file = Path("fixtures/real/rebaute_real_inHeight_MNH_mean.geojson")
    if not real_file.exists():
        pytest.skip(f"Fichier réel absent: {real_file}")

    val = validate_incident(real_file)
    assert val.report.is_valid
    assert val.report.semantics == "cumulative"
    assert val.semantics == "cumulative"
    assert val.n_steps == 235
    assert val.ignition_defaulted
    assert len(val.report.repairs) == 1
    # Check centroid coordinates of polygon 1 (A-21: lon ~ 2.670, lat ~ 43.094)
    assert 2.6 < val.ignition["lon"] < 2.75
    assert 43.0 < val.ignition["lat"] < 43.2
