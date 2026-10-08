"""Tests for Doctrine Trigger Engine and rules.yaml (T-26; FR-41, FR-42, FR-43, AC F-6)."""

import json
from pathlib import Path

from cell.doctrine.retriever import FakeRetriever
from cell.doctrine.triggers import TriggerEngine, load_rules
from cell.situation.model import (
    AccessAnalysis,
    Finding,
    FuelAnalysis,
    GeometryRef,
    SituationObject,
    TerrainAnalysis,
    WaterAnalysis,
)


def test_load_rules():
    rules = load_rules(Path("rules.yaml"))
    assert len(rules) >= 9
    rule_ids = [r.id for r in rules]
    assert "erp_evacuation" in rule_ids
    assert "wui_exposure" in rule_ids
    assert "road_cut" in rule_ids
    assert "wind_shift" in rule_ids
    assert "chimney_thalweg" in rule_ids


def test_trigger_engine_fires_and_attaches_citations(tmp_path: Path):
    f_wui = Finding(
        id="f_wui_1",
        kind="exposure",
        severity="high",
        title="Lisière habitat exposée à 45 min",
        eta_min=45.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.5, 43.1]),
        details={},
    )
    f_thalweg = Finding(
        id="f_thal_1",
        kind="thalweg",
        severity="high",
        title="Propagation en talweg étroit",
        eta_min=30.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.51, 43.11]),
        details={},
    )

    sit = SituationObject(
        exposure=[f_wui],
        access=AccessAnalysis(),
        terrain=TerrainAnalysis(thalweg_crossings=[f_thalweg]),
        fuel=FuelAnalysis(),
        water=WaterAnalysis(),
    )

    retriever = FakeRetriever()
    engine = TriggerEngine(retriever=retriever)
    report = engine.run(sit)

    # Check queries ran
    assert len(report.queries) >= 2
    assert len(report.passages) >= 2

    # Check AC F-6: finding gets >= 1 citation id
    assert len(f_wui.doctrine) >= 1
    assert any(c.startswith("D") for c in f_wui.doctrine)
    assert len(f_thalweg.doctrine) >= 1
    assert any(c.startswith("D") for c in f_thalweg.doctrine)

    # Check save_report
    out_path = tmp_path / "doctrine.json"
    engine.save_report(report, out_path)
    assert out_path.exists()
    with open(out_path, encoding="utf-8") as f:
        data = json.load(f)
    assert "passages" in data
    assert "queries" in data
    assert len(data["passages"]) >= 2
