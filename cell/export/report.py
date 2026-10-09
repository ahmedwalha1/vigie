"""Assemble the data of the Word report from an incident's Situation Object and map exports."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from cell.export.docx import ReportContext, cardinal
from cell.export.mapimage import render_situation_map
from cell.layers import export
from cell.situation.model import Finding

log = logging.getLogger(__name__)
LOGO_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "brand"
SEV_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _eta(f: Finding) -> str:
    if f.eta_min is None:
        return "non atteint"
    if f.eta_min <= 0:
        return "déjà atteint"
    h, m = divmod(round(f.eta_min), 60)
    return f"H+{m} min" if h == 0 else f"H+{h} h {m:02d}"


def _count_reached(path: Path) -> int:
    import json

    feats = json.loads(path.read_text(encoding="utf-8"))["features"]
    return sum(1 for f in feats if f["properties"].get("eta_min") is not None)


def build_report_context(
    *, name: str, departement: str, t0: datetime, duration_min: float, inc_dir: Path, cache_root: Path,
    situation: dict[str, Any], findings: list[Finding],
) -> ReportContext:
    """Key figures, weather table, top findings and the situation map (best effort: a missing piece is skipped)."""
    spread = situation.get("spread", {})
    weather = situation.get("weather", {})
    hourly = [h for h in weather.get("hourly", []) if -60 <= h["t_min"] <= duration_min + 60]

    figures: list[tuple[str, str]] = []
    if spread.get("area_ha"):
        figures.append(("Surface finale simulée", f"{spread['area_ha'][-1]:,.0f} ha".replace(",", " ")))
    figures.append(("Durée simulée", f"{duration_min / 60:.0f} h"))
    ros = [v for v in spread.get("head_ros_m_min", []) if v]
    if ros:
        figures.append(("Vitesse max. du front", f"{max(ros):.0f} m/min"))
    if hourly:
        figures.append(("Rafale max.", f"{max(h['gust_kmh'] for h in hourly):.0f} km/h"))
    for label, layer in (("Bâtiments atteints", "buildings"), ("Sites sensibles atteints", "sites")):
        try:
            figures.append((label, f"{_count_reached(export.vector_path(layer, inc_dir, cache_root)):,}".replace(",", " ")))
        except Exception:  # noqa: BLE001
            log.warning("report: %s count unavailable", layer, exc_info=True)
    figures.append(("Routes coupées (analysées)", str(len(situation.get("access", {}).get("roads_cut", [])))))
    figures.append(("Constats critiques", str(sum(1 for f in findings if f.severity == "critical"))))

    ranked = sorted(findings, key=lambda f: (SEV_RANK.get(f.severity, 4), f.eta_min if f.eta_min is not None else 99999))
    top = [{"severity": f.severity, "title": f.title, "eta": _eta(f)} for f in ranked[:14]]

    wind0 = hourly[min(range(len(hourly)), key=lambda i: abs(hourly[i]["t_min"]))] if hourly else None
    rows = [
        [h["datetime"][11:16].replace(":", "h"), f"{h['wind_kmh']:.0f}", f"{cardinal(h['wind_dir_deg'])} ({h['wind_dir_deg']:.0f}°)", f"{h['gust_kmh']:.0f}", f"{h['temp_c']:.0f}", f"{h['rh_pct']:.0f}"]
        for h in hourly[::2]
    ]
    prov = weather.get("provenance", {})
    dry = weather.get("dryness", {})
    note = f"Source : {prov.get('source', '?')} {prov.get('model', '')}, récupérée le {str(prov.get('fetched_at', ''))[:16].replace('T', ' ')}. " if prov else ""
    if dry:
        note += f"Sécheresse du combustible : {dry.get('class')} ({dry.get('days_since_rain')} j sans pluie)."

    map_png = None
    try:
        map_png = render_situation_map(
            inc_dir, cache_root,
            wind=(wind0["wind_kmh"], wind0["wind_dir_deg"]) if wind0 else None,
            title=f"{name} — situation à H+{duration_min / 60:.0f} h",
        )
    except Exception:  # noqa: BLE001 - the report is still useful without the map
        log.warning("report: map rendering failed", exc_info=True)

    return ReportContext(
        title=f"{name} (département {departement})",
        departement=departement,
        t0_label=t0.astimezone().strftime("%d/%m/%Y %H:%M"),
        key_figures=figures,
        map_png=map_png,
        weather_rows=rows,
        weather_note=note.strip(),
        findings=top,
        data_gaps=list(situation.get("data_gaps", [])),
        logo_dir=LOGO_DIR,
    )
