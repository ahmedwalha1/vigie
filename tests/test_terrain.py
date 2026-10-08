"""Tests for terrain derivatives: slope, aspect, thalwegs, ridges, and caching (T-9; FR-14, FR-20)."""

from pathlib import Path

import pytest
import rasterio

from cell.layers.terrain import (
    build_terrain_cache,
    check_chimney_alignment,
    compute_slope_aspect,
    extract_thalwegs_and_ridges,
)


@pytest.fixture
def synthetic_dem_path():
    """Path to the synthetic 30m DEM fixture with a V-shaped valley."""
    p = Path("fixtures/synthetic/dem/dem_tiny_2154.tif")
    assert p.exists(), f"Synthetic DEM fixture missing at {p}"
    return p


def test_synthetic_valley_derivatives(synthetic_dem_path):
    """Verify slope, aspect, thalweg extraction, and chimney flag on synthetic valley fixture (FR-14)."""
    with rasterio.open(synthetic_dem_path) as src:
        dem = src.read(1)
        res_x, res_y = src.res
        transform = src.transform

    slope, aspect = compute_slope_aspect(dem, res_x=res_x, res_y=res_y)

    # 1. Slopes on valley walls are ~31 deg (>= 25 deg chimney threshold)
    assert 30.0 <= slope.max() <= 32.0
    # Center valley bottom has much gentler slope
    assert slope[:, 50].mean() < 5.0

    # 2. Aspect: West of valley (cols 0-48) slopes down to East -> aspect ~ 90 deg
    # East of valley (cols 52-99) slopes down to West -> aspect ~ 270 deg
    assert 80.0 <= aspect[20:80, 20:40].mean() <= 100.0
    assert 260.0 <= aspect[20:80, 60:80].mean() <= 280.0

    # 3. Thalwegs extraction yields one main thalweg
    gdf_thalwegs, gdf_ridges = extract_thalwegs_and_ridges(
        dem,
        transform=transform,
        res_x=res_x,
        res_y=res_y,
        chimney_slope_threshold_deg=25.0,
    )

    assert len(gdf_thalwegs) >= 1
    main_thalweg = gdf_thalwegs.iloc[0]
    assert main_thalweg.length_m >= 2500.0  # Valley spans almost 3000m
    assert main_thalweg.mean_slope_deg >= 25.0
    assert bool(main_thalweg.chimney_candidate) is True


    # 4. Wind alignment (axis is nearly 180 deg / 0 deg North-South)
    # North wind (0 deg) or South wind (180 deg) -> chimney candidate flagged
    assert check_chimney_alignment(main_thalweg.axis_azimuth_deg, wind_dir_deg=0.0, tolerance_deg=30.0)
    assert check_chimney_alignment(main_thalweg.axis_azimuth_deg, wind_dir_deg=180.0, tolerance_deg=30.0)
    assert check_chimney_alignment(main_thalweg.axis_azimuth_deg, wind_dir_deg=15.0, tolerance_deg=30.0)

    # Cross-wind East (90 deg) or West (270 deg) -> not aligned
    assert not check_chimney_alignment(main_thalweg.axis_azimuth_deg, wind_dir_deg=90.0, tolerance_deg=30.0)
    assert not check_chimney_alignment(main_thalweg.axis_azimuth_deg, wind_dir_deg=270.0, tolerance_deg=30.0)


def test_terrain_cache_and_skip(tmp_path: Path, synthetic_dem_path):
    """Verify terrain caching per-département and cache skip on second run (FR-20)."""
    cache_dir = tmp_path / "cache"

    # 1. First run builds cache
    res1 = build_terrain_cache(
        dept_code="99",
        dem_source_path=synthetic_dem_path,
        cache_dir=cache_dir,
    )
    assert res1["skipped"] is False
    assert res1["slope"].exists()
    assert res1["aspect"].exists()
    assert res1["thalwegs"].exists()
    assert res1["ridges"].exists()
    assert res1["manifest"].exists()

    # Verify GeoTIFF output can be read
    with rasterio.open(res1["slope"]) as src:
        assert src.shape == (100, 100)

    # 2. Second run without force skips build
    res2 = build_terrain_cache(
        dept_code="99",
        dem_source_path=synthetic_dem_path,
        cache_dir=cache_dir,
    )
    assert res2["skipped"] is True

    # 3. Force rebuild
    res3 = build_terrain_cache(
        dept_code="99",
        dem_source_path=synthetic_dem_path,
        cache_dir=cache_dir,
        force=True,
    )
    assert res3["skipped"] is False


@pytest.mark.real
def test_real_nas_dem_window_derivatives(tmp_path: Path):
    """Verify window extraction and slope/aspect on real NAS DEM COG (F-3; FR-14)."""
    nas_dem = Path(r"\\NAS70B642\data\terrain\dem\france\2015\terrain_dem_france_20260417_30m_epsg2154_cog.tif")
    if not nas_dem.exists():
        pytest.skip(f"NAS DEM inaccessible: {nas_dem}")

    # Window around Rebaute fire in EPSG:2154 (Corbières, Aude)
    # Approx 10 x 10 km window
    bbox_rebaute = (650000.0, 6220000.0, 660000.0, 6230000.0)

    cache_dir = tmp_path / "real_cache"
    res = build_terrain_cache(
        dept_code="11",
        dem_source_path=nas_dem,
        cache_dir=cache_dir,
        bbox_2154=bbox_rebaute,
        margin_m=1000.0,
    )

    assert res["skipped"] is False
    assert res["slope"].exists()
    assert res["thalwegs"].exists()

    with rasterio.open(res["slope"]) as src:
        assert src.count == 1
        data = src.read(1)
        import numpy as np
        assert np.nanmax(data) > 20.0  # Rugged terrain in Corbières

