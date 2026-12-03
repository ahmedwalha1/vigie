"""Tests for IncidentStore, ID validation, security traversal, and CLI demo-eta (T-8; FR-59)."""

from pathlib import Path

import geopandas as gpd
import pytest
from click.testing import CliRunner

from cell.cli import cli
from cell.incident.validate import validate_incident
from cell.store import (
    IncidentNotFoundError,
    IncidentStore,
    InvalidIncidentIdError,
    validate_incident_id,
)


@pytest.fixture
def circle_12_validated():
    """Validated 12-step synthetic circle fire fixture."""
    p = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    return validate_incident(p)


def test_validate_incident_id():
    """Verify 32-hex ID validation and rejection of invalid / traversal strings (FR-59)."""
    valid_id = "0123456789abcdef0123456789abcdef"
    assert validate_incident_id(valid_id) == valid_id

    # Rejection of traversal attempts
    invalid_ids = [
        "../traversal",
        "../../etc/passwd",
        "0123456789abcdef0123456789abcde",  # 31 chars
        "0123456789abcdef0123456789abcdef0",  # 33 chars
        "0123456789ABCDEF0123456789ABCDEF",  # uppercase
        "0123456789abcdef0123456789abcdeg",  # non-hex 'g'
        "/root/escape",
        "",
        "   ",
        "0123456789abcdef0123456789abcdef/sub",
    ]
    for bad_id in invalid_ids:
        with pytest.raises(InvalidIncidentIdError):
            validate_incident_id(bad_id)


def test_incident_store_crud(tmp_path: Path, circle_12_validated):
    """Verify create, get, list, rename, delete in IncidentStore (FR-59)."""
    store = IncidentStore(base_dir=tmp_path / "incidents")

    # 1. Create incident
    src_file = Path("fixtures/synthetic/fires/circle_12_cumulative.geojson")
    inc = store.create(
        name="Test Fire Rebaute",
        departement="11",
        validated=circle_12_validated,
        source_path=src_file,
        created_by="alice",
    )

    assert inc.created_by == "alice"
    assert store.get(inc.id).created_by == "alice"  # persisted for the profile's "my fires"
    assert inc.id is not None
    assert len(inc.id) == 32
    assert inc.name == "Test Fire Rebaute"
    assert inc.departement == "11"
    assert inc.polygons_semantics == "cumulative"
    assert inc.n_steps == 12

    # Check files on disk
    inc_dir = store.get_incident_dir(inc.id)
    assert (inc_dir / "incident.json").exists()
    assert (inc_dir / "validation.json").exists()
    assert (inc_dir / "polygons.gpkg").exists()
    assert (inc_dir / "source" / src_file.name).exists()

    # Verify GPKG layers
    assert len(gpd.read_file(inc_dir / "polygons.gpkg", layer="steps")) == 12
    assert len(gpd.read_file(inc_dir / "polygons.gpkg", layer="cumulative")) == 12

    # 2. Get incident
    fetched = store.get(inc.id)
    assert fetched.id == inc.id
    assert fetched.name == "Test Fire Rebaute"

    # 3. List incidents
    inc_list = store.list()
    assert len(inc_list) == 1
    assert inc_list[0].id == inc.id

    # 4. Rename incident
    renamed = store.rename(inc.id, "Renamed Fire Rebaute")
    assert renamed.name == "Renamed Fire Rebaute"
    assert store.get(inc.id).name == "Renamed Fire Rebaute"

    # Invalid names rejected
    with pytest.raises(ValueError):
        store.rename(inc.id, "")
    with pytest.raises(ValueError):
        store.rename(inc.id, "a" * 121)

    # 5. Delete incident
    store.delete(inc.id)
    assert not inc_dir.exists()
    assert len(store.list()) == 0

    with pytest.raises(IncidentNotFoundError):
        store.get(inc.id)
    with pytest.raises(IncidentNotFoundError):
        store.delete(inc.id)


def test_path_traversal_rejection(tmp_path: Path):
    """Verify store methods reject path traversal attempts (FR-59)."""
    store = IncidentStore(base_dir=tmp_path / "incidents")

    traversal_ids = [
        "../outside",
        "../../etc/passwd",
        "/absolute/path/0123456789abcdef0123456789abcdef",
    ]
    for tid in traversal_ids:
        with pytest.raises(InvalidIncidentIdError):
            store.get(tid)
        with pytest.raises(InvalidIncidentIdError):
            store.rename(tid, "new")
        with pytest.raises(InvalidIncidentIdError):
            store.delete(tid)


def test_cli_demo_eta(tmp_path: Path):
    """Verify CLI demo-eta prints valid ETA for points reached and unreached (F-10; FR-59)."""
    runner = CliRunner()
    # first 3 of 12 steps (radius <= 12.9 km): same checks, ~0.1 s per ToA instead of ~7 s (NFR-5)
    file_path = str(tmp_path / "circle_3.geojson")
    gpd.read_file("fixtures/synthetic/fires/circle_12_cumulative.geojson").iloc[:3].to_file(file_path, driver="GeoJSON")

    # Fire centre: EPSG:2154 (650000, 6250000) = lon 2.383659, lat 43.347388; inside the first polygon (ETA 10 min)
    result = runner.invoke(cli, [
        "demo-eta",
        file_path,
        "--lon", "2.383659",
        "--lat", "43.347388",
        "--resolution", "50.0",
    ])
    assert result.exit_code == 0
    assert "Incident validated: 3 steps" in result.output
    assert "ETA (Arrival Time): 10.0 min after t0" in result.output

    # Point far away outside fire bounds (e.g. lon=0.0, lat=40.0)
    result_far = runner.invoke(cli, [
        "demo-eta",
        file_path,
        "--lon", "0.0",
        "--lat", "40.0",
        "--resolution", "50.0",
    ])
    assert result_far.exit_code == 0
    assert "Non atteint / unreached" in result_far.output
