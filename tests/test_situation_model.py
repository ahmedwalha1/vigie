"""Tests for Situation Object, Finding model, and severity classification (T-17; FR-27, FR-35, A-4)."""

import json
from pathlib import Path

import pytest

from cell.config import SeverityThresholds
from cell.situation.model import (
    Finding,
    GeometryRef,
    SituationObject,
    determine_severity,
    export_situation_schema,
)


@pytest.mark.parametrize(
    ("eta_min", "evac_window_min", "expected"),
    [
        # Standard ETA thresholds (A-4)
        (40.0, None, "critical"),
        (60.0, None, "critical"),
        (60.1, None, "high"),
        (120.0, None, "high"),
        (180.0, None, "high"),
        (180.1, None, "medium"),
        (300.0, None, "medium"),
        (360.0, None, "medium"),
        (360.1, None, "low"),
        (500.0, None, "low"),
        (None, None, "low"),
        # Sensitive site evacuation window overrides
        (120.0, -5.0, "critical"),  # Already too late -> critical
        (200.0, 15.0, "high"),  # Tight evacuation window (<= 30 min) -> high
        (250.0, 60.0, "medium"),  # ETA 250 min -> medium
    ],
)
def test_severity_determination_table(
    eta_min: float | None,
    evac_window_min: float | None,
    expected: str,
) -> None:
    """Verify severity table according to A-4 rules."""
    sev = determine_severity(eta_min, SeverityThresholds(), evac_window_min=evac_window_min)
    assert sev == expected


def test_severity_reads_thresholds_from_config() -> None:
    """Bands and the evacuation window come from config, not code."""
    t = SeverityThresholds(critical_eta_min=30.0, high_eta_min=90.0, medium_eta_min=120.0, evac_high_window_min=10.0)
    assert determine_severity(45.0, t) == "high"
    assert determine_severity(100.0, t) == "medium"
    assert determine_severity(200.0, t, evac_window_min=20.0) == "low"
    assert determine_severity(200.0, t, evac_window_min=10.0) == "high"


def test_situation_model_and_findings_aggregation() -> None:
    """Test SituationObject instantiation and aggregation of findings."""
    f1 = Finding(
        id="exp:school:1",
        kind="exposure",
        severity="critical",
        eta_min=40.0,
        evac_window_min=-5.0,
        title="École Les Pins menacée",
        geometry_ref=GeometryRef(type="point", osm_id="way/101"),
    )

    f2 = Finding(
        id="access:cut:1",
        kind="road_cut",
        severity="high",
        eta_min=90.0,
        title="Route D123 coupée",
        geometry_ref=GeometryRef(type="linestring", osm_id="way/201"),
    )

    sit = SituationObject(
        schema_version="1.0",
        scenario_id="default",
        config_hash="abc1234",
        exposure=[f1],
    )
    sit.access.roads_cut.append(f2)

    all_f = sit.all_findings()
    assert len(all_f) == 2
    assert all_f[0].id == "exp:school:1"
    assert all_f[1].id == "access:cut:1"


def test_export_situation_schema(tmp_path: Path) -> None:
    """Test JSON Schema export (FR-27)."""
    target = tmp_path / "situation.schema.json"
    exported = export_situation_schema(target)
    assert exported.exists()

    with open(exported, encoding="utf-8") as f:
        schema = json.load(f)

    assert "properties" in schema
    assert "exposure" in schema["properties"]
    assert "access" in schema["properties"]
    assert "terrain" in schema["properties"]
    assert "fuel" in schema["properties"]
    assert "weather" in schema["properties"]
    assert "data_gaps" in schema["properties"]
