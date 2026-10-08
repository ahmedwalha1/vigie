"""Command-line interface for the Wildfire Planning Cell Assistant.

Provides utilities for inspecting configuration, building caches, and testing.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import click
import yaml

from cell.config import compute_config_hash, load_config


@click.group()
def cli() -> None:
    """Wildfire Planning Cell Assistant CLI."""


@cli.command("show-config")
@click.option("--config-file", "-c", type=click.Path(exists=True), help="Path to config file.")
@click.option("--as-json", is_flag=True, help="Print configuration as JSON.")
def show_config(config_file: str | None, as_json: bool) -> None:
    """Show effective configuration and its deterministic SHA-256 hash."""
    cfg = load_config(config_file)
    cfg_dict = cfg.model_dump(mode="json")
    cfg_hash = compute_config_hash(cfg)

    if as_json:
        output = {"config": cfg_dict, "config_hash": cfg_hash}
        click.echo(json.dumps(output, indent=2))
    else:
        click.echo("--- Effective Configuration ---")
        click.echo(yaml.dump(cfg_dict, sort_keys=False))
        click.echo(f"Config Hash (SHA-256): {cfg_hash}")


@cli.command("build-cache")
@click.option("--dept", required=True, help="Département code (e.g., '11', '83').")
@click.option("--step", default="all", help="Step to build (dem, fuel, osm, all).")
@click.option("--force", is_flag=True, help="Force rebuilding even if cache is up-to-date.")
def build_cache(dept: str, step: str, force: bool) -> None:
    """Build local static layers cache for a département (FR-20)."""
    cfg = load_config()
    step_lower = step.lower()

    if step_lower in ("dem", "all"):
        click.echo(f"Building DEM cache for département {dept}...")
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
            click.echo(f"[DEM] Cache hit for département {dept} (skipped).")
        else:
            click.echo(f"[DEM] Cache built successfully for département {dept}.")

    if step_lower in ("fuel", "all"):
        click.echo(f"Building Fuel cache for département {dept}...")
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
            click.echo(f"[Fuel] Cache hit for département {dept} (skipped).")
        else:
            click.echo(f"[Fuel] Cache built for département {dept}.")
            click.echo(f"  Class shares: {res_fuel['class_shares']}")
            click.echo(f"  Overlaps: {res_fuel['overlap_pct']}%")

    if step_lower in ("osm", "all"):
        click.echo(f"Building OSM cache for département {dept}...")
        from cell.layers.osm import build_osm_cache

        res_osm = build_osm_cache(
            dept_code=dept,
            osm_dir=cfg.paths.osm_dir,
            force=force,
        )
        if res_osm.get("skipped"):
            click.echo(f"[OSM] Cache hit for département {dept} (skipped).")
        else:
            click.echo(f"[OSM] Cache built for département {dept}.")
            for layer_name, cnt in res_osm.get("counts", {}).items():
                click.echo(f"  {layer_name}: {cnt} features")

    if step_lower in ("graph", "all"):
        click.echo(f"Building road graph cache for département {dept}...")
        from cell.layers.roadgraph import build_road_graph_cache

        data_root = os.environ.get("CELL_DATA_DIR", "data")
        roads_file = Path(data_root) / "cache" / str(dept) / "osm" / "roads.gpkg"
        bldg_file = Path(data_root) / "cache" / str(dept) / "osm" / "buildings.gpkg"

        if not roads_file.exists():
            click.echo("  roads.gpkg missing, building OSM cache first...")
            from cell.layers.osm import build_osm_cache
            build_osm_cache(dept, osm_dir=cfg.paths.osm_dir)

        res_graph = build_road_graph_cache(
            dept_code=dept,
            roads_source=roads_file,
            buildings_source=bldg_file if bldg_file.exists() else None,
            force=force,
        )
        if res_graph.get("skipped"):
            click.echo(f"[Graph] Cache hit for département {dept} (skipped).")
        else:
            click.echo(f"[Graph] Road graph built for département {dept}.")
            stats = res_graph.get("stats", {})
            click.echo(f"  Truck usable edges: {stats.get('truck_usable_roads')}")
            click.echo(f"  Dead ends: {stats.get('dead_ends_count')}")
            click.echo(f"  Single access zones: {stats.get('single_access_count')}")

    if step_lower in ("wui", "all"):
        click.echo(f"Building WUI cache for département {dept}...")
        from cell.layers.wui import build_wui_cache

        data_root = os.environ.get("CELL_DATA_DIR", "data")
        bldg_file = Path(data_root) / "cache" / str(dept) / "osm" / "buildings.gpkg"
        fuel_file = Path(data_root) / "cache" / str(dept) / "fuel" / "continuity.gpkg"

        if not bldg_file.exists():
            click.echo("  buildings.gpkg missing, building OSM cache first...")
            from cell.layers.osm import build_osm_cache
            build_osm_cache(dept, osm_dir=cfg.paths.osm_dir)

        if not fuel_file.exists():
            click.echo("  continuity.gpkg missing, cannot build WUI without fuel layer.")
        else:
            wui_out = build_wui_cache(dept_code=dept, force=force)
            click.echo(f"[WUI] WUI cache built: {wui_out}")

    if step_lower not in ("dem", "fuel", "osm", "graph", "wui", "all"):
        raise NotImplementedError(f"Cache step '{step}' is not yet implemented.")






@cli.command("demo-eta")
@click.argument("polygon_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--lon", required=True, type=float, help="Longitude in WGS84 (EPSG:4326).")
@click.option("--lat", required=True, type=float, help="Latitude in WGS84 (EPSG:4326).")
@click.option("--resolution", default=25.0, type=float, help="Grid resolution in meters.")
def demo_eta(polygon_file: str, lon: float, lat: float, resolution: float) -> None:
    """Compute ETA (Time of Arrival) for a point from a wildfire polygon file (FR-8, FR-9)."""
    from shapely.geometry import Point

    from cell.incident.toa import compute_toa
    from cell.incident.validate import validate_incident

    click.echo(f"Validating fire simulation: {polygon_file}")
    validated = validate_incident(polygon_file)
    click.echo(
        f"Incident validated: {validated.n_steps} steps, "
        f"semantics: {validated.semantics}, duration: {validated.duration_min:.1f} min"
    )

    click.echo(f"Computing ToA raster surface ({resolution} m resolution)...")
    toa_grid = compute_toa(validated, resolution_m=resolution)

    target_pt = Point(lon, lat)
    res = toa_grid.arrival_time(target_pt, crs="EPSG:4326")

    click.echo("--- Result ---")
    click.echo(f"Point: lon={lon:.6f}, lat={lat:.6f}")
    if res.first_contact is not None:
        hours = int(res.first_contact // 60)
        mins = int(round(res.first_contact % 60))
        click.echo(
            f"ETA (Arrival Time): {res.first_contact:.1f} min after t0 "
            f"({hours:02d}h{mins:02d})"
        )
    else:
        click.echo("ETA (Arrival Time): Non atteint / unreached")


@cli.command("export-schema")
@click.option("--output", "-o", default="docs/situation.schema.json", help="Output path for JSON schema.")
def export_schema(output: str) -> None:
    """Export the Situation Object JSON Schema (FR-27)."""
    from cell.situation.model import export_situation_schema

    out_path = export_situation_schema(output)
    click.echo(f"Exported Situation Object JSON Schema to {out_path}")


@cli.command("build")
@click.argument("incident_id")
@click.option("--force", is_flag=True, help="Force rebuild even if cache matches.")
def build_cmd(incident_id: str, force: bool) -> None:
    """Build Situation Object and orchestrate all analyses for an incident (FR-36)."""
    from cell.situation.builder import build_situation

    click.echo(f"Building situation for incident {incident_id}...")
    sit = build_situation(incident_id=incident_id, force=force)
    findings = sit.all_findings()
    click.echo(f"Situation built successfully: {len(findings)} total findings.")


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
