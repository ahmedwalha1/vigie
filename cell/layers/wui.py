"""Wildland-Urban Interface (WUI / ZAI) derivation from building-fuel adjacency (F-3; FR-18, A-7).

Derives WUI polygons using configured buffers (inner 50m, outer 100m per A-7)
between buildings and flammable fuel continuity patches.
"""

from __future__ import annotations

import datetime
import json
import os
import uuid
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

from cell.config import compute_config_hash, load_config


def classify_wui_buildings(
    buildings: gpd.GeoDataFrame,
    fuel_patches: gpd.GeoDataFrame,
    buffer_inner_m: float = 50.0,
    buffer_outer_m: float = 100.0,
) -> gpd.GeoDataFrame:
    """Classify buildings by their proximity to flammable fuel patches (FR-18, A-7).

    Returns a copy of buildings with added columns:
        fuel_distance_m: float (distance to nearest fuel patch in meters)
        wui_status: 'inner' (<= buffer_inner_m), 'outer' (<= buffer_outer_m), or 'none'
    """
    if len(buildings) == 0:
        res = buildings.copy()
        res["fuel_distance_m"] = []
        res["wui_status"] = []
        return res

    res = buildings.copy()
    if len(fuel_patches) == 0:
        res["fuel_distance_m"] = 999999.0
        res["wui_status"] = "none"
        return res

    # Ensure projected CRS
    if res.crs is None:
        res.set_crs("EPSG:2154", inplace=True)
    elif res.crs.to_string() != "EPSG:2154":
        res = res.to_crs("EPSG:2154")

    if fuel_patches.crs is None:
        fuel_patches = fuel_patches.set_crs("EPSG:2154")
    elif fuel_patches.crs.to_string() != "EPSG:2154":
        fuel_patches = fuel_patches.to_crs("EPSG:2154")

    # Spatial query with outer buffer
    buffered_outer = res.geometry.buffer(buffer_outer_m)
    candidates = gpd.sjoin(
        gpd.GeoDataFrame({"geometry": buffered_outer, "orig_idx": res.index}, crs="EPSG:2154"),
        fuel_patches[["geometry"]],
        how="left",
        predicate="intersects",
    )

    indices_near_fuel = set(candidates.dropna(subset=["index_right"])["orig_idx"].unique())

    fuel_distances: list[float] = []
    wui_statuses: list[str] = []

    # Calculate exact distance for candidates within outer buffer
    for idx, row in res.iterrows():
        if idx not in indices_near_fuel:
            fuel_distances.append(999999.0)
            wui_statuses.append("none")
            continue

        b_geom = row.geometry
        # Calculate min distance to overlapping or nearby fuel patches
        candidate_fuel_idx = candidates[candidates["orig_idx"] == idx]["index_right"].dropna().astype(int)
        nearby_fuels = fuel_patches.loc[candidate_fuel_idx]

        min_d = float(nearby_fuels.distance(b_geom).min())
        fuel_distances.append(round(min_d, 2))

        if min_d <= buffer_inner_m:
            wui_statuses.append("inner")
        elif min_d <= buffer_outer_m:
            wui_statuses.append("outer")
        else:
            wui_statuses.append("none")

    res["fuel_distance_m"] = fuel_distances
    res["wui_status"] = wui_statuses
    return res


def derive_wui_polygons(
    buildings: gpd.GeoDataFrame,
    fuel_patches: gpd.GeoDataFrame,
    buffer_inner_m: float = 50.0,
    buffer_outer_m: float = 100.0,
) -> gpd.GeoDataFrame:
    """Derive cohesive WUI zones around buildings adjacent to flammable fuel (FR-18).

    Produces two levels of WUI zones:
    - 'inner' zones: 50m buffer around buildings with fuel contact <= 50m
    - 'outer' zones: 100m buffer around buildings with fuel contact <= 100m

    Overlapping buffers are dissolved into contiguous tactical interface zones.
    """
    classified = classify_wui_buildings(
        buildings=buildings,
        fuel_patches=fuel_patches,
        buffer_inner_m=buffer_inner_m,
        buffer_outer_m=buffer_outer_m,
    )

    inner_buildings = classified[classified["wui_status"] == "inner"]
    outer_buildings = classified[classified["wui_status"].isin(["inner", "outer"])]

    records: list[dict[str, Any]] = []

    # 1. Inner WUI zones (50m)
    if len(inner_buildings) > 0:
        inner_buf = inner_buildings.geometry.buffer(buffer_inner_m)
        merged_inner = unary_union(inner_buf)
        geoms_inner = [merged_inner] if isinstance(merged_inner, Polygon) else (
            list(merged_inner.geoms) if isinstance(merged_inner, MultiPolygon) else []
        )
        for i, poly in enumerate(geoms_inner):
            bldg_cnt = int(inner_buildings.intersects(poly).sum())
            area_ha = round(float(poly.area / 10000.0), 3)
            records.append({
                "wui_id": f"wui_inner_{i + 1}",
                "zone_type": "inner",
                "buffer_m": buffer_inner_m,
                "building_count": bldg_cnt,
                "area_ha": area_ha,
                "geometry": poly,
            })

    # 2. Outer WUI zones (100m)
    if len(outer_buildings) > 0:
        outer_buf = outer_buildings.geometry.buffer(buffer_outer_m)
        merged_outer = unary_union(outer_buf)
        geoms_outer = [merged_outer] if isinstance(merged_outer, Polygon) else (
            list(merged_outer.geoms) if isinstance(merged_outer, MultiPolygon) else []
        )
        for i, poly in enumerate(geoms_outer):
            bldg_cnt = int(outer_buildings.intersects(poly).sum())
            area_ha = round(float(poly.area / 10000.0), 3)
            records.append({
                "wui_id": f"wui_outer_{i + 1}",
                "zone_type": "outer",
                "buffer_m": buffer_outer_m,
                "building_count": bldg_cnt,
                "area_ha": area_ha,
                "geometry": poly,
            })

    if not records:
        return gpd.GeoDataFrame(
            columns=["wui_id", "zone_type", "buffer_m", "building_count", "area_ha", "geometry"],
            crs="EPSG:2154",
        )

    return gpd.GeoDataFrame(records, crs="EPSG:2154")


def build_wui_cache(
    dept_code: str,
    cache_dir: Path | str | None = None,
    force: bool = False,
) -> Path:
    """Build and cache WUI layer for a département (FR-18, FR-20)."""
    cfg = load_config()
    data_root = os.environ.get("CELL_DATA_DIR", "data")

    if cache_dir is None:
        dept_cache_dir = Path(data_root) / "cache" / str(dept_code)
    else:
        dept_cache_dir = Path(cache_dir) / str(dept_code)

    bldg_path = dept_cache_dir / "osm" / "buildings.gpkg"
    continuity_path = dept_cache_dir / "fuel" / "continuity.gpkg"
    out_dir = dept_cache_dir / "wui"
    out_dir.mkdir(parents=True, exist_ok=True)
    wui_path = out_dir / "wui.gpkg"
    manifest_path = dept_cache_dir / "manifest.json"

    cfg_hash = compute_config_hash(cfg)

    # Check cache idempotence
    if not force and manifest_path.exists() and wui_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
            if manifest_data.get("config_hash") == cfg_hash and "wui" in manifest_data:
                return wui_path
        except Exception:
            pass

    if not bldg_path.exists():
        raise FileNotFoundError(f"Buildings cache not found: {bldg_path}")
    if not continuity_path.exists():
        raise FileNotFoundError(f"Fuel continuity cache not found: {continuity_path}")

    gdf_buildings = gpd.read_file(bldg_path)
    gdf_fuel = gpd.read_file(continuity_path)

    buf_inner = cfg.thresholds.wui.buffer_inner_m
    buf_outer = cfg.thresholds.wui.buffer_outer_m

    gdf_wui = derive_wui_polygons(
        buildings=gdf_buildings,
        fuel_patches=gdf_fuel,
        buffer_inner_m=buf_inner,
        buffer_outer_m=buf_outer,
    )

    tmp_wui = wui_path.with_name(f"wui.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_wui.to_file(tmp_wui, layer="wui", driver="GPKG")
    os.replace(tmp_wui, wui_path)

    # Update manifest
    manifest_data = {}
    if manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
        except Exception:
            manifest_data = {}

    manifest_data["config_hash"] = cfg_hash
    manifest_data["updated_at"] = datetime.datetime.now(datetime.UTC).isoformat()
    manifest_data["wui"] = {
        "polygon_count": len(gdf_wui),
        "inner_count": int(sum(gdf_wui["zone_type"] == "inner")),
        "outer_count": int(sum(gdf_wui["zone_type"] == "outer")),
        "buffer_inner_m": buf_inner,
        "buffer_outer_m": buf_outer,
    }

    tmp_manifest = manifest_path.with_name(f"manifest.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    os.replace(tmp_manifest, manifest_path)

    return wui_path
