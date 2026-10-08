"""Tests for Weather impact timeline analysis (T-21; FR-32)."""

import datetime
from zoneinfo import ZoneInfo

from cell.analyses.weather import analyze_weather_impact
from cell.situation.model import Finding, GeometryRef


def test_sunset_before_eta_key_exposure() -> None:
    """Test sunset at 150 min and key exposure ETA at 200 min emits finding (T-21; FR-32)."""
    t0 = datetime.datetime(2026, 7, 15, 18, 0, tzinfo=ZoneInfo("Europe/Paris"))
    # Sunset at 20:30 = 150 minutes after 18:00
    dt_sunset = t0 + datetime.timedelta(minutes=150)

    weather_data = {
        "point": {"lon": 2.7, "lat": 43.0},
        "sunset_local": dt_sunset.isoformat(),
        "wind_shifts": [
            {"time_min": 60.0, "from_deg": 180.0, "to_deg": 240.0, "delta_deg": 60.0},
        ],
        "gust_peaks": [
            {"time_min": 90.0, "gust_kmh": 65.0},
        ],
    }

    # Key exposure at ETA 200 min (> 150 min)
    school_exp = Finding(
        id="exp:site:school_1",
        kind="exposure",
        severity="critical",
        eta_min=200.0,
        evac_window_min=155.0,
        title="École Les Pins",
        geometry_ref=GeometryRef(type="point", osm_id="way/101"),
    )

    findings = analyze_weather_impact(
        weather_data=weather_data,
        exposure_findings=[school_exp],
        t0=t0,
    )

    # 1. Wind shift finding
    shift_f = next(f for f in findings if f.details.get("event_type") == "wind_shift")
    assert shift_f.eta_min == 60.0
    assert "Bascule de vent" in shift_f.title

    # 2. Gust peak finding
    gust_f = next(f for f in findings if f.details.get("event_type") == "gust_peak")
    assert gust_f.eta_min == 90.0
    assert "Pic de rafales" in gust_f.title

    # 3. Sunset before ETA finding (FR-32)
    sunset_f = next(f for f in findings if f.details.get("event_type") == "sunset_before_eta")
    assert sunset_f.eta_min == 150.0
    assert "Coucher du soleil à T+150min avant atteinte de École Les Pins" in sunset_f.title
    assert "fin des largages aériens" in sunset_f.title
    assert sunset_f.severity == "high"
