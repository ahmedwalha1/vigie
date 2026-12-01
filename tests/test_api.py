"""Tests for FastAPI backend endpoints (T-31, T-32, T-38)."""

from pathlib import Path

import igraph as ig
import pytest
from fastapi.testclient import TestClient

from cell.analyses.routes import compute_candidate_route
from cell.api.app import app
from cell.api.dependencies import app_state
from cell.auth import require_user
from cell.doctrine.triggers import DoctrineReport
from cell.incident.validate import ValidationReport
from cell.llm.provider import FakeLLMProvider
from cell.situation.model import (
    AccessAnalysis,
    Finding,
    FuelAnalysis,
    GeometryRef,
    SituationObject,
    TerrainAnalysis,
    WaterAnalysis,
)
from cell.store import IncidentStore
from tests.fakes import FakeRetriever


@pytest.fixture
def client(tmp_path: Path):
    # Configure isolated store for API tests
    test_store = IncidentStore(base_dir=tmp_path / "data" / "incidents")
    app_state.store = test_store
    app_state.retriever = FakeRetriever()
    app_state.llm_provider = FakeLLMProvider("Réponse opérationnelle simulée.")
    app.dependency_overrides[require_user] = lambda: "test"
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_and_config(client: TestClient):
    resp_health = client.get("/health")
    assert resp_health.status_code == 200
    data_health = resp_health.json()
    assert data_health["status"] == "ok"
    assert "cached_departements" in data_health

    resp_cfg = client.get("/config")
    assert resp_cfg.status_code == 200
    data_cfg = resp_cfg.json()
    assert "config" in data_cfg
    assert "hash" in data_cfg


def test_invalid_incident_id_rejected(client: TestClient):
    resp = client.get("/incidents/invalid-id-too-short")
    assert resp.status_code == 400
    err = resp.json()
    assert err["error"]["code"] == "invalid_id"


def test_incident_lifecycle_and_situation(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from datetime import UTC, datetime

    import geopandas as gpd
    from shapely.geometry import Polygon

    from cell.incident.validate import ValidatedIncident

    now = datetime.now(UTC)
    poly = Polygon([(600000, 6200000), (600100, 6200000), (600100, 6200100), (600000, 6200100)])
    gdf = gpd.GeoDataFrame({"step": [1], "time_min": [15.0], "geometry": [poly]}, crs="EPSG:2154")
    report = ValidationReport(
        is_valid=True,
        n_steps=5,
        step_minutes=15.0,
        crs="EPSG:2154",
        polygons_semantics="cumulative",
    )
    validated = ValidatedIncident(
        report=report,
        gdf_steps=gdf,
        gdf_cumulative=gdf,
        t0=now,
        ignition={"lon": 2.5, "lat": 43.1},
        ignition_defaulted=False,
        semantics="cumulative",
        step_minutes=15.0,
        first_polygon_min=15.0,
        n_steps=5,
        duration_min=75.0,
    )
    inc = app_state.store.create(name="Feu Test API", departement="11", validated=validated)
    inc_id = inc.id

    # 2. List incidents
    resp_list = client.get("/incidents")
    assert resp_list.status_code == 200
    assert any(i["id"] == inc_id for i in resp_list.json())

    # 3. Write dummy situation.json and doctrine.json where the builder writes them
    inc_dir = app_state.store.get_incident_dir(inc_id)

    f1 = Finding(
        id="f1",
        kind="exposure",
        severity="critical",
        title="Poste médical avancé menacé",
        eta_min=25.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.5, 43.1]),
        details={},
    )
    sit = SituationObject(
        incident={"id": inc_id, "name": "Feu Test API", "departement": "11"},
        exposure=[f1],
        access=AccessAnalysis(),
        terrain=TerrainAnalysis(),
        fuel=FuelAnalysis(),
        water=WaterAnalysis(),
    )
    (inc_dir / "situation.json").write_text(sit.model_dump_json(), encoding="utf-8")
    (inc_dir / "doctrine.json").write_text(DoctrineReport().model_dump_json(), encoding="utf-8")

    # 4. Get situation
    resp_sit = client.get(f"/incidents/{inc_id}/situation")
    assert resp_sit.status_code == 200
    assert resp_sit.json()["incident"]["name"] == "Feu Test API"

    # 4b. Doctrine cards are matched by code from situation.json (no LLM, no network)
    from cell.doctrine.cards_retriever import RagCardsRetriever

    fake, app_state.retriever = app_state.retriever, RagCardsRetriever()
    resp_cards = client.get(f"/incidents/{inc_id}/cards")
    app_state.retriever = fake
    assert resp_cards.status_code == 200
    assert set(resp_cards.json()) == {"cards", "markdown"}
    assert "Doctrine applicable" in resp_cards.json()["markdown"]

    # 5. Get findings
    resp_findings = client.get(f"/incidents/{inc_id}/findings")
    assert resp_findings.status_code == 200
    assert len(resp_findings.json()) == 1
    assert resp_findings.json()[0]["title"] == "Poste médical avancé menacé"

    # 6. Render for LLM
    resp_render = client.get(f"/incidents/{inc_id}/situation/render")
    assert resp_render.status_code == 200
    assert "Poste médical avancé menacé" in resp_render.json()["text"]

    # 7. Brief generation SSE
    resp_brief = client.post(f"/incidents/{inc_id}/brief/generate")
    assert resp_brief.status_code == 200
    assert "text/event-stream" in resp_brief.headers["content-type"]
    assert "event: token" in resp_brief.text
    assert "event: done" in resp_brief.text

    # 8. List briefs
    resp_briefs = client.get(f"/incidents/{inc_id}/briefs")
    assert resp_briefs.status_code == 200
    assert len(resp_briefs.json()) >= 1

    # 9. Export brief as markdown and docx
    resp_exp_md = client.get(f"/incidents/{inc_id}/briefs/1/export?format=md")
    assert resp_exp_md.status_code == 200
    assert "text/markdown" in resp_exp_md.headers["content-type"]

    resp_exp_docx = client.get(f"/incidents/{inc_id}/briefs/1/export?format=docx")
    assert resp_exp_docx.status_code == 200
    assert "openxmlformats" in resp_exp_docx.headers["content-type"]

    # 10. Chat SSE
    resp_chat = client.post(f"/incidents/{inc_id}/chat", json={"question": "Quel est le risque ?"})
    assert resp_chat.status_code == 200
    assert "event: token" in resp_chat.text

    # 11. Chat history
    resp_hist = client.get(f"/incidents/{inc_id}/chat")
    assert resp_hist.status_code == 200
    assert len(resp_hist.json()) >= 2

    # 12. Rename
    resp_rename = client.patch(f"/incidents/{inc_id}", json={"name": "Feu Renommé"})
    assert resp_rename.status_code == 200
    assert resp_rename.json()["name"] == "Feu Renommé"
    assert any(i["name"] == "Feu Renommé" for i in client.get("/incidents").json())

    # 12b. Weather refresh: briefs become outdated and the rebuild is forced (FR-63)
    import cell.api.routes_incidents as routes_incidents

    builds: list[tuple] = []
    monkeypatch.setattr(routes_incidents, "_run_build_job", lambda *args: builds.append(args))
    resp_refresh = client.post(f"/incidents/{inc_id}/weather/refresh")
    assert resp_refresh.status_code == 200
    assert builds == [(inc_id, True)]
    assert all(b["outdated"] for b in client.get(f"/incidents/{inc_id}/briefs").json())

    # 13. Delete
    resp_del = client.delete(f"/incidents/{inc_id}")
    assert resp_del.status_code == 200
    assert client.get(f"/incidents/{inc_id}").status_code == 404


def test_candidate_route_calculation():
    # Build a tiny graph with 3 nodes in EPSG:2154 using igraph
    # Node 0 -> Node 1 -> Node 2
    G = ig.Graph(n=3, edges=[(0, 1), (1, 2)], directed=False)
    G.vs["x"] = [600000.0, 600500.0, 601000.0]
    G.vs["y"] = [6200000.0, 6200000.0, 6200000.0]
    G.es["length_m"] = [500.0, 500.0]

    # Origin at node 0, Target at node 2
    # Convert node coords to 4326 for query
    import pyproj

    t2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)
    o_lon, o_lat = t2154_to_4326.transform(600000.0, 6200000.0)
    t_lon, t_lat = t2154_to_4326.transform(601000.0, 6200000.0)

    # Without cuts
    res = compute_candidate_route(G, (o_lon, o_lat), (t_lon, t_lat))
    assert res["status"] == "ok"
    assert res["distance_m"] >= 900.0
    assert res["geometry"] is not None

    # With cut edge on the first segment at ETA 0 min (already cut)
    f_cut = Finding(
        id="cut1",
        kind="road_cut",
        severity="high",
        title="Route coupée",
        eta_min=0.0,
        geometry_ref=GeometryRef(type="point"),
        details={"u": 0, "v": 1},
    )
    res_blocked = compute_candidate_route(G, (o_lon, o_lat), (t_lon, t_lat), roads_cut=[f_cut])
    assert res_blocked["status"] == "blocked"
    assert "Axe coupé" in res_blocked["message"]



def test_validate_endpoint_returns_report(client: TestClient):
    import json

    def square(r: float) -> dict:
        x, y = 600000.0, 6200000.0
        ring = [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r], [x - r, y - r]]
        return {"type": "Polygon", "coordinates": [ring]}

    fc = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": "EPSG:2154"}},
        "features": [{"type": "Feature", "properties": {"t": i}, "geometry": square(100.0 * (i + 1))} for i in range(3)],
    }
    upload = {"file": ("p.geojson", json.dumps(fc), "application/geo+json")}
    res = client.post("/incidents/validate", files=upload, data={"t0": "2025-08-05T16:16:00+02:00"})
    assert res.status_code == 200, res.text
    assert res.json()["is_valid"] is True

    # FR-6: no t0 blocks validation instead of silently using "now"
    res = client.post("/incidents/validate", files=upload)
    assert res.json()["is_valid"] is False
    assert [e["code"] for e in res.json()["errors"]] == ["t0_missing"]


def test_unknown_incident_is_404(client: TestClient):
    unknown = "0" * 32
    for resp in (client.get(f"/incidents/{unknown}"), client.delete(f"/incidents/{unknown}"), client.post(f"/incidents/{unknown}/build")):
        assert resp.status_code == 404
        assert resp.json()["error"]["code"] == "not_found"


def test_eta_point_and_geometry(client: TestClient):
    from cell.incident.toa import compute_toa
    from cell.incident.validate import validate_incident

    validated = validate_incident(Path("fixtures/synthetic/fires/circle_12_cumulative.geojson"))
    inc = app_state.store.create(name="ETA", departement="11", validated=validated)
    lon, lat = validated.ignition["lon"], validated.ignition["lat"]

    assert client.get(f"/incidents/{inc.id}/eta", params={"lon": lon, "lat": lat}).json()["error"]["code"] == "no_toa"

    validated.gdf_cumulative = validated.gdf_cumulative.iloc[:3]  # 3 of 12 steps: the ToA takes ~0.1 s, not ~10 s (NFR-5)
    compute_toa(validated, resolution_m=50.0).save_geotiff(app_state.store.get_incident_dir(inc.id) / "toa.tif")
    point = client.get(f"/incidents/{inc.id}/eta", params={"lon": lon, "lat": lat})
    assert point.status_code == 200 and point.json()["eta_min"] is not None

    geom = client.post(f"/incidents/{inc.id}/eta", json={"type": "Point", "coordinates": [lon, lat]})
    assert geom.status_code == 200 and geom.json()["first_contact_min"] is not None
