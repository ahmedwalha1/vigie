"""Tests for fuel layer merging, continuity extraction, and caching (T-10; FR-15)."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from cell.layers.fuel import (
    build_fuel_cache,
    extract_fuel_continuity,
    load_fuel_mapping,
    merge_vegetation_layers,
)


def test_fuel_mapping_load():
    """Verify fuel mapping rules loaded from YAML (FR-15)."""
    mapping = load_fuel_mapping("config/fuel_mapping.yaml")
    assert "mapping" in mapping
    assert mapping["mapping"]["pin"]["fuel_class"] == "forest_conifer"
    assert mapping["mapping"]["pin"]["is_pine"] is True
    assert mapping["mapping"]["shrubland"]["fuel_class"] == "shrub_garrigue"


def test_merge_synthetic_vegetation():
    """Verify vegetation merging, pine flag, crown fire, and overlap detection (FR-15)."""
    shape = (100, 100)
    # Synthetic layers
    pin = np.zeros(shape, dtype=np.uint8)
    pin[10:30, 10:30] = 1  # 400 cells of pine

    chene = np.zeros(shape, dtype=np.uint8)
    chene[30:50, 10:30] = 1  # 400 cells of oak / broadleaf

    shrub = np.zeros(shape, dtype=np.uint8)
    shrub[50:80, 10:30] = 1  # 600 cells of shrub

    # Introduce deliberate overlap between pin and shrub at [15:20, 15:20] = 25 cells
    shrub[15:20, 15:20] = 1

    layers = {
        "pin": pin,
        "chene": chene,
        "shrubland": shrub,
    }

    # Canopy height: 10m tall over part of pine [10:20, 10:20], 2m elsewhere
    canopy = np.full(shape, 2.0, dtype=np.float32)
    canopy[10:20, 10:20] = 12.0  # Tall pine -> crown fire potential

    fuel, pine_flag, crown_fire, stats = merge_vegetation_layers(
        layers,
        canopy_height=canopy,
        canopy_crown_fire_min_m=4.0,
    )

    # 1. Classes assigned
    assert np.all(fuel[25:30, 25:30] == 1)  # Conifer
    assert np.all(fuel[35:45, 15:25] == 2)  # Broadleaf
    assert np.all(fuel[60:75, 15:25] == 4)  # Shrub

    # 2. Pine flag
    assert np.all(pine_flag[10:30, 10:30] == 1)
    assert np.all(pine_flag[35:45, 15:25] == 0)

    # 3. Crown fire potential only where forest and canopy >= 4m
    assert np.all(crown_fire[10:20, 10:20] == 1)
    assert np.all(crown_fire[21:30, 10:30] == 0)  # Forest but canopy 2m < 4m

    # 4. Overlap detected (25 cells)
    assert stats["overlap_cells"] == 25
    assert stats["overlap_pct"] > 0.0

    # 5. Continuity extraction
    tr = from_origin(650000.0, 6250000.0, 10.0, 10.0)
    gdf_cont = extract_fuel_continuity(fuel, transform=tr, min_patch_ha=0.01)
    assert len(gdf_cont) >= 1
    assert gdf_cont.iloc[0].area_ha > 0.0


def test_fuel_cache_idempotence(tmp_path: Path):
    """Verify fuel cache creation and skip on second run (FR-20)."""
    # Create fake GeoTIFF inputs in tmp_path
    veg_dir = tmp_path / "raw_veg"
    veg_dir.mkdir(parents=True, exist_ok=True)
    tr = from_origin(650000.0, 6250000.0, 10.0, 10.0)
    profile = {
        "driver": "GTiff",
        "height": 50,
        "width": 50,
        "count": 1,
        "dtype": "uint8",
        "crs": "EPSG:2154",
        "transform": tr,
    }

    veg_sources = {}
    for name in ["pin", "chene", "shrubland"]:
        p = veg_dir / f"{name}.tif"
        data = np.zeros((50, 50), dtype=np.uint8)
        data[10:30, 10:30] = 1
        with rasterio.open(p, "w", **profile) as dst:
            dst.write(data, 1)
        veg_sources[name] = p

    cache_dir = tmp_path / "cache"
    res1 = build_fuel_cache("11", veg_sources, cache_dir=cache_dir)
    assert res1["skipped"] is False
    assert res1["fuel"].exists()
    assert res1["continuity"].exists()

    # Second run skips
    res2 = build_fuel_cache("11", veg_sources, cache_dir=cache_dir)
    assert res2["skipped"] is True


@pytest.mark.real
def test_real_nas_fuel_merge_window(tmp_path: Path):
    """Verify fuel raster merge for a window in Aude (Corbières) using NAS rasters (FR-15)."""
    from cell.config import load_config
    cfg = load_config()

    veg_sources = {k: v.raster for k, v in cfg.paths.vegetation.items()}
    # Check if NAS paths exist
    sample_path = Path(next(iter(veg_sources.values())))
    if not sample_path.exists():
        pytest.skip(f"NAS vegetation raster not reachable: {sample_path}")

    # Window around Rebaute fire
    bbox_rebaute = (650000.0, 6220000.0, 660000.0, 6230000.0)
    cache_dir = tmp_path / "real_fuel_cache"

    res = build_fuel_cache(
        dept_code="11",
        vegetation_sources=veg_sources,
        canopy_height_source=cfg.paths.canopy_height,
        cache_dir=cache_dir,
        bbox_2154=bbox_rebaute,
        margin_m=500.0,
    )

    assert res["skipped"] is False
    assert res["fuel"].exists()
    assert res["continuity"].exists()

    with rasterio.open(res["fuel"]) as src:
        assert src.count == 3
        fuel_classes = src.read(1)
        # Verify valid fuel classes exist
        unique_classes = set(np.unique(fuel_classes))
        assert len(unique_classes.intersection({1, 2, 3, 4, 5})) > 0

    print(f"\nAude Rebaute Fuel shares: {res['class_shares']}")
    print(f"Overlap pct: {res['overlap_pct']}%")
