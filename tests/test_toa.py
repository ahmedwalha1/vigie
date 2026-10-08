"""Tests for ToA raster surface and arrival_time calculations (T-6; FR-8, FR-9, NFR-1, AC F-2)."""

import time
from pathlib import Path

import pytest
import rasterio
from shapely.geometry import LineString, Point, Polygon

from cell.incident.toa import build_toa_raster
from cell.incident.validate import validate_incident


@pytest.fixture
def circle_12_validated():
    """Validated 12-step synthetic circle fire fixture (r = 100 m/min * t, center x=650000, y=6250000)."""
    p = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    return validate_incident(p)


def test_toa_circle_analytic_accuracy(circle_12_validated):
    """Verify AC F-2: Circle fire with r(t) = 100 m/min * t -> ETA at 3 km = 30 min +- 1 cell/ROS.

    At 25m cell resolution and ROS 100 m/min, 1 cell / ROS = 25 / 100 = 0.25 min.
    ETA at 3000m must be within [29.75, 30.25] min.
    """
    toa_grid = build_toa_raster(circle_12_validated, resolution_m=25.0)

    # Point at 3 km East of center (x0 = 650000, y0 = 6250000)
    pt_3km = Point(650000.0 + 3000.0, 6250000.0)
    res = toa_grid.arrival_time(pt_3km)

    assert res.first_contact is not None
    # 30 min +- 0.25 min
    assert abs(res.first_contact - 30.0) <= 0.25, f"Expected ~30.0 min, got {res.first_contact}"
    assert res.fraction_reached == 1.0


def test_toa_arrival_time_point_types(circle_12_validated):
    """Verify arrival_time on points inside, at perimeter, and outside fire (FR-9)."""
    toa_grid = build_toa_raster(circle_12_validated, resolution_m=25.0)

    # Center point is inside polygon 1 (initial burned area at first_polygon_min = 10.0 min)
    pt_center = Point(650000.0, 6250000.0)
    res_center = toa_grid.arrival_time(pt_center)
    assert res_center.first_contact == 10.0

    # Point at 5 km North (5000 m / 100 m/min = 50 min)
    pt_5km = Point(650000.0, 6250000.0 + 5000.0)
    res_5km = toa_grid.arrival_time(pt_5km)
    assert res_5km.first_contact is not None
    assert abs(res_5km.first_contact - 50.0) <= 0.25

    # Point far outside fire (100 km away)
    pt_outside = Point(750000.0, 6250000.0)
    res_outside = toa_grid.arrival_time(pt_outside)
    assert res_outside.first_contact is None
    assert res_outside.fraction_reached == 0.0


def test_toa_arrival_time_line(circle_12_validated):
    """Verify arrival_time on a LineString returning first and last contact (FR-9)."""
    toa_grid = build_toa_raster(circle_12_validated, resolution_m=25.0)

    # Line from 2000m to 4000m East (expected first ~20 min, last ~40 min)
    line = LineString([(650000.0 + 2000.0, 6250000.0), (650000.0 + 4000.0, 6250000.0)])
    res_line = toa_grid.arrival_time(line)

    assert res_line.first_contact is not None
    assert res_line.last_contact is not None
    assert abs(res_line.first_contact - 20.0) <= 0.5
    assert abs(res_line.last_contact - 40.0) <= 0.5
    assert res_line.fraction_reached == 1.0


def test_toa_arrival_time_polygon(circle_12_validated):
    """Verify arrival_time on Polygon returning first contact and area fraction reached (FR-9)."""
    toa_grid = build_toa_raster(circle_12_validated, resolution_m=25.0)

    # Polygon completely inside burned area (box between 2000m and 3000m)
    box_inside = Polygon([
        (652000.0, 6250000.0),
        (653000.0, 6250000.0),
        (653000.0, 6251000.0),
        (652000.0, 6251000.0),
    ])
    res_poly = toa_grid.arrival_time(box_inside)
    assert res_poly.first_contact is not None
    assert abs(res_poly.first_contact - 20.0) <= 0.5
    assert res_poly.fraction_reached == 1.0

    # Polygon outside burned area
    box_outside = Polygon([
        (750000.0, 6250000.0),
        (751000.0, 6250000.0),
        (751000.0, 6251000.0),
        (750000.0, 6251000.0),
    ])
    res_out = toa_grid.arrival_time(box_outside)
    assert res_out.first_contact is None
    assert res_out.fraction_reached == 0.0


def test_toa_save_geotiff(circle_12_validated, tmp_path: Path):
    """Verify atomic GeoTIFF export (NFR-12)."""
    toa_grid = build_toa_raster(circle_12_validated, resolution_m=50.0)
    out_file = tmp_path / "toa.tif"
    saved = toa_grid.save_geotiff(out_file)

    assert saved.exists()
    with rasterio.open(saved) as src:
        assert src.crs.to_string() == "EPSG:2154"
        assert src.nodata == -9999.0
        assert src.count == 1
        data = src.read(1)
        valid = data[data != src.nodata]
        assert len(valid) > 0
        assert valid.min() >= 0.0


def test_toa_performance_under_10s_on_20km(circle_12_validated):
    """Verify NFR-1 target: ToA raster builds in < 10 s for a 20 x 20 km fire."""
    import copy
    val_20km = copy.copy(circle_12_validated)
    # Filter to first 3 steps (r up to 10 km -> 20 x 20 km bounding box)
    val_20km.gdf_cumulative = circle_12_validated.gdf_cumulative.iloc[:3].copy()

    t0 = time.time()
    toa_grid = build_toa_raster(val_20km, resolution_m=25.0)
    elapsed = time.time() - t0

    assert elapsed < 10.0, f"ToA build took {elapsed:.2f} s, expected < 10 s"
    assert toa_grid.width > 0
    assert toa_grid.height > 0


@pytest.mark.real
def test_real_rebaute_toa_performance():
    """Verify ToA raster computation on real 235-polygon Rebaute file meets NFR-1 (< 60s total)."""
    real_file = Path("fixtures/real/rebaute_real_inHeight_MNH_mean.geojson")
    if not real_file.exists():
        pytest.skip(f"Fichier réel absent: {real_file}")

    t_start = time.time()
    val = validate_incident(real_file)
    toa_grid = build_toa_raster(val, resolution_m=25.0)
    total_time = time.time() - t_start

    assert total_time < 60.0, f"Total load, validate and ToA build took {total_time:.2f} s (NFR-1 requires <= 60 s)"
    # Center ignition should have ETA 0
    eta_ignition = toa_grid.point_eta(val.ignition["lon"], val.ignition["lat"], crs="EPSG:4326")
    assert eta_ignition is not None
    assert eta_ignition <= 5.0
