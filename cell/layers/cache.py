"""Build every static layer cache of a département (DEM, fuel, OSM, road graph, WUI): CLI `build-cache` and new fires (FR-20)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from cell.config import dept_cache_path, load_config

STEPS = ("dem", "fuel", "osm", "graph", "wui")
# one output per step: a step whose file is missing is (re)built at the next fire in that département
_OUTPUT = {"dem": "dem/slope.tif", "fuel": "fuel/fuel.tif", "osm": "osm/roads.gpkg", "graph": "graph/roads.pkl", "wui": "wui/wui.gpkg"}


def missing_steps(dept: str, cache_dir: str | Path | None = None) -> list[str]:
    """Cache steps of `dept` not built yet."""
    root = dept_cache_path(dept, cache_dir)
    return [s for s in STEPS if not (root / _OUTPUT[s]).exists()]


def build_dept_cache(dept: str, step: str = "all", force: bool = False, log: Callable[[str], object] = print) -> None:
    """Build the cache of `dept` for one step or all. With "all", a failing step (e.g. NAS unreachable) does not stop
    the others; RuntimeError lists the failed ones at the end."""
    if step.lower() != "all":
        _build_step(dept, step, force, log)
        return
    failed: list[str] = []
    for s in STEPS:
        try:
            _build_step(dept, s, force, log)
        except Exception as e:
            log(f"[{s}] failed: {e}")
            failed.append(f"{s} ({e})")
    if failed:
        raise RuntimeError("étapes non construites : " + " ; ".join(failed))


def _build_step(dept: str, step: str, force: bool, log: Callable[[str], object]) -> None:
    cfg = load_config()
    step_lower = step.lower()

    if step_lower in ("dem", "all"):
        log(f"Building DEM cache for département {dept}...")
        from cell.layers.terrain import build_terrain_cache, get_department_bbox_2154

        dem_source = cfg.paths.dem
        bbox = get_department_bbox_2154(dept, cfg.paths.osm_dir)
        res = build_terrain_cache(
            dept_code=dept,
            dem_source_path=dem_source,
            bbox_2154=bbox,
            force=force,
            config=cfg,
        )
        if res.get("skipped"):
            log(f"[DEM] Cache hit for département {dept} (skipped).")
        else:
            log(f"[DEM] Cache built successfully for département {dept}.")

    if step_lower in ("fuel", "all"):
        log(f"Building Fuel cache for département {dept}...")
        from cell.layers.fuel import build_fuel_cache
        from cell.layers.terrain import get_department_bbox_2154

        veg_sources = {k: v.raster for k, v in cfg.paths.vegetation.items()}
        bbox = get_department_bbox_2154(dept, cfg.paths.osm_dir)
        res_fuel = build_fuel_cache(
            dept_code=dept,
            vegetation_sources=veg_sources,
            canopy_height_source=cfg.paths.canopy_height,
            bbox_2154=bbox,
            force=force,
        )
        if res_fuel.get("skipped"):
            log(f"[Fuel] Cache hit for département {dept} (skipped).")
        else:
            log(f"[Fuel] Cache built for département {dept}.")
            log(f"  Class shares: {res_fuel['class_shares']}")
            log(f"  Overlaps: {res_fuel['overlap_pct']}%")

    if step_lower in ("osm", "all"):
        log(f"Building OSM cache for département {dept}...")
        from cell.layers.osm import build_osm_cache

        res_osm = build_osm_cache(
            dept_code=dept,
            osm_dir=cfg.paths.osm_dir,
            force=force,
        )
        if res_osm.get("skipped"):
            log(f"[OSM] Cache hit for département {dept} (skipped).")
        else:
            log(f"[OSM] Cache built for département {dept}.")
            for layer_name, cnt in res_osm.get("counts", {}).items():
                log(f"  {layer_name}: {cnt} features")

    if step_lower in ("graph", "all"):
        log(f"Building road graph cache for département {dept}...")
        from cell.layers.roadgraph import build_road_graph_cache

        roads_file = dept_cache_path(dept) / "osm" / "roads.gpkg"
        bldg_file = dept_cache_path(dept) / "osm" / "buildings.gpkg"

        if not roads_file.exists():
            log("  roads.gpkg missing, building OSM cache first...")
            from cell.layers.osm import build_osm_cache
            build_osm_cache(dept, osm_dir=cfg.paths.osm_dir)

        res_graph = build_road_graph_cache(
            dept_code=dept,
            roads_source=roads_file,
            buildings_source=bldg_file if bldg_file.exists() else None,
            force=force,
        )
        if res_graph.get("skipped"):
            log(f"[Graph] Cache hit for département {dept} (skipped).")
        else:
            log(f"[Graph] Road graph built for département {dept}.")
            stats = res_graph.get("stats", {})
            log(f"  Truck usable edges: {stats.get('truck_usable_roads')}")
            log(f"  Dead ends: {stats.get('dead_ends_count')}")
            log(f"  Single access zones: {stats.get('single_access_count')}")

    if step_lower in ("wui", "all"):
        log(f"Building WUI cache for département {dept}...")
        from cell.layers.wui import build_wui_cache

        bldg_file = dept_cache_path(dept) / "osm" / "buildings.gpkg"
        fuel_file = dept_cache_path(dept) / "fuel" / "continuity.gpkg"

        if not bldg_file.exists():
            log("  buildings.gpkg missing, building OSM cache first...")
            from cell.layers.osm import build_osm_cache
            build_osm_cache(dept, osm_dir=cfg.paths.osm_dir)

        if not fuel_file.exists():
            log("  continuity.gpkg missing, cannot build WUI without fuel layer.")
        else:
            wui_out = build_wui_cache(dept_code=dept, force=force)
            log(f"[WUI] WUI cache built: {wui_out}")

    if step_lower not in ("dem", "fuel", "osm", "graph", "wui", "all"):
        raise NotImplementedError(f"Cache step '{step}' is not yet implemented.")
