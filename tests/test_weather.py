"""Tests for Weather client, caching, derived events, and spread consistency (T-14, T-15, T-16; FR-12, FR-21–FR-26)."""

import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cell.incident.spread import SpreadMetrics, join_weather_consistency
from cell.layers.weather import (
    WeatherClient,
    build_weather_object,
    calculate_sun_times_noaa,
    compute_dryness_proxy,
    detect_wind_shifts,
)


def test_weather_offline_cache_and_fallback(tmp_path: Path) -> None:
    """Test disk caching and offline fallback without network access (T-14; FR-23)."""
    client = WeatherClient(cache_dir=tmp_path, offline=True)
    endpoint = "https://api.open-meteo.com/v1/forecast"
    params = {"latitude": 43.1, "longitude": 2.7, "hourly": "wind_speed_10m"}

    key = client._get_cache_key(endpoint, params)
    cache_file = tmp_path / f"{key}.json"

    # Pre-populate cache file
    import json
    cache_entry = {
        "endpoint": endpoint,
        "params": params,
        "fetched_at": "2026-10-08T12:00:00Z",
        "response": {"hourly": {"time": ["2026-10-08T12:00"], "wind_speed_10m": [25.0]}},
    }
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(cache_entry, f)

    # Query offline client
    result = client.fetch(endpoint, params)
    assert result["_cache_hit"] is True
    assert result["_cache_key"] == key
    assert result["hourly"]["wind_speed_10m"] == [25.0]


def test_dryness_proxy() -> None:
    """Test dryness proxy calculation from 15-day history and forecast RH (T-15; FR-24, A-13)."""
    # Case 1: 15 days of drought (< 2mm rain), high temperatures, low RH -> extreme
    hist_dry = {
        "precipitation_sum": [0.0] * 15,
        "temperature_2m_max": [32.0] * 15,
    }
    dryness_1 = compute_dryness_proxy(
        history_daily=hist_dry,
        hourly_rh=[25.0, 30.0, 40.0],
        rain_event_min_mm=2.0,
        tmax_high_c=30.0,
        rh_low_pct=30.0,
    )
    assert dryness_1["days_since_rain"] == 15
    assert dryness_1["class"] == "extreme"
    assert dryness_1["tmax_7d_mean"] == 32.0
    assert dryness_1["rh_min"] == 25.0

    # Case 2: Rain event 2 days ago (5 mm) -> days_since_rain = 2, mild conditions -> low
    hist_wet = {
        "precipitation_sum": [0.0] * 12 + [5.0, 0.0, 0.0],
        "temperature_2m_max": [22.0] * 15,
    }
    dryness_2 = compute_dryness_proxy(
        history_daily=hist_wet,
        hourly_rh=[55.0, 60.0],
        rain_event_min_mm=2.0,
    )
    assert dryness_2["days_since_rain"] == 2
    assert dryness_2["class"] == "low"


def test_wind_shift_detection() -> None:
    """Test wind shift detection (>= 45° within <= 3h) per A-8 and FR-25."""
    t0 = datetime.datetime(2026, 7, 15, 12, 0, tzinfo=ZoneInfo("Europe/Paris"))

    # Hourly rotation:
    # 12:00: 180° (S)
    # 13:00: 210° (SSW)
    # 14:00: 240° (WSW) -> 60° shift in 2 hours
    # 15:00: 245°
    records = [
        {"t_min": 0.0, "datetime": t0.isoformat(), "wind_dir_deg": 180.0},
        {"t_min": 60.0, "datetime": (t0 + datetime.timedelta(hours=1)).isoformat(), "wind_dir_deg": 210.0},
        {"t_min": 120.0, "datetime": (t0 + datetime.timedelta(hours=2)).isoformat(), "wind_dir_deg": 240.0},
        {"t_min": 180.0, "datetime": (t0 + datetime.timedelta(hours=3)).isoformat(), "wind_dir_deg": 240.0},
    ]

    shifts = detect_wind_shifts(records, angle_threshold_deg=45.0, window_hours=3.0)

    # Acceptance criterion: 60° rotation in 2 h -> one shift
    assert len(shifts) == 1
    shift = shifts[0]
    assert shift["from_deg"] == 180.0
    assert shift["to_deg"] == 240.0
    assert shift["delta_deg"] == 60.0
    assert shift["duration_hours"] == 2.0


def test_astronomical_sun_times() -> None:
    """Test NOAA sunrise and sunset calculation for France in summer (FR-26)."""
    # Aude coordinates (Corbières): lat ~ 43.0, lon ~ 2.7
    date = datetime.date(2026, 7, 15)
    sunrise, sunset = calculate_sun_times_noaa(lat=43.0, lon=2.7, date=date, tz_name="Europe/Paris")

    # In southern France in mid-July, sunrise is around 06:15 local time, sunset around 21:25 local time
    assert sunrise.hour in (6, 7)
    assert sunset.hour == 21
    assert 15 <= sunset.minute <= 40


def test_build_weather_object_with_mock() -> None:
    """Test complete build_weather_object with mock data (F-4; FR-21)."""
    t0 = datetime.datetime(2026, 7, 15, 14, 0, tzinfo=ZoneInfo("Europe/Paris"))

    mock_forecast = {
        "hourly": {
            "time": ["2026-07-15T14:00", "2026-07-15T15:00", "2026-07-15T16:00"],
            "wind_speed_10m": [30.0, 40.0, 45.0],
            "wind_direction_10m": [320.0, 325.0, 330.0],
            "wind_gusts_10m": [45.0, 55.0, 60.0],  # 2 gust peaks >= 50 km/h
            "temperature_2m": [33.0, 34.0, 32.0],
            "relative_humidity_2m": [28.0, 25.0, 27.0],  # RH minima <= 30%
            "precipitation": [0.0, 0.0, 0.0],
        },
        "daily": {
            "sunrise": ["2026-07-15T06:15"],
            "sunset": ["2026-07-15T21:27"],
        },
    }

    mock_hist = {
        "daily": {
            "precipitation_sum": [0.0] * 15,
            "temperature_2m_max": [31.0] * 15,
        }
    }

    w_obj = build_weather_object(
        lon=2.7,
        lat=43.0,
        t0=t0,
        duration_min=120.0,
        mock_payload=mock_forecast,
        mock_history_payload=mock_hist,
    )

    assert "point" in w_obj
    assert len(w_obj["hourly"]) == 3
    assert len(w_obj["gust_peaks"]) == 2
    assert len(w_obj["rh_minima"]) == 3
    assert w_obj["dryness"]["class"] == "extreme"
    assert w_obj["sunrise_local"] == "2026-07-15T06:15"
    assert w_obj["sunset_local"] == "2026-07-15T21:27"


def test_spread_weather_consistency_notes() -> None:
    """Test join_weather_consistency flags > 60° mismatch (T-16; FR-12)."""
    # Fire spreading East (90°)
    metrics = SpreadMetrics(
        head_dir_deg=[90.0],
        head_ros_m_min=[50.0],
    )

    # Wind blowing FROM North (0°) -> downwind is South (180°)
    # Mismatch with East (90°) is |90 - 180| = 90° > 60°
    weather_mismatch = {
        "hourly": [
            {"t_min": 60.0, "wind_dir_deg": 0.0, "wind_kmh": 30.0},
        ]
    }

    updated = join_weather_consistency(
        spread_metrics=metrics,
        weather_data=weather_mismatch,
        wind_consistency_angle_deg=60.0,
    )
    assert len(updated.consistency_notes) == 1
    assert "Hour 1" in updated.consistency_notes[0]
    assert "90.0°" in updated.consistency_notes[0]

    # Wind blowing FROM West (270°) -> downwind is East (90°)
    # Mismatch with East (90°) is 0° <= 60° -> no note
    weather_aligned = {
        "hourly": [
            {"t_min": 60.0, "wind_dir_deg": 270.0, "wind_kmh": 30.0},
        ]
    }
    updated_aligned = join_weather_consistency(
        spread_metrics=metrics,
        weather_data=weather_aligned,
        wind_consistency_angle_deg=60.0,
    )
    assert len(updated_aligned.consistency_notes) == 0


def test_past_fire_hourly_weather_comes_from_archive() -> None:
    """A past t0 (Ribaute, 5 Aug 2025) has no forecast data: hourly weather must come from the archive."""
    from cell.layers.weather import OPEN_METEO_ARCHIVE_URL, OPEN_METEO_FORECAST_URL

    class Recorder:
        model = "test"

        def __init__(self) -> None:
            self.urls: list[str] = []

        def fetch(self, endpoint: str, params: dict) -> dict:
            self.urls.append(endpoint)
            return {"hourly": {}, "daily": {"precipitation_sum": [0.0] * 15, "temperature_2m_max": [30.0] * 15}}

    past, now = Recorder(), Recorder()
    paris = ZoneInfo("Europe/Paris")
    build_weather_object(lon=2.67, lat=43.09, t0=datetime.datetime(2025, 8, 5, 16, 16, tzinfo=paris), duration_min=720.0, client=past)
    build_weather_object(lon=2.67, lat=43.09, t0=datetime.datetime.now(paris), duration_min=720.0, client=now)
    assert past.urls[0] == OPEN_METEO_ARCHIVE_URL
    assert now.urls[0] == OPEN_METEO_FORECAST_URL
