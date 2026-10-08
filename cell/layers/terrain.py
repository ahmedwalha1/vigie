"""Terrain derivatives calculation and département caching (F-3; FR-14, FR-20).

Computes slope, aspect, ridgelines, and thalwegs from 30m DEM (EPSG:2154),
flags chimney candidates (slope >= 25°, narrow valley aligned +-30° with wind),
and manages per-département cache with manifest.json.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pyproj
import rasterio
import scipy.ndimage
from rasterio.transform import Affine
from rasterio.windows import from_bounds
from scipy.ndimage import label
from shapely.geometry import LineString

from cell.config import Config, compute_config_hash, load_config


@dataclass
class TerrainDerivatives:
    """In-memory terrain surface rasters and metadata."""

    dem: np.ndarray  # Elevation (m)
    slope: np.ndarray  # Slope (degrees, 0-90)
    aspect: np.ndarray  # Aspect (degrees clockwise from North, 0-360; -1 flat)
    transform: Affine
    crs: str = "EPSG:2154"
    resolution_m: float = 30.0
    nodata: float = -9999.0


def compute_slope_aspect(
    dem: np.ndarray,
    res_x: float = 30.0,
    res_y: float = 30.0,
    nodata: float = -9999.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute slope (degrees) and aspect (degrees clockwise from North)."""
    valid_mask = ~np.isnan(dem) & (dem != nodata) & (dem > -500.0)
    dem_clean = dem.copy()
    if not np.all(valid_mask):
        med = float(np.nanmedian(dem[valid_mask])) if np.any(valid_mask) else 0.0
        dem_clean[~valid_mask] = med

    dz_dy, dz_dx = np.gradient(dem_clean, abs(res_y), abs(res_x))

    slope_rad = np.arctan(np.sqrt(dz_dx**2 + dz_dy**2))
    slope_deg = np.degrees(slope_rad).astype(np.float32)

    # Meteorological / cartographic aspect: 0° = North, 90° = East, 180° = South, 270° = West
    aspect_rad = np.arctan2(-dz_dy, -dz_dx)
    aspect_deg = ((450.0 - np.degrees(aspect_rad)) % 360.0).astype(np.float32)

    # Areas with negligible slope are flagged flat (-1.0)
    aspect_deg[slope_deg < 0.5] = -1.0

    if not np.all(valid_mask):
        slope_deg[~valid_mask] = nodata
        aspect_deg[~valid_mask] = nodata

    return slope_deg, aspect_deg



def _calculate_azimuth_deg(x0: float, y0: float, x1: float, y1: float) -> float:
    """Calculate bidirectional valley axis azimuth in degrees [0, 180)."""
    dx = x1 - x0
    dy = y1 - y0
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return 0.0
    bearing = (450.0 - math.degrees(math.atan2(dy, dx))) % 360.0
    return float(bearing % 180.0)


def extract_thalwegs_and_ridges(
    dem: np.ndarray,
    transform: Affine,
    res_x: float = 30.0,
    res_y: float = 30.0,
    curvature_threshold: float = 0.005,
    min_length_m: float = 150.0,
    chimney_slope_threshold_deg: float = 25.0,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Extract thalwegs (valleys) and ridgelines as GeoDataFrames with chimney potential."""
    dz_dy, dz_dx = np.gradient(dem, abs(res_y), abs(res_x))
    slope_deg = np.degrees(np.arctan(np.sqrt(dz_dx**2 + dz_dy**2)))

    # Second derivatives (Laplacian curvature)
    d2z_dx2 = np.gradient(dz_dx, abs(res_x), axis=1)
    d2z_dy2 = np.gradient(dz_dy, abs(res_y), axis=0)
    laplacian = d2z_dx2 + d2z_dy2

    thalwegs_records: list[dict[str, Any]] = []
    ridges_records: list[dict[str, Any]] = []

    # 1. Thalwegs: concave upward terrain (laplacian > threshold)
    mask_thalweg = laplacian > curvature_threshold
    lbl_t, num_t = label(mask_thalweg)
    slices_t = scipy.ndimage.find_objects(lbl_t)

    for comp_id, sl in enumerate(slices_t, start=1):
        if sl is None:
            continue
        sub_mask = (lbl_t[sl] == comp_id)
        if np.sum(sub_mask) < 3:
            continue
        coords_sub = np.argwhere(sub_mask)
        r_offset, c_offset = sl[0].start, sl[1].start
        coords = coords_sub + np.array([r_offset, c_offset])

        r_min, r_max = int(coords[:, 0].min()), int(coords[:, 0].max())
        c_min, c_max = int(coords[:, 1].min()), int(coords[:, 1].max())

        # Trace centerline along dominant axis
        if (r_max - r_min) >= (c_max - c_min):
            pts = []
            for r in range(r_min, r_max + 1):
                matching = coords[coords[:, 0] == r]
                if len(matching) > 0:
                    best_idx = int(np.argmax(laplacian[matching[:, 0], matching[:, 1]]))
                    c = int(matching[best_idx, 1])
                    pts.append(rasterio.transform.xy(transform, r, c))
        else:
            pts = []
            for c in range(c_min, c_max + 1):
                matching = coords[coords[:, 1] == c]
                if len(matching) > 0:
                    best_idx = int(np.argmax(laplacian[matching[:, 0], matching[:, 1]]))
                    r = int(matching[best_idx, 0])
                    pts.append(rasterio.transform.xy(transform, r, c))

        if len(pts) >= 2:
            geom = LineString(pts).simplify(tolerance=float(res_x))
            length_m = float(geom.length)
            if length_m >= min_length_m:
                # Sample surrounding slopes in the valley (walls slope up to ~31°)
                comp_slopes = slope_deg[coords[:, 0], coords[:, 1]]
                floor_slope = float(np.min(comp_slopes))
                wall_slope = float(np.percentile(comp_slopes, 90))
                p0 = geom.coords[0]
                p1 = geom.coords[-1]
                azimuth = _calculate_azimuth_deg(p0[0], p0[1], p1[0], p1[1])
                is_chimney = bool(wall_slope >= chimney_slope_threshold_deg)

                thalwegs_records.append({
                    "id": f"thalweg_{len(thalwegs_records) + 1}",
                    "length_m": round(length_m, 1),
                    "mean_slope_deg": round(wall_slope, 1),
                    "floor_slope_deg": round(floor_slope, 1),
                    "wall_slope_deg": round(wall_slope, 1),
                    "axis_azimuth_deg": round(azimuth, 1),
                    "chimney_candidate": is_chimney,
                    "geometry": geom,
                })

    # 2. Ridges: convex upward terrain (laplacian < -threshold)
    mask_ridge = laplacian < -curvature_threshold
    lbl_r, num_r = label(mask_ridge)
    slices_r = scipy.ndimage.find_objects(lbl_r)

    for comp_id, sl in enumerate(slices_r, start=1):
        if sl is None:
            continue
        sub_mask = (lbl_r[sl] == comp_id)
        if np.sum(sub_mask) < 3:
            continue
        coords_sub = np.argwhere(sub_mask)
        r_offset, c_offset = sl[0].start, sl[1].start
        coords = coords_sub + np.array([r_offset, c_offset])

        r_min, r_max = int(coords[:, 0].min()), int(coords[:, 0].max())
        c_min, c_max = int(coords[:, 1].min()), int(coords[:, 1].max())

        if (r_max - r_min) >= (c_max - c_min):
            pts = []
            for r in range(r_min, r_max + 1):
                matching = coords[coords[:, 0] == r]
                if len(matching) > 0:
                    best_idx = int(np.argmin(laplacian[matching[:, 0], matching[:, 1]]))
                    c = int(matching[best_idx, 1])
                    pts.append(rasterio.transform.xy(transform, r, c))
        else:
            pts = []
            for c in range(c_min, c_max + 1):
                matching = coords[coords[:, 1] == c]
                if len(matching) > 0:
                    best_idx = int(np.argmin(laplacian[matching[:, 0], matching[:, 1]]))
                    r = int(matching[best_idx, 0])
                    pts.append(rasterio.transform.xy(transform, r, c))

        if len(pts) >= 2:
            geom = LineString(pts).simplify(tolerance=float(res_x))
            length_m = float(geom.length)
            if length_m >= min_length_m:
                comp_slope = float(np.mean(slope_deg[coords[:, 0], coords[:, 1]]))
                p0 = geom.coords[0]
                p1 = geom.coords[-1]
                azimuth = _calculate_azimuth_deg(p0[0], p0[1], p1[0], p1[1])

                ridges_records.append({
                    "id": f"ridge_{len(ridges_records) + 1}",
                    "length_m": round(length_m, 1),
                    "mean_slope_deg": round(comp_slope, 1),
                    "axis_azimuth_deg": round(azimuth, 1),
                    "geometry": geom,
                })


    gdf_thalwegs = (
        gpd.GeoDataFrame(thalwegs_records, crs="EPSG:2154")
        if thalwegs_records
        else gpd.GeoDataFrame(
            columns=["id", "length_m", "mean_slope_deg", "axis_azimuth_deg", "chimney_candidate", "geometry"],
            crs="EPSG:2154",
        )
    )

    gdf_ridges = (
        gpd.GeoDataFrame(ridges_records, crs="EPSG:2154")
        if ridges_records
        else gpd.GeoDataFrame(
            columns=["id", "length_m", "mean_slope_deg", "axis_azimuth_deg", "geometry"],
            crs="EPSG:2154",
        )
    )

    return gdf_thalwegs, gdf_ridges


def check_chimney_alignment(
    valley_azimuth_deg: float,
    wind_dir_deg: float,
    tolerance_deg: float = 30.0,
) -> bool:
    """Check if valley orientation is aligned with wind direction within +-tolerance (FR-14)."""
    # Valley axis is bidirectional in [0, 180)
    wind_axis = wind_dir_deg % 180.0
    valley_axis = valley_azimuth_deg % 180.0
    diff = abs(valley_axis - wind_axis)
    min_diff = min(diff, 180.0 - diff)
    return bool(min_diff <= tolerance_deg)


def atomic_write_raster(
    data: np.ndarray,
    out_path: Path,
    transform: Affine,
    crs: str = "EPSG:2154",
    nodata: float = -9999.0,
    dtype: str = "float32",
) -> None:
    """Write GeoTIFF raster atomically."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f"{out_path.name}.tmp.{uuid.uuid4().hex}.tif")

    profile = {
        "driver": "GTiff",
        "height": data.shape[0],
        "width": data.shape[1],
        "count": 1,
        "dtype": dtype,
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
    }

    with rasterio.open(tmp_path, "w", **profile) as dst:
        dst.write(data.astype(dtype), 1)

    os.replace(tmp_path, out_path)


def compute_file_hash_or_mtime(file_path: Path | str) -> str:
    """Compute quick hash from file path, size and modification time."""
    p = Path(file_path)
    if not p.exists():
        return ""
    stat = p.stat()
    sig = f"{p.name}:{stat.st_size}:{stat.st_mtime}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:16]


def build_terrain_cache(
    dept_code: str,
    dem_source_path: Path | str,
    cache_dir: Path | str | None = None,
    bbox_2154: tuple[float, float, float, float] | None = None,
    margin_m: float = 5000.0,
    force: bool = False,
    config: Config | None = None,
) -> dict[str, Path]:
    """Build DEM derivatives cache for a département (FR-14, FR-20)."""
    if config is None:
        config = load_config()

    if cache_dir is None:
        data_root = os.environ.get("CELL_DATA_DIR", "data")
        dept_cache_dir = Path(data_root) / "cache" / str(dept_code)
    else:
        dept_cache_dir = Path(cache_dir) / str(dept_code)

    dem_dir = dept_cache_dir / "dem"
    dem_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = dept_cache_dir / "manifest.json"

    slope_path = dem_dir / "slope.tif"
    aspect_path = dem_dir / "aspect.tif"
    ridges_path = dem_dir / "ridges.gpkg"
    thalwegs_path = dem_dir / "thalwegs.gpkg"

    cfg_hash = compute_config_hash(config)
    source_p = Path(dem_source_path)
    source_sig = compute_file_hash_or_mtime(source_p)

    # 1. Check existing manifest
    if not force and manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
            dem_info = manifest_data.get("dem", {})
            if (
                dem_info.get("source_sig") == source_sig
                and manifest_data.get("config_hash") == cfg_hash
                and slope_path.exists()
                and aspect_path.exists()
                and thalwegs_path.exists()
                and ridges_path.exists()
            ):
                return {
                    "slope": slope_path,
                    "aspect": aspect_path,
                    "thalwegs": thalwegs_path,
                    "ridges": ridges_path,
                    "manifest": manifest_path,
                    "skipped": True,
                }
        except Exception:
            pass  # Rebuild if manifest corrupted

    # 2. Open source DEM and read clipped window
    with rasterio.open(source_p) as src:
        dem_crs = str(src.crs)
        res_x, res_y = src.res

        if bbox_2154 is not None:
            minx, miny, maxx, maxy = bbox_2154
            minx -= margin_m
            miny -= margin_m
            maxx += margin_m
            maxy += margin_m
            win = from_bounds(minx, miny, maxx, maxy, src.transform)
            # Clip window to raster extent
            win = win.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
            dem = src.read(1, window=win)
            win_transform = rasterio.windows.transform(win, src.transform)
        else:
            # Whole raster if no bounding box supplied (e.g. synthetic test)
            dem = src.read(1)
            win_transform = src.transform

    dem = dem.astype(np.float32)

    # 3. Compute slope and aspect
    slope_deg, aspect_deg = compute_slope_aspect(dem, res_x=res_x, res_y=res_y)

    # 4. Extract thalwegs and ridges
    chimney_slope_thresh = config.thresholds.terrain.chimney_slope_deg
    gdf_thalwegs, gdf_ridges = extract_thalwegs_and_ridges(
        dem,
        transform=win_transform,
        res_x=res_x,
        res_y=res_y,
        chimney_slope_threshold_deg=chimney_slope_thresh,
    )

    # 5. Atomic writes
    atomic_write_raster(slope_deg, slope_path, win_transform, crs=dem_crs)
    atomic_write_raster(aspect_deg, aspect_path, win_transform, crs=dem_crs)

    tmp_thalwegs = thalwegs_path.with_name(f"{thalwegs_path.name}.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_thalwegs.to_file(tmp_thalwegs, driver="GPKG")
    os.replace(tmp_thalwegs, thalwegs_path)

    tmp_ridges = ridges_path.with_name(f"{ridges_path.name}.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_ridges.to_file(tmp_ridges, driver="GPKG")
    os.replace(tmp_ridges, ridges_path)

    # 6. Update manifest.json
    manifest_data = {}
    if manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
        except Exception:
            manifest_data = {}

    manifest_data["department_code"] = str(dept_code)
    manifest_data["config_hash"] = cfg_hash
    manifest_data["built_at"] = datetime.datetime.now(datetime.UTC).isoformat()
    manifest_data["dem"] = {
        "source": str(source_p),
        "source_sig": source_sig,
        "bounds_2154": list(bbox_2154) if bbox_2154 else None,
        "slope_file": "dem/slope.tif",
        "aspect_file": "dem/aspect.tif",
        "thalwegs_file": "dem/thalwegs.gpkg",
        "ridges_file": "dem/ridges.gpkg",
        "thalwegs_count": len(gdf_thalwegs),
        "ridges_count": len(gdf_ridges),
    }

    tmp_manifest = manifest_path.with_name(f"manifest.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    os.replace(tmp_manifest, manifest_path)

    return {
        "slope": slope_path,
        "aspect": aspect_path,
        "thalwegs": thalwegs_path,
        "ridges": ridges_path,
        "manifest": manifest_path,
        "skipped": False,
    }


def get_department_bbox_2154(
    dept_code_or_name: str,
    osm_dir: Path | str | None = None,
) -> tuple[float, float, float, float] | None:
    """Infer département bounding box in EPSG:2154 from OSM layer (A-5, FR-20)."""
    if osm_dir is None:
        cfg = load_config()
        osm_dir = Path(cfg.paths.osm_dir)
    else:
        osm_dir = Path(osm_dir)

    if not osm_dir.exists():
        return None

    dept_names = {
        "11": "aude",
        "83": "var",
    }
    target_name = dept_names.get(str(dept_code_or_name).lower(), str(dept_code_or_name).lower())
    target_dir = osm_dir / target_name
    if not target_dir.exists():
        matching = [d for d in osm_dir.iterdir() if d.is_dir() and target_name in d.name.lower()]
        if matching:
            target_dir = matching[0]
        else:
            return None

    road_files = list(target_dir.glob("display_roads*.geojson"))
    if not road_files:
        road_files = list(target_dir.glob("display_*.geojson"))
    if not road_files:
        return None

    latest_file = sorted(road_files)[-1]
    import pyogrio

    info = pyogrio.read_info(latest_file)
    b = info["total_bounds"]
    tr = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)
    minx, miny = tr.transform(b[0], b[1])
    maxx, maxy = tr.transform(b[2], b[3])
    return (float(minx), float(miny), float(maxx), float(maxy))

