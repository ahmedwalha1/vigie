"""LLM prompt rendering with ranking, token budgeting, and spatial focus (F-5, F-8; FR-37).

Serializes the Situation Object to structured operational French text tailored
for prompting local/offline LLMs (7B-8B models) within strict context limits (1-2k tokens).
Prioritizes critical/high findings, orders by ETA, and filters by spatial focus if specified.
"""

from __future__ import annotations

import math
import re
from typing import Any

import pyproj
from shapely.geometry import Point, shape

from cell.situation.model import Finding, SituationObject, hplus

transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def _point_distance_to_focus_m(
    coords_4326: list[float] | None,
    focus: dict[str, Any],
) -> float:
    """Calculate distance in meters between finding coordinates and spatial focus."""
    if not coords_4326 or len(coords_4326) < 2:
        return 999999.0

    lon, lat = coords_4326[0], coords_4326[1]
    fx, fy = transformer_4326_to_2154.transform(lon, lat)
    f_pt = Point(fx, fy)

    focus_type = focus.get("type", "point").lower()
    if focus_type == "point":
        f_coords = focus.get("coordinates") or [0.0, 0.0]
        flon, flat = f_coords[0], f_coords[1]
        target_x, target_y = transformer_4326_to_2154.transform(flon, flat)
        return float(f_pt.distance(Point(target_x, target_y)))

    if focus_type in ("polygon", "geometry"):
        geom_dict = focus.get("geometry") or focus
        try:
            poly_4326 = shape(geom_dict)
            from shapely.ops import transform
            poly_2154 = transform(transformer_4326_to_2154.transform, poly_4326)
            return float(poly_2154.distance(f_pt))
        except Exception:
            return 0.0

    return 0.0


def render_for_llm(
    situation: SituationObject,
    focus: dict[str, Any] | None = None,
    max_tokens: int = 2000,
    horizon_min: float | None = None,
) -> str:
    """Render Situation Object to structured operational French context string (FR-37).

    Args:
        situation: Complete SituationObject.
        focus: Optional spatial focus dict:
            {"type": "point", "coordinates": [lon, lat], "radius_m": 1000.0}
        max_tokens: Approximate token budget (default 2000 tokens ~ 7500 chars).
        horizon_min: Analysis window chosen by the user (minutes since t0): only what happens up to then is rendered.
    """
    lines: list[str] = []

    def within(t: float | None) -> bool:
        return horizon_min is None or (t is not None and t <= horizon_min)

    inc = situation.incident
    inc_name = inc.get("name", "Incidence de feu")
    dept = inc.get("departement", "Inconnu")
    t0_str = inc.get("t0", "Inconnu")
    dur_min = inc.get("duration_min", 0.0)

    # Header
    lines.append(f"# SITUATION OPÉRATIONNELLE — INCENDIE : {inc_name.upper()}")
    if horizon_min is None:
        lines.append(f"Département : {dept} | t0 : {t0_str} | Horizon simulé : {dur_min:.0f} min ({dur_min / 60.0:.1f} h)")
    else:
        # the simulated duration is hidden: the LLM must not know (or talk about) anything past the window
        lines.append(f"Département : {dept} | t0 : {t0_str}")
        lines.append(f"Fenêtre d'analyse : de H+0 à {hplus(horizon_min)}. La situation ci-dessous s'arrête à {hplus(horizon_min)} ; "
                     "il n'existe aucune donnée au-delà.")
    lines.append("")

    # Cinétique & Propagation (per-hour series cut at the window)
    spread = situation.spread
    areas = spread.get("area_ha", [])
    times = spread.get("time_min", [])
    if horizon_min is not None and len(times) == len(areas):
        areas = [a for a, t in zip(areas, times, strict=True) if t <= horizon_min] or areas[:1]
    hours = None if horizon_min is None else max(1, math.ceil(horizon_min / 60))
    head_ros = spread.get("head_ros_m_min", [])[:hours]
    head_dir = spread.get("head_dir_deg", [])[:hours]
    final_area = areas[-1] if areas else 0.0
    max_ros = max(head_ros) if head_ros else 0.0
    avg_ros = sum(head_ros) / len(head_ros) if head_ros else 0.0
    last_dir = head_dir[-1] if head_dir else 0.0

    lines.append("## 1. CINÉTIQUE ET PROPAGATION DU FRONT")
    lines.append(f"- Surface brûlée estimée : {final_area:.1f} ha")
    lines.append(f"- Vitesse de tête (ROS) : moyenne {avg_ros:.1f} m/min | maximale {max_ros:.1f} m/min")
    lines.append(f"- Direction principale de propagation : cap {last_dir:.0f}°")

    for ev in (e for e in spread.get("events", []) if within(e.get("hour", 0) * 60)):
        # value is the measured change in head speed (spread.py); the detection thresholds are not reported
        v = ev.get("value")
        kind_fr = f"ralentissement de la tête (−{v} %)" if ev.get("kind") == "stall" else f"accélération de la tête (+{v} %)"
        lines.append(f"- Événement cinétique à H+{ev.get('hour')} : {kind_fr}")

    for note in spread.get("consistency_notes", []):
        hour = re.match(r"Hour (\d+):", note)  # notes are written as "Hour N: ..." by spread.check_wind_consistency
        if hour and not within(int(hour.group(1)) * 60):
            continue
        lines.append(f"- Note cohérence propagation/vent : {note}")
    lines.append("")

    # Conditions Météorologiques & Sécheresse
    weather = situation.weather
    dryness = weather.get("dryness", {})
    lines.append("## 2. CONDITIONS MÉTÉOROLOGIQUES ET SÉCHERESSE")
    if not weather.get("hourly"):
        lines.append("- Météo INDISPONIBLE : aucune donnée de vent, température ni humidité pour cette période.")
    if dryness:
        lines.append(
            f"- Indice de sécheresse : classe {str(dryness.get('class')).upper()} "
            f"({dryness.get('days_since_rain')} jours sans pluie significative, "
            f"Tmax 7j {dryness.get('tmax_7d_mean')}°C, RH min {dryness.get('rh_min')}%)"
        )
    else:
        lines.append("- Indice de sécheresse : inconnu (historique météo indisponible)")
    lines.append(f"- Coucher du soleil local : {weather.get('sunset_local') or 'Non renseigné'}")

    for shift in (s for s in weather.get("wind_shifts", []) if within(s.get("time_min", 0))):
        lines.append(
            f"- Alerte bascule de vent : rotation de {shift.get('delta_deg')}° "
            f"({shift.get('from_deg')}° → {shift.get('to_deg')}°) à {hplus(shift.get('time_min', 0))}"
        )
    for gust in (g for g in weather.get("gust_peaks", []) if within(g.get("time_min", 0))):
        lines.append(f"- Pic de rafale : {gust.get('gust_kmh')} km/h à {hplus(gust.get('time_min', 0))}")
    lines.append("")

    # Collect and rank all findings
    all_findings = situation.all_findings()
    in_scope_findings: list[Finding] = []
    excluded_count = 0

    focus_radius = float(focus.get("radius_m", 1000.0)) if focus else 1000.0

    for f in all_findings:
        if not within(f.eta_min):
            continue
        if focus is not None:
            coords = f.geometry_ref.coordinates
            dist = _point_distance_to_focus_m(coords, focus)
            if dist > focus_radius:
                excluded_count += 1
                continue
        in_scope_findings.append(f)

    # Sort: critical first, then high, then medium, then low; within severity by eta_min.
    # Inhabited-quarter findings come after the others of the same severity, biggest first: the habitat totals
    # below cover them, and hundreds of 1-building quarters used to push roads, sites and terrain out of the budget.
    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}

    def rank(f: Finding) -> tuple[int, int, float]:
        if f.id.startswith("exp:wui"):
            return (sev_rank.get(f.severity, 4), 1, -float(f.details.get("building_count", 0)))
        return (sev_rank.get(f.severity, 4), 0, f.eta_min if f.eta_min is not None else 99999)

    in_scope_findings.sort(key=rank)

    lines.append("## 3. CONSTATS OPÉRATIONNELS ET MENACES QUALIFIÉES")
    if focus is not None:
        lines.append(f"*(Focalisation spatiale active : rayon {int(focus_radius)}m — {excluded_count} constats hors secteur omis)*")

    # Totals computed here, so the LLM never adds up building counts itself
    wui = [f for f in in_scope_findings if f.id.startswith("exp:wui")]
    for zone, label in (("inner", "à moins de 50 m"), ("outer", "à 50-100 m")):
        zs = [f for f in wui if f.details.get("zone_type") == zone]
        if zs:
            n_all = sum(int(f.details.get("building_count", 0)) for f in zs)
            n_t0 = sum(int(f.details.get("building_count", 0)) for f in zs if f.eta_min is not None and f.eta_min <= 0)
            lines.append(f"- Bilan habitat {label} du combustible : {len(zs)} quartier{'s' if len(zs) > 1 else ''}, {n_all} bâtiments au total, "
                         f"dont {n_t0} atteints dès le début de la simulation")

    finding_lines: list[str] = []
    if not in_scope_findings:
        lines.append("- Aucun enjeu menacé ou constat critique identifié dans la zone.")
    else:
        for f in in_scope_findings:
            eta_tag = hplus(f.eta_min) if f.eta_min is not None else "Échéance indéterminée"
            sev_tag = f.severity.upper()

            extra_info = ""
            if f.evac_window_min is not None:
                if f.evac_window_min <= 0:
                    extra_info += f" | FENÊTRE ÉVACUATION DÉPASSÉE ({f.evac_window_min:.0f}min)"
                else:
                    extra_info += f" | Fenêtre évacuation : {f.evac_window_min:.0f}min"

            if "safety_note" in f.details:
                extra_info += f" | Sécurité : {f.details['safety_note']}"

            finding_lines.append(f"- [{sev_tag} | {eta_tag}] {f.title}{extra_info}")

    head = lines
    lines = [""]

    # Logistique et Ressources en Eau
    water = situation.water
    lines.append("## 4. LOGISTIQUE HYDRAULIQUE ET ACCÈS")
    near_flanks = [w for w in water.near_flanks if within(w.get("hour", 0) * 60)]
    uncovered = [f for f in water.uncovered_exposed_zones if within(f.eta_min)]
    if near_flanks:
        lines.append(f"- Points d'eau exploitables à proximité des flancs (< 500m) : {len(near_flanks)} recensés")
        for wp in sorted(near_flanks, key=lambda w: w.get("distance_m") or 0)[:5]:
            lines.append(f"  • {wp.get('name')} ({wp.get('source_type')}) à {wp.get('distance_m')}m du front actif")
    else:
        lines.append("- Aucun point d'eau à moins de 500m des flancs actifs identifié.")

    if uncovered:
        lines.append(f"- Zones avec déficit d'alimentation en eau (> 1000m) : {len(uncovered)}")

    lines.append("")

    # Lacunes de Données (Data Gaps)
    if situation.data_gaps:
        lines.append("## 5. LIMITES DU MODÈLE ET LACUNES DE DONNÉES (DATA GAPS)")
        for gap in situation.data_gaps:
            lines.append(f"- {gap}")
        lines.append("")

    # Budget (approx 3.8 chars per token in French): the ranked findings give way first, lowest priority last in the list,
    # so water and data gaps always reach the LLM (the note said water points were "non spécifiés" when they were cut).
    max_chars = int(max_tokens * 3.8)
    room = max_chars - len("\n".join(head + lines)) - 80
    kept: list[str] = []
    for line in finding_lines:
        if len(line) + 1 > room:
            break
        kept.append(line)
        room -= len(line) + 1
    if len(kept) < len(finding_lines):
        kept.append(f"- … {len(finding_lines) - len(kept)} constats moins prioritaires omis (budget de contexte)")
    full_text = "\n".join(head + kept + lines)

    # Last resort when even the fixed sections exceed the budget
    if len(full_text) > max_chars:
        full_text = full_text[:max_chars] + "\n\n... *(Fin du contexte tronquée pour respecter le budget de tokens)*"

    return full_text
