"""Analysis 5: Weather impact timeline overlaid on ETAs (F-5; FR-32).

Overlays forecast wind shifts, gust peaks, humidity minima, and sunset
against the operational fire ETA timeline, flagging critical events such as
sunset occurring before the arrival time of key exposed infrastructure (FR-32).
"""

from __future__ import annotations

import datetime
from typing import Any

from cell.config import load_config
from cell.situation.model import Finding, GeometryRef, determine_severity, when_fr


def analyze_weather_impact(
    weather_data: dict[str, Any],
    exposure_findings: list[Finding] | None = None,
    t0: datetime.datetime | None = None,
) -> list[Finding]:
    """Analyze weather events and detect sunset-before-key-exposure (FR-32)."""
    cfg = load_config()
    crit_eta = cfg.thresholds.severity.critical_eta_min
    high_eta = cfg.thresholds.severity.high_eta_min
    med_eta = cfg.thresholds.severity.medium_eta_min

    findings: list[Finding] = []

    pt = weather_data.get("point", {})
    lon = float(pt.get("lon", 0.0))
    lat = float(pt.get("lat", 0.0))
    geom_ref = GeometryRef(type="point", coordinates=[lon, lat])

    # 1. Wind Shifts (A-8, FR-25, FR-32)
    for idx, shift in enumerate(weather_data.get("wind_shifts", [])):
        t_min = float(shift.get("time_min", 0.0))
        delta = float(shift.get("delta_deg", 0.0))
        from_deg = float(shift.get("from_deg", 0.0))
        to_deg = float(shift.get("to_deg", 0.0))

        sev = "critical" if t_min <= crit_eta else "high"
        title = f"Bascule de vent {when_fr(t_min)} ({from_deg:.0f}° → {to_deg:.0f}°, rotation {delta:.0f}°)"

        findings.append(Finding(
            id=f"weather:shift:{idx + 1}",
            kind="weather_event",
            severity=sev,
            eta_min=t_min,
            title=title,
            geometry_ref=geom_ref,
            data_quality="Open-Meteo modèle météo",
            details={
                "event_type": "wind_shift",
                "delta_deg": delta,
                "from_deg": from_deg,
                "to_deg": to_deg,
            },
        ))

    # 2. Gust Peaks (A-8, FR-25, FR-32)
    # only peaks inside the simulation, and the three strongest: one finding per hour floods the list
    in_window = [g for g in weather_data.get("gust_peaks", []) if float(g.get("time_min", 0.0)) >= 0.0]
    strongest = sorted(in_window, key=lambda g: float(g.get("gust_kmh", 0.0)), reverse=True)[:3]
    for idx, gust in enumerate(sorted(strongest, key=lambda g: float(g.get("time_min", 0.0)))):
        t_min = float(gust.get("time_min", 0.0))
        gust_kmh = float(gust.get("gust_kmh", 0.0))

        sev = determine_severity(
            eta_min=t_min,
            critical_eta_min=crit_eta,
            high_eta_min=high_eta,
            medium_eta_min=med_eta,
        )

        title = f"Rafales jusqu'à {gust_kmh:.0f} km/h {when_fr(t_min)}"

        findings.append(Finding(
            id=f"weather:gust:{idx + 1}",
            kind="weather_event",
            severity=sev,
            eta_min=t_min,
            title=title,
            geometry_ref=geom_ref,
            data_quality="Open-Meteo modèle météo",
            details={
                "event_type": "gust_peak",
                "gust_kmh": gust_kmh,
            },
        ))

    # 3. Sunset before ETA of key exposure (FR-32)
    sunset_str = weather_data.get("sunset_local")
    sunset_min: float | None = None

    if sunset_str and t0 is not None:
        try:
            dt_sunset = datetime.datetime.fromisoformat(sunset_str)
            if dt_sunset.tzinfo is None and t0.tzinfo is not None:
                dt_sunset = dt_sunset.replace(tzinfo=t0.tzinfo)
            sunset_min = round((dt_sunset - t0).total_seconds() / 60.0, 1)
        except Exception:
            sunset_min = None
    elif sunset_str and "sunset_min" in weather_data:
        sunset_min = float(weather_data["sunset_min"])

    if sunset_min is not None and exposure_findings:
        # Check exposures reached after sunset
        key_exposures = [
            f for f in exposure_findings
            if f.eta_min is not None and f.eta_min > sunset_min and f.severity in ("critical", "high")
        ]

        for exp in key_exposures:
            title = (
                f"Coucher du soleil à T+{int(sunset_min)}min avant atteinte de {exp.title} "
                f"(fin des largages aériens, transition en opérations nocturnes)"
            )

            findings.append(Finding(
                id=f"weather:sunset_before_eta:{exp.id}",
                kind="weather_event",
                severity="high",
                eta_min=sunset_min,
                title=title,
                geometry_ref=exp.geometry_ref,
                data_quality="Calcul éphémérides et ToA",
                details={
                    "event_type": "sunset_before_eta",
                    "sunset_min": sunset_min,
                    "target_exposure_id": exp.id,
                    "target_eta_min": exp.eta_min,
                },
            ))

    findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)
    return findings
