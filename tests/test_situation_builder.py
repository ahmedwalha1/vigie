"""Tests for Situation Object builder determinism and status tracking (T-24; FR-36, FR-38, NFR-4)."""

import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import geopandas as gpd
from shapely.geometry import Point

from cell.situation.builder import build_situation
from cell.store import IncidentStore
from tests.fixtures_gen import ORIGIN_X, ORIGIN_Y, generate_circle_fires, project_geom_to_4326


def _small_circle(tmp_path: Path) -> Path:
    """First 3 steps of the circle fire (radius <= 18 km): enough for the builder, 16x fewer ToA cells than 12 (NFR-5)."""
    src = generate_circle_fires(tmp_path / "fixtures")["circle_12_cumulative"]
    out = tmp_path / "circle_3_cumulative.geojson"
    gpd.read_file(src).iloc[:3].to_file(out, driver="GeoJSON")
    return out


def test_situation_builder_determinism_and_status(tmp_path: Path) -> None:
    """Test building situation twice yields identical JSON and status tracking (T-24; FR-36, NFR-4)."""
    # 1. Setup store and incident
    store = IncidentStore(base_dir=tmp_path / "incidents")

    ign_wgs84 = project_geom_to_4326(Point(ORIGIN_X, ORIGIN_Y))
    t0 = datetime.datetime(2026, 7, 15, 14, 0, tzinfo=ZoneInfo("Europe/Paris"))

    from cell.incident.validate import validate_incident

    validated = validate_incident(
        _small_circle(tmp_path),
        t0=t0,
        ignition={"lon": ign_wgs84.x, "lat": ign_wgs84.y},
    )

    inc_meta = store.create(
        name="Test Fire Rebaute",
        departement="11",
        validated=validated,
    )

    # 2. Build mock weather
    mock_weather = {
        "point": {"lon": ign_wgs84.x, "lat": ign_wgs84.y},
        "hourly": [
            {
                "t_min": 60.0,
                "datetime": "2026-07-15T15:00",
                "wind_kmh": 25.0,
                "wind_dir_deg": 180.0,
                "gust_kmh": 40.0,
                "temp_c": 30.0,
                "rh_pct": 35.0,
                "precip_mm": 0.0,
            }
        ],
        "history_15d": {"precip_sum_mm": 0.0},
        "provenance": {"source": "mock", "fetched_at": "2026-07-15T12:00:00Z"},
        "dryness": {"class": "high", "days_since_rain": 10, "tmax_7d_mean": 30.0, "rh_min": 35.0},
        "wind_shifts": [],
        "gust_peaks": [],
        "rh_minima": [],
        "sunrise_local": "2026-07-15T06:15",
        "sunset_local": "2026-07-15T21:25",
    }

    # 3. First build
    sit1 = build_situation(
        incident_id=inc_meta.id,
        data_dir=tmp_path,
        mock_weather=mock_weather,
        force=True,
    )
    assert sit1.scenario_id == "default"

    incident_dir = store.get_incident_dir(inc_meta.id)
    sit_file = incident_dir / "situation.json"
    status_file = incident_dir / "status.json"

    assert sit_file.exists()
    assert status_file.exists()

    with open(status_file, encoding="utf-8") as f:
        status_data = json.load(f)
    assert status_data["state"] == "done"
    step_names = [s["name"] for s in status_data["steps"]]
    assert "validate" in step_names
    assert "toa" in step_names
    assert "spread" in step_names
    assert "weather" in step_names
    assert "analyses" in step_names

    with open(sit_file, encoding="utf-8") as f:
        sit1_json = json.load(f)

    # 4. Second build (forced rebuild to test determinism)
    sit2 = build_situation(
        incident_id=inc_meta.id,
        data_dir=tmp_path,
        mock_weather=mock_weather,
        force=True,
    )
    assert sit2.scenario_id == "default"

    with open(sit_file, encoding="utf-8") as f:
        sit2_json = json.load(f)

    # Remove non-deterministic timestamps if any
    sit1_json.get("weather", {}).get("provenance", {}).pop("fetched_at", None)
    sit2_json.get("weather", {}).get("provenance", {}).pop("fetched_at", None)

    # NFR-4: Identical Situation JSON
    assert sit1_json == sit2_json


def test_weather_failure_gives_unknown_not_invented(tmp_path: Path, monkeypatch) -> None:
    """FR-23: no weather and no cache -> a data gap and no dryness or sun times, never made-up values."""
    import cell.situation.builder as builder
    from cell.incident.validate import validate_incident
    from cell.situation.render import render_for_llm

    def offline(**_kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr(builder, "build_weather_object", offline)
    store = IncidentStore(base_dir=tmp_path / "incidents")
    ign = project_geom_to_4326(Point(ORIGIN_X, ORIGIN_Y))
    validated = validate_incident(
        _small_circle(tmp_path),
        t0=datetime.datetime(2025, 8, 5, 16, 16, tzinfo=ZoneInfo("Europe/Paris")),
        ignition={"lon": ign.x, "lat": ign.y},
    )
    inc = store.create(name="Offline", departement="11", validated=validated)

    sit = build_situation(incident_id=inc.id, data_dir=tmp_path, force=True)

    assert sit.weather["provenance"]["source"] == "unavailable"
    assert "dryness" not in sit.weather and "sunset_local" not in sit.weather
    assert any("Météo indisponible" in g for g in sit.data_gaps)
    text = render_for_llm(sit)
    assert "Météo INDISPONIBLE" in text and "sécheresse : inconnu" in text
