"""Tests for spread metrics, ROS, active perimeter, stalls, and accelerations (T-7; FR-10, FR-11, FR-13)."""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import Point

from cell.incident.spread import compute_spread_metrics
from cell.incident.validate import validate_incident


@pytest.fixture
def circle_12_validated():
    """Validated 12-step synthetic circle fire fixture (r = 100 m/min * t, center x=650000, y=6250000)."""
    p = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    return validate_incident(p)


def test_circle_fire_head_ros(circle_12_validated):
    """Verify AC F-2: Circle fire expanding at 100 m/min yields head ROS = 100 +- 5 m/min and no stalls."""
    metrics = compute_spread_metrics(circle_12_validated)

    assert len(metrics.head_ros_m_min) > 0
    # Every hour of constant expansion should give head ROS ~ 100 m/min
    for ros in metrics.head_ros_m_min:
        assert abs(ros - 100.0) <= 5.0, f"Expected head ROS 100 +- 5 m/min, got {ros}"

    # No stall on constant-rate fire
    stalls = [e for e in metrics.events if e.kind == "stall"]
    assert len(stalls) == 0


def test_stall_event_flagged(tmp_path: Path):
    """Verify that a head ROS drop >= 50% between consecutive hours emits a stall event (FR-13)."""
    # Hour 0: initial ignition buffer (10 m)
    # Hour 1: fire reaches radius 6010 m (ROS = 100 m/min)
    # Hour 2: fire reaches radius 7810 m (ROS = 30 m/min -> 70% drop)
    t0 = Point(650000, 6250000).buffer(10.0, quad_segs=32)
    t1 = Point(650000, 6250000).buffer(6010.0, quad_segs=32)
    t2 = Point(650000, 6250000).buffer(7810.0, quad_segs=32)

    gdf = gpd.GeoDataFrame({
        "time_min": [0.0, 60.0, 120.0],
        "geometry": [t0, t1, t2],
    }, crs="EPSG:2154")
    fpath = tmp_path / "stall_fire.geojson"
    gdf.to_crs("EPSG:4326").to_file(fpath, driver="GeoJSON")

    val = validate_incident(fpath)
    metrics = compute_spread_metrics(val)

    assert len(metrics.head_ros_m_min) == 2
    assert abs(metrics.head_ros_m_min[0] - 100.0) <= 5.0
    assert abs(metrics.head_ros_m_min[1] - 30.0) <= 5.0

    stalls = [e for e in metrics.events if e.kind == "stall"]
    assert len(stalls) == 1
    assert stalls[0].hour == 2
    assert stalls[0].value >= 50.0


def test_acceleration_event_flagged(tmp_path: Path):
    """Verify that a head ROS rise >= 100% between consecutive hours emits an acceleration event (FR-13)."""
    # Hour 0: initial buffer (10 m)
    # Hour 1: fire reaches radius 1810 m (ROS = 30 m/min)
    # Hour 2: fire reaches radius 6610 m (ROS = 80 m/min -> 166% rise)
    t0 = Point(650000, 6250000).buffer(10.0, quad_segs=32)
    t1 = Point(650000, 6250000).buffer(1810.0, quad_segs=32)
    t2 = Point(650000, 6250000).buffer(6610.0, quad_segs=32)

    gdf = gpd.GeoDataFrame({
        "time_min": [0.0, 60.0, 120.0],
        "geometry": [t0, t1, t2],
    }, crs="EPSG:2154")
    fpath = tmp_path / "accel_fire.geojson"
    gdf.to_crs("EPSG:4326").to_file(fpath, driver="GeoJSON")

    val = validate_incident(fpath)
    metrics = compute_spread_metrics(val)

    accels = [e for e in metrics.events if e.kind == "acceleration"]
    assert len(accels) == 1
    assert accels[0].hour == 2
    assert accels[0].value >= 100.0


def test_spread_sectors_and_active_perimeter(circle_12_validated):
    """Verify sector classification and active perimeter WKT export (FR-11, FR-13)."""
    metrics = compute_spread_metrics(circle_12_validated)

    # In a circle fire expanding uniformly in all directions, all 8 sectors have ~equal ROS
    assert 1 in metrics.sectors
    sectors_h1 = metrics.sectors[1]
    assert len(sectors_h1) == 8  # 8 sectors of 45 deg

    for s in sectors_h1:
        assert abs(s.ros - 100.0) <= 10.0
        assert s.kind in ("head", "flank", "rear")

    # Active perimeter should be non-empty for circle fire
    assert 1 in metrics.active_perimeter_wkt
    assert len(metrics.active_perimeter_wkt[1]) > 0


@pytest.mark.real
def test_real_rebaute_spread_metrics():
    """Verify spread metrics calculation on real Rebaute 235-polygon dataset (FR-10)."""
    real_file = Path("fixtures/real/rebaute_real_inHeight_MNH_mean.geojson")
    if not real_file.exists():
        pytest.skip(f"Fichier réel absent: {real_file}")

    val = validate_incident(real_file)
    metrics = compute_spread_metrics(val)

    assert len(metrics.step) == 235
    # Real Rebaute area: starts ~2056 ha, reaches ~19960 ha (07 §A.7)
    assert 2000.0 <= metrics.area_ha[0] <= 2100.0
    assert 19000.0 <= metrics.area_ha[-1] <= 21000.0
    # Area must be monotonically increasing
    for i in range(len(metrics.area_ha) - 1):
        assert metrics.area_ha[i] <= metrics.area_ha[i + 1]
    # Check hourly head ROS
    assert len(metrics.head_ros_m_min) >= 11
