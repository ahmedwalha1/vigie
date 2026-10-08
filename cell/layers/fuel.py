"""Vegetation fuel raster merging and continuity extraction (F-3; FR-15).

Merges 7 binary vegetation rasters (pin, chene, conifere, feuillus, mixte, shrubland, grassland; 10m EPSG:2154)
into one categorical fuel raster per département via config/fuel_mapping.yaml,
computes patch continuity polygons, derives crown-fire potential from canopy height,
and records class shares and overlaps in manifest.json.
"""

from __future__ import annotations

import datetime
import json
import os
import uuid
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.transform import Affine
from rasterio.windows import Window, from_bounds
from shapely.geometry import shape

from cell.config import compute_config_hash, load_config

# Internal Taxonomy Mapping (05 §3, 07 §A.1)
FUEL_CLASS_CODES: dict[str, int] = {
    "other_unclassified": 0,
    "forest_conifer": 1,
    "forest_broadleaf": 2,
    "forest_mixed": 3,
    "shrub_garrigue": 4,
    "grass": 5,
}

CODE_TO_FUEL_CLASS: dict[int, str] = {v: k for k, v in FUEL_CLASS_CODES.items()}


def load_fuel_mapping(mapping_path: Path | str | None = None) -> dict[str, Any]:
    """Load fuel class mapping rules from config/fuel_mapping.yaml."""
    import yaml

    target = Path(mapping_path) if mapping_path else Path("config/fuel_mapping.yaml")
    if not target.exists():
        return {
            "mapping": {
                "pin": {"fuel_class": "forest_conifer", "is_pine": True},
                "conifere": {"fuel_class": "forest_conifer", "is_pine": False},
                "chene": {"fuel_class": "forest_broadleaf", "is_pine": False},
                "feuillus": {"fuel_class": "forest_broadleaf", "is_pine": False},
                "mixte": {"fuel_class": "forest_mixed", "is_pine": False},
                "shrubland": {"fuel_class": "shrub_garrigue", "is_pine": False},
                "grassland": {"fuel_class": "grass", "is_pine": False},
            },
            "default_class": "other_unclassified",
        }

    with open(target, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def merge_vegetation_layers(
    layer_arrays: dict[str, np.ndarray],
    canopy_height: np.ndarray | None = None,
    mapping_config: dict[str, Any] | None = None,
    canopy_crown_fire_min_m: float = 4.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Merge binary vegetation arrays into categorical fuel, pine flag, and crown fire grids (FR-15)."""
    if mapping_config is None:
        mapping_config = load_fuel_mapping()

    rules = mapping_config.get("mapping", {})

    # Determine grid shape
    sample_key = next(iter(layer_arrays.keys()))
    shape_grid = layer_arrays[sample_key].shape
    total_cells = shape_grid[0] * shape_grid[1]

    fuel_grid = np.zeros(shape_grid, dtype=np.uint8)
    pine_grid = np.zeros(shape_grid, dtype=np.uint8)
    count_presence = np.zeros(shape_grid, dtype=np.uint8)

    # Priority / assignment order: pin, conifere, chene, feuillus, mixte, shrubland, grassland
    # In case of mutually exclusive data, order is immaterial.
    for name, arr in layer_arrays.items():
        if name not in rules:
            continue
        rule = rules[name]
        f_class = rule.get("fuel_class", "other_unclassified")
        code = FUEL_CLASS_CODES.get(f_class, 0)
        is_pine = rule.get("is_pine", False)

        active = (arr > 0)
        count_presence[active] += 1

        # Where not yet assigned, assign class
        unassigned = active & (fuel_grid == 0)
        fuel_grid[unassigned] = code

        if is_pine:
            pine_grid[active] = 1

    # Overlaps check
    overlap_cells = int(np.sum(count_presence > 1))
    overlap_pct = round(float(overlap_cells / total_cells * 100.0), 3) if total_cells > 0 else 0.0

    # Crown fire potential: forest classes (1, 2, 3) where canopy height >= threshold
    crown_fire_grid = np.zeros(shape_grid, dtype=np.uint8)
    if canopy_height is not None:
        is_forest = (fuel_grid == 1) | (fuel_grid == 2) | (fuel_grid == 3)
        valid_height = ~np.isnan(canopy_height) & (canopy_height >= canopy_crown_fire_min_m)
        crown_fire_grid[is_forest & valid_height] = 1

    # Class shares
    class_shares: dict[str, float] = {}
    for code, class_name in CODE_TO_FUEL_CLASS.items():
        count_class = int(np.sum(fuel_grid == code))
        pct = round(float(count_class / total_cells * 100.0), 2) if total_cells > 0 else 0.0
        class_shares[class_name] = pct

    stats = {
        "class_shares": class_shares,
        "overlap_cells": overlap_cells,
        "overlap_pct": overlap_pct,
        "total_cells": total_cells,
    }

    return fuel_grid, pine_grid, crown_fire_grid, stats


def extract_fuel_continuity(
    fuel_grid: np.ndarray,
    transform: Affine,
    min_patch_ha: float = 0.1,
) -> gpd.GeoDataFrame:
    """Extract continuous burnable fuel patches (classes 1-5) as polygons (FR-15)."""
    burnable_mask = (fuel_grid > 0).astype(np.uint8)

    patches = []
    # Vectorize connected burnable components
    for geom_dict, val in shapes(burnable_mask, mask=burnable_mask, transform=transform):
        if val == 1:
            poly = shape(geom_dict)
            if not poly.is_valid:
                poly = poly.buffer(0)
            area_ha = round(float(poly.area / 10000.0), 2)
            if area_ha >= min_patch_ha:
                patches.append({
                    "patch_id": f"patch_{len(patches) + 1}",
                    "area_ha": area_ha,
                    "geometry": poly,
                })

    if not patches:
        return gpd.GeoDataFrame(
            columns=["patch_id", "area_ha", "geometry"],
            crs="EPSG:2154",
        )

    return gpd.GeoDataFrame(patches, crs="EPSG:2154")


def build_fuel_cache(
    dept_code: str,
    vegetation_sources: dict[str, Path | str],
    canopy_height_source: Path | str | None = None,
    cache_dir: Path | str | None = None,
    bbox_2154: tuple[float, float, float, float] | None = None,
    margin_m: float = 1000.0,
    force: bool = False,
    mapping_config_path: Path | str | None = None,
) -> dict[str, Any]:
    """Build categorical fuel raster and continuity cache for a département (FR-15, FR-20)."""
    cfg = load_config()

    if cache_dir is None:
        data_root = os.environ.get("CELL_DATA_DIR", "data")
        dept_cache_dir = Path(data_root) / "cache" / str(dept_code)
    else:
        dept_cache_dir = Path(cache_dir) / str(dept_code)

    fuel_dir = dept_cache_dir / "fuel"
    fuel_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = dept_cache_dir / "manifest.json"

    fuel_tif_path = fuel_dir / "fuel.tif"
    continuity_path = fuel_dir / "continuity.gpkg"

    cfg_hash = compute_config_hash(cfg)

    # 1. Check existing manifest
    if not force and manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
            fuel_info = manifest_data.get("fuel", {})
            if (
                manifest_data.get("config_hash") == cfg_hash
                and fuel_tif_path.exists()
                and continuity_path.exists()
                and "class_shares" in fuel_info
            ):
                return {
                    "fuel": fuel_tif_path,
                    "continuity": continuity_path,
                    "manifest": manifest_path,
                    "class_shares": fuel_info.get("class_shares", {}),
                    "overlap_pct": fuel_info.get("overlap_pct", 0.0),
                    "skipped": True,
                }
        except Exception:
            pass

    # 2. Read clipped windows from all vegetation rasters
    layer_arrays: dict[str, np.ndarray] = {}
    win_transform = None
    target_crs = "EPSG:2154"

    # Use first available raster to define target window
    ref_path = None
    for p in vegetation_sources.values():
        if Path(p).exists():
            ref_path = Path(p)
            break

    if ref_path is None:
        raise FileNotFoundError("None of the specified vegetation source rasters exist.")

    with rasterio.open(ref_path) as ref_src:
        target_crs = str(ref_src.crs)
        if bbox_2154 is not None:
            minx, miny, maxx, maxy = bbox_2154
            minx -= margin_m
            miny -= margin_m
            maxx += margin_m
            maxy += margin_m
            win = from_bounds(minx, miny, maxx, maxy, ref_src.transform)
            win = win.intersection(Window(0, 0, ref_src.width, ref_src.height))
            win_transform = rasterio.windows.transform(win, ref_src.transform)
        else:
            win = Window(0, 0, ref_src.width, ref_src.height)
            win_transform = ref_src.transform

    # Read each layer
    for name, path_str in vegetation_sources.items():
        src_p = Path(path_str)
        if src_p.exists():
            with rasterio.open(src_p) as src:
                arr = src.read(1, window=win)
                layer_arrays[name] = arr
        else:
            # Missing layer treated as all zeros
            if layer_arrays:
                sample_shape = next(iter(layer_arrays.values())).shape
                layer_arrays[name] = np.zeros(sample_shape, dtype=np.uint8)

    # Read canopy height if provided and available
    canopy_arr = None
    if canopy_height_source and Path(canopy_height_source).exists():
        with rasterio.open(canopy_height_source) as src_canopy:
            canopy_arr = src_canopy.read(1, window=win)

    # 3. Merge layers
    mapping_cfg = load_fuel_mapping(mapping_config_path)
    fuel_grid, pine_grid, crown_fire_grid, stats = merge_vegetation_layers(
        layer_arrays,
        canopy_height=canopy_arr,
        mapping_config=mapping_cfg,
    )

    # 4. Extract continuity
    gdf_continuity = extract_fuel_continuity(fuel_grid, win_transform, min_patch_ha=0.1)

    # 5. Atomic write fuel.tif (3 bands: 1=class, 2=pine, 3=crown_fire)
    tmp_fuel_tif = fuel_tif_path.with_name(f"{fuel_tif_path.name}.tmp.{uuid.uuid4().hex}.tif")
    profile = {
        "driver": "GTiff",
        "height": fuel_grid.shape[0],
        "width": fuel_grid.shape[1],
        "count": 3,
        "dtype": "uint8",
        "crs": target_crs,
        "transform": win_transform,
        "nodata": 255,
        "compress": "deflate",
    }
    with rasterio.open(tmp_fuel_tif, "w", **profile) as dst:
        dst.write(fuel_grid, 1)
        dst.write(pine_grid, 2)
        dst.write(crown_fire_grid, 3)
        dst.set_band_description(1, "fuel_class")
        dst.set_band_description(2, "is_pine")
        dst.set_band_description(3, "crown_fire_potential")

    os.replace(tmp_fuel_tif, fuel_tif_path)

    # 6. Atomic write continuity.gpkg
    tmp_cont = continuity_path.with_name(f"{continuity_path.name}.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_continuity.to_file(tmp_cont, layer="continuity", driver="GPKG")
    os.replace(tmp_cont, continuity_path)

    # 7. Update manifest.json
    manifest_data = {}
    if manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
        except Exception:
            manifest_data = {}

    manifest_data["department_code"] = str(dept_code)
    manifest_data["config_hash"] = cfg_hash
    manifest_data["updated_at"] = datetime.datetime.now(datetime.UTC).isoformat()
    manifest_data["fuel"] = {
        "fuel_file": "fuel/fuel.tif",
        "continuity_file": "fuel/continuity.gpkg",
        "class_shares": stats["class_shares"],
        "overlap_cells": stats["overlap_cells"],
        "overlap_pct": stats["overlap_pct"],
        "patches_count": len(gdf_continuity),
    }

    tmp_manifest = manifest_path.with_name(f"manifest.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    os.replace(tmp_manifest, manifest_path)

    return {
        "fuel": fuel_tif_path,
        "continuity": continuity_path,
        "manifest": manifest_path,
        "class_shares": stats["class_shares"],
        "overlap_pct": stats["overlap_pct"],
        "skipped": False,
    }
