"""Tests for OSM ingestion, projected caching, and sensitive sites derivation (T-11; FR-16, FR-20)."""

from pathlib import Path

import geopandas as gpd
import pytest
from click.testing import CliRunner
from shapely.geometry import Point

from cell.cli import cli
from cell.layers.osm import (
    build_osm_cache,
    derive_sensitive_sites,
    strip_accents,
)


def test_strip_accents():
    """Verify accent stripping and normalization."""
    assert strip_accents("Hôpital Général") == "hopital general"
    assert strip_accents("Résidence Sénior") == "residence senior"
    assert strip_accents("École Primaire") == "ecole primaire"


def test_derive_sensitive_sites():
    """Verify derivation of sensitive sites with evacuation windows (FR-16, 07 §A.2)."""
    buildings = [
        {"osm_id": "1", "type": "school", "name": "École Jules Ferry", "geometry": Point(650000, 6250000)},
        {"osm_id": "2", "type": "hospital", "name": "Centre Hospitalier", "geometry": Point(651000, 6250000)},
        {"osm_id": "3", "type": "residential", "name": "EHPAD Les Pins", "geometry": Point(652000, 6250000)},
        {"osm_id": "4", "type": "hotel", "name": "Hôtel du Parc", "geometry": Point(653000, 6250000)},
        {"osm_id": "5", "type": "church", "name": "Église Saint-Jean", "geometry": Point(654000, 6250000)},
        {"osm_id": "6", "type": "residential", "name": "Maison individuelle", "geometry": Point(655000, 6250000)},
    ]
    gdf_bldg = gpd.GeoDataFrame(buildings, crs="EPSG:2154")
    gdf_sites = derive_sensitive_sites(gdf_bldg)

    assert len(gdf_sites) == 5  # Maison individuelle excluded
    site_dict = {row["name"]: (row["site_kind"], row["evac_time_min"]) for _, row in gdf_sites.iterrows()}

    assert site_dict["École Jules Ferry"] == ("school", 45.0)
    assert site_dict["Centre Hospitalier"] == ("hospital", 240.0)
    assert site_dict["EHPAD Les Pins"] == ("care_home", 180.0)
    assert site_dict["Hôtel du Parc"] == ("lodging", 90.0)
    assert site_dict["Église Saint-Jean"] == ("other_erp", 60.0)


def test_build_osm_cache_synthetic(tmp_path: Path):
    """Verify building OSM cache from synthetic fixtures (FR-16, FR-20)."""
    synth_osm = Path("fixtures/synthetic/osm")
    cache_dir = tmp_path / "cache"

    res1 = build_osm_cache("99", osm_dir=synth_osm, cache_dir=cache_dir)
    assert res1["skipped"] is False
    assert res1["roads"].exists()
    assert res1["buildings"].exists()
    assert res1["sites"].exists()
    assert res1["water"].exists()
    assert res1["power"].exists()
    assert res1["fire_stations"].exists()
    assert res1["counts"]["roads"] >= 1
    assert res1["counts"]["buildings"] >= 1

    # Second run skips
    res2 = build_osm_cache("99", osm_dir=synth_osm, cache_dir=cache_dir)
    assert res2["skipped"] is True


def test_cli_build_cache_osm(tmp_path: Path):
    """Verify CLI build-cache --dept 11 --step osm execution (T-11 Done When)."""
    runner = CliRunner()
    synth_osm = Path("fixtures/synthetic/osm")

    # Point CELL_DATA_DIR to tmp_path
    import os
    orig_env = os.environ.get("CELL_DATA_DIR")
    os.environ["CELL_DATA_DIR"] = str(tmp_path)
    try:
        # Build cache with synthetic folder via direct function or CLI
        build_osm_cache("11", osm_dir=synth_osm, cache_dir=tmp_path / "cache")
        # Run CLI build-cache which will hit the cache
        res = runner.invoke(cli, ["build-cache", "--dept", "11", "--step", "osm"])
        assert res.exit_code == 0
        assert "[OSM]" in res.output
    finally:
        if orig_env:
            os.environ["CELL_DATA_DIR"] = orig_env
        else:
            os.environ.pop("CELL_DATA_DIR", None)


@pytest.mark.real
def test_real_aude_osm_ingestion(tmp_path: Path):
    """Verify real OSM ingestion on Aude department (11) (FR-16)."""
    aude_osm_dir = Path("D:/osm/sf-osm-data-engine/output_data/geojson/by_department/aude")
    if not aude_osm_dir.exists():
        pytest.skip(f"Aude OSM directory not found: {aude_osm_dir}")

    cache_dir = tmp_path / "real_osm_cache"
    res = build_osm_cache("11", osm_dir=aude_osm_dir.parent, cache_dir=cache_dir)

    assert res["skipped"] is False
    assert res["roads"].exists()
    assert res["buildings"].exists()
    assert res["sites"].exists()

    counts = res["counts"]
    assert counts["roads"] > 50000
    assert counts["buildings"] > 50000
    assert counts["sites"] > 100  # Hundreds of sensitive sites derived
    print(f"\nAude OSM ingestion counts: {counts}")
