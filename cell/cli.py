"""Command-line interface for the Wildfire Planning Cell Assistant.

Provides utilities for inspecting configuration, building caches, and testing.
"""

from __future__ import annotations

import json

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
    from cell.layers.cache import build_dept_cache

    build_dept_cache(dept, step, force, log=click.echo)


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
