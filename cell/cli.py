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
def build_cache(dept: str, step: str) -> None:
    """Build local static layers cache for a département."""
    click.echo(f"Building cache for département {dept} (step: {step})...")
    raise NotImplementedError("Cache building will be implemented in Phase 2.")


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
