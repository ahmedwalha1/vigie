"""Open-Meteo client, disk cache, and derived weather events (F-4; FR-21–FR-26, A-8, A-9, A-13).

Provides hourly wind, gusts, temperature, humidity, precipitation, historical 15-day drying,
astronomical sunrise/sunset, and derived operational fire-weather events:
- Dryness proxy class (A-13)
- Wind shifts (>= 45° in <= 3h, A-8)
- Gust peaks (>= 50 km/h, A-8)
- RH minima
- On-disk caching in data/cache/weather/<sha1>.json and offline fallback (FR-23)
"""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from cell.config import data_dir, load_config

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def angular_difference_deg(deg1: float, deg2: float) -> float:
    """Calculate the minimal angular difference in degrees [0, 180]."""
    diff = abs(deg1 - deg2) % 360.0
    return 360.0 - diff if diff > 180.0 else diff


def calculate_sun_times_noaa(
    lat: float,
    lon: float,
    date: datetime.date,
    tz_name: str = "Europe/Paris",
) -> tuple[datetime.datetime, datetime.datetime]:
    """Calculate local sunrise and sunset using standard NOAA solar algorithm (FR-26).

    Accurate to +/- 1 minute for non-polar latitudes.
    """
    # Day of year
    day_of_year = date.timetuple().tm_yday
    rad = math.radians
    deg = math.degrees

    def _calc_time(is_sunrise: bool) -> datetime.time:
        # Approximate time
        offset = 6.0 if is_sunrise else 18.0
        t = day_of_year + ((offset - (lon / 15.0)) / 24.0)

        # Sun's mean anomaly
        m = (0.9856 * t) - 3.289
        m_rad = rad(m)

        # Sun's true longitude
        l_sun = m + (1.916 * math.sin(m_rad)) + (0.020 * math.sin(2.0 * m_rad)) + 282.634
        l_sun = l_sun % 360.0
        l_rad = rad(l_sun)

        # Right ascension
        ra = deg(math.atan(0.91764 * math.tan(l_rad))) % 360.0
        # Quadrant adjustment
        l_quad = math.floor(l_sun / 90.0) * 90.0
        ra_quad = math.floor(ra / 90.0) * 90.0
        ra = (ra + (l_quad - ra_quad)) / 15.0  # in hours

        # Sun's declination
        sin_dec = 0.39782 * math.sin(l_rad)
        cos_dec = math.cos(math.asin(sin_dec))

        # Local hour angle for official zenith (90° 50' = 90.833°)
        zenith = 90.833
        cos_h = (math.cos(rad(zenith)) - (sin_dec * math.sin(rad(lat)))) / (cos_dec * math.cos(rad(lat)))

        cos_h = max(-1.0, min(1.0, cos_h))

        if is_sunrise:
            h = (360.0 - deg(math.acos(cos_h))) / 15.0
        else:
            h = deg(math.acos(cos_h)) / 15.0

        # Local mean time
        t_local = h + ra - (0.06571 * t) - 6.622
        # UTC time
        ut = (t_local - (lon / 15.0)) % 24.0

        hours = int(ut)
        mins = int((ut - hours) * 60.0)
        secs = int(round(((ut - hours) * 60.0 - mins) * 60.0))
        if secs >= 60:
            secs = 0
            mins += 1
        if mins >= 60:
            mins = 0
            hours += 1
        hours = hours % 24

        return datetime.time(hours, mins, secs, tzinfo=datetime.UTC)

    utc_sunrise_time = _calc_time(True)
    utc_sunset_time = _calc_time(False)

    dt_sunrise_utc = datetime.datetime.combine(date, utc_sunrise_time)
    dt_sunset_utc = datetime.datetime.combine(date, utc_sunset_time)

    tz = ZoneInfo(tz_name)
    return dt_sunrise_utc.astimezone(tz), dt_sunset_utc.astimezone(tz)


class WeatherClient:
    """Open-Meteo client with on-disk request-hash caching and offline fallback (FR-21–FR-23)."""

    def __init__(
        self,
        cache_dir: Path | str | None = None,
        model: str = "meteofrance_seamless",
        timeout_s: float = 10.0,
        offline: bool = False,
    ) -> None:
        if cache_dir is None:
            self.cache_dir = data_dir() / "cache" / "weather"
        else:
            self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.model = model
        self.timeout_s = timeout_s
        self.offline = offline

    def _get_cache_key(self, endpoint: str, params: dict[str, Any]) -> str:
        """Compute SHA1 hash of endpoint + sorted query parameters."""
        sorted_params = json.dumps(params, sort_keys=True, default=str)
        raw = f"{endpoint}?{sorted_params}".encode()
        return hashlib.sha1(raw).hexdigest()

    def fetch(
        self,
        endpoint: str,
        params: dict[str, Any],
    ) -> dict[str, Any]:
        """Fetch weather data from Open-Meteo or disk cache (FR-23)."""
        key = self._get_cache_key(endpoint, params)
        cache_file = self.cache_dir / f"{key}.json"

        # Check offline mode or existing cache
        if self.offline and cache_file.exists():
            with open(cache_file, encoding="utf-8") as f:
                cached_entry = json.load(f)
            data = cached_entry.get("response", cached_entry)
            data["_cache_hit"] = True
            data["_cache_key"] = key
            data["_fetched_at"] = cached_entry.get("fetched_at")
            return data

        # Attempt network fetch
        if not self.offline:
            try:
                with httpx.Client(timeout=self.timeout_s) as client:
                    resp = client.get(endpoint, params=params)
                    if resp.status_code == 200:
                        payload = resp.json()
                        entry = {
                            "endpoint": endpoint,
                            "params": params,
                            "fetched_at": datetime.datetime.now(datetime.UTC).isoformat(),
                            "response": payload,
                        }
                        tmp_file = cache_file.with_name(f"{key}.tmp.{os.getpid()}.json")
                        with open(tmp_file, "w", encoding="utf-8") as f:
                            json.dump(entry, f, indent=2)
                        os.replace(tmp_file, cache_file)

                        payload["_cache_hit"] = False
                        payload["_cache_key"] = key
                        payload["_fetched_at"] = entry["fetched_at"]
                        return payload
            except Exception:
                # Network failed, fall back to cache below
                pass

        # Fallback to cache if available
        if cache_file.exists():
            with open(cache_file, encoding="utf-8") as f:
                cached_entry = json.load(f)
            payload = cached_entry.get("response", cached_entry)
            payload["_cache_hit"] = True
            payload["_cache_key"] = key
            payload["_fetched_at"] = cached_entry.get("fetched_at")
            payload["_fallback"] = True
            return payload

        raise RuntimeError(
            f"Weather data unavailable for {endpoint} with params {params} (offline/network failure and no cache entry {key})."
        )


def compute_dryness_proxy(
    history_daily: dict[str, Any],
    hourly_rh: list[float],
    rain_event_min_mm: float = 2.0,
    tmax_high_c: float = 30.0,
    rh_low_pct: float = 30.0,
) -> dict[str, Any]:
    """Compute dryness proxy from 15-day history and minimum RH (A-13, FR-24)."""
    precip_list = history_daily.get("precipitation_sum", [])
    tmax_list = history_daily.get("temperature_2m_max", [])

    # Days since rain >= threshold (working backwards from most recent day)
    days_since_rain = 0
    for p in reversed(precip_list):
        if p is not None and p >= rain_event_min_mm:
            break
        days_since_rain += 1

    # 7-day mean of max daily temperature
    recent_7d_tmax = [t for t in tmax_list[-7:] if t is not None] if tmax_list else []
    tmax_7d_mean = round(float(sum(recent_7d_tmax) / len(recent_7d_tmax)), 1) if recent_7d_tmax else 25.0

    # Minimum RH in forecast window
    rh_min = round(float(min(hourly_rh)), 1) if hourly_rh else 35.0

    # Classification per A-13
    if days_since_rain >= 14 or (days_since_rain >= 7 and tmax_7d_mean >= tmax_high_c and rh_min <= rh_low_pct):
        dryness_class = "extreme"
    elif days_since_rain >= 7 or (tmax_7d_mean >= tmax_high_c and rh_min <= rh_low_pct):
        dryness_class = "high"
    elif days_since_rain >= 3 or rh_min <= 40.0:
        dryness_class = "moderate"
    else:
        dryness_class = "low"

    return {
        "class": dryness_class,
        "days_since_rain": days_since_rain,
        "tmax_7d_mean": tmax_7d_mean,
        "rh_min": rh_min,
    }


def detect_wind_shifts(
    hourly_records: list[dict[str, Any]],
    angle_threshold_deg: float = 45.0,
    window_hours: float = 3.0,
) -> list[dict[str, Any]]:
    """Detect wind shifts (>= 45° within <= 3h) per A-8 and FR-25."""
    if len(hourly_records) < 2:
        return []

    shifts: list[dict[str, Any]] = []
    n = len(hourly_records)

    i = 0
    while i < n:
        rec_i = hourly_records[i]
        t_i = rec_i["t_min"]
        dir_i = rec_i["wind_dir_deg"]

        max_diff = 0.0
        best_j = -1

        for j in range(i + 1, n):
            rec_j = hourly_records[j]
            t_j = rec_j["t_min"]
            dt_h = (t_j - t_i) / 60.0
            if dt_h > window_hours:
                break

            diff = angular_difference_deg(dir_i, rec_j["wind_dir_deg"])
            if diff >= angle_threshold_deg and diff > max_diff:
                max_diff = diff
                best_j = j

        if best_j != -1:
            rec_end = hourly_records[best_j]
            shifts.append({
                "time_min": rec_end["t_min"],
                "datetime": rec_end["datetime"],
                "from_deg": round(dir_i, 1),
                "to_deg": round(rec_end["wind_dir_deg"], 1),
                "delta_deg": round(max_diff, 1),
                "duration_hours": round((rec_end["t_min"] - t_i) / 60.0, 1),
            })
            # Advance past this shift event to deduplicate consecutive hours
            i = best_j
        else:
            i += 1

    return shifts


def build_weather_object(
    lon: float,
    lat: float,
    t0: datetime.datetime,
    duration_min: float,
    client: WeatherClient | None = None,
    mock_payload: dict[str, Any] | None = None,
    mock_history_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build normalized Weather data object (weather.json) for an incident (F-4; FR-21–FR-26)."""
    cfg = load_config()

    if client is None:
        client = WeatherClient()

    t_end = t0 + datetime.timedelta(minutes=duration_min)
    t0_date_str = t0.strftime("%Y-%m-%d")
    tend_date_str = t_end.strftime("%Y-%m-%d")

    # 1. Fetch or use mock forecast
    if mock_payload is not None:
        forecast_resp = mock_payload
        cache_hit = False
        fetched_at = datetime.datetime.now(datetime.UTC).isoformat()
    else:
        forecast_params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "hourly": "wind_speed_10m,wind_direction_10m,wind_gusts_10m,temperature_2m,relative_humidity_2m,precipitation",
            "daily": "sunrise,sunset",
            "timezone": "Europe/Paris",
            "wind_speed_unit": "kmh",
            "start_date": t0_date_str,
            "end_date": tend_date_str,
        }
        past = t_end < datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=cfg.thresholds.weather.archive_after_days)
        res = client.fetch(OPEN_METEO_ARCHIVE_URL if past else OPEN_METEO_FORECAST_URL, forecast_params)
        forecast_resp = res.get("response", res)
        cache_hit = bool(res.get("_cache_hit", False))
        fetched_at = res.get("_fetched_at") or datetime.datetime.now(datetime.UTC).isoformat()

    # 2. Fetch or use mock 15-day history
    t_hist_start = t0 - datetime.timedelta(days=15)
    hist_start_str = t_hist_start.strftime("%Y-%m-%d")
    hist_end_str = (t0 - datetime.timedelta(days=1)).strftime("%Y-%m-%d")

    if mock_history_payload is not None:
        hist_resp = mock_history_payload
    else:
        try:
            hist_params = {
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "daily": "precipitation_sum,temperature_2m_max",
                "timezone": "Europe/Paris",
                "start_date": hist_start_str,
                "end_date": hist_end_str,
            }
            res_hist = client.fetch(OPEN_METEO_ARCHIVE_URL, hist_params)
            hist_resp = res_hist.get("response", res_hist)
        except Exception:
            hist_resp = {"daily": {"precipitation_sum": [0.0] * 15, "temperature_2m_max": [25.0] * 15}}

    hourly_data = forecast_resp.get("hourly", {})
    times = hourly_data.get("time", [])
    wind_speeds = hourly_data.get("wind_speed_10m", [])
    wind_dirs = hourly_data.get("wind_direction_10m", [])
    gusts = hourly_data.get("wind_gusts_10m", [])
    temps = hourly_data.get("temperature_2m", [])
    rhs = hourly_data.get("relative_humidity_2m", [])
    precips = hourly_data.get("precipitation", [])

    hourly_records: list[dict[str, Any]] = []
    gust_peaks: list[dict[str, Any]] = []
    rh_minima: list[dict[str, Any]] = []

    gust_thresh = cfg.thresholds.weather.gust_peak_kmh
    rh_low_thresh = cfg.thresholds.weather.dryness.rh_low_pct

    tz_paris = ZoneInfo("Europe/Paris")

    for i, t_str in enumerate(times):
        # Parse time string: e.g. "2026-07-15T14:00"
        try:
            dt_step = datetime.datetime.fromisoformat(t_str)
            if dt_step.tzinfo is None:
                dt_step = dt_step.replace(tzinfo=tz_paris)
        except Exception:
            continue

        # Minutes from t0
        t_delta_min = round((dt_step - t0).total_seconds() / 60.0, 1)

        # Include hours spanning the incident window [0 - 60 min, duration + 60 min]
        if -60.0 <= t_delta_min <= (duration_min + 60.0):
            w_spd = float(wind_speeds[i]) if i < len(wind_speeds) and wind_speeds[i] is not None else 0.0
            w_dir = float(wind_dirs[i]) if i < len(wind_dirs) and wind_dirs[i] is not None else 0.0
            gst = float(gusts[i]) if i < len(gusts) and gusts[i] is not None else w_spd
            tmp = float(temps[i]) if i < len(temps) and temps[i] is not None else 20.0
            rh = float(rhs[i]) if i < len(rhs) and rhs[i] is not None else 50.0
            prc = float(precips[i]) if i < len(precips) and precips[i] is not None else 0.0

            rec = {
                "t_min": t_delta_min,
                "datetime": dt_step.isoformat(),
                "wind_kmh": round(w_spd, 1),
                "wind_dir_deg": round(w_dir, 1),
                "gust_kmh": round(gst, 1),
                "temp_c": round(tmp, 1),
                "rh_pct": round(rh, 1),
                "precip_mm": round(prc, 2),
            }
            hourly_records.append(rec)

            if gst >= gust_thresh:
                gust_peaks.append({
                    "time_min": t_delta_min,
                    "datetime": dt_step.isoformat(),
                    "gust_kmh": round(gst, 1),
                })

            if rh <= rh_low_thresh:
                rh_minima.append({
                    "time_min": t_delta_min,
                    "datetime": dt_step.isoformat(),
                    "rh_pct": round(rh, 1),
                })

    # Wind shifts detection
    wind_shifts = detect_wind_shifts(
        hourly_records=hourly_records,
        angle_threshold_deg=cfg.thresholds.weather.wind_shift_angle_deg,
        window_hours=cfg.thresholds.weather.wind_shift_window_hours,
    )

    # Dryness proxy
    hist_daily = hist_resp.get("daily", {})
    all_rhs = [r["rh_pct"] for r in hourly_records]
    dryness = compute_dryness_proxy(
        history_daily=hist_daily,
        hourly_rh=all_rhs,
        rain_event_min_mm=cfg.thresholds.weather.dryness.rain_event_min_mm,
        tmax_high_c=cfg.thresholds.weather.dryness.tmax_high_c,
        rh_low_pct=cfg.thresholds.weather.dryness.rh_low_pct,
    )

    # Sunrise and Sunset
    daily_data = forecast_resp.get("daily", {})
    sunrises = daily_data.get("sunrise", [])
    sunsets = daily_data.get("sunset", [])

    if sunrises and sunsets:
        sunrise_local = sunrises[0]
        sunset_local = sunsets[0]
    else:
        dt_rise, dt_set = calculate_sun_times_noaa(lat, lon, t0.date())
        sunrise_local = dt_rise.isoformat()
        sunset_local = dt_set.isoformat()

    return {
        "point": {"lon": round(lon, 4), "lat": round(lat, 4)},
        "hourly": hourly_records,
        "history_15d": {
            "precip_sum_mm": round(float(sum(hist_daily.get("precipitation_sum", [0.0]))), 2),
            "daily_precip_mm": hist_daily.get("precipitation_sum", []),
            "daily_tmax_c": hist_daily.get("temperature_2m_max", []),
        },
        "provenance": {
            "source": "open-meteo",
            "model": client.model,
            "fetched_at": fetched_at,
            "cache_hit": cache_hit,
        },
        "dryness": dryness,
        "wind_shifts": wind_shifts,
        "gust_peaks": gust_peaks,
        "rh_minima": rh_minima,
        "sunrise_local": sunrise_local,
        "sunset_local": sunset_local,
    }
