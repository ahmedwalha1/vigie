"""Tests for LLM prompt rendering (T-25, FR-37)."""

from datetime import UTC, datetime

from cell.situation.model import (
    AccessAnalysis,
    Finding,
    FuelAnalysis,
    GeometryRef,
    SituationObject,
    TerrainAnalysis,
    WaterAnalysis,
)
from cell.situation.render import render_for_llm


def _make_dummy_situation() -> SituationObject:
    now = datetime(2026, 8, 1, 14, 0, tzinfo=UTC)
    inc = {
        "id": "test_inc",
        "name": "Test Fire",
        "departement": "11",
        "t0": now.isoformat(),
        "duration_min": 180.0,
        "crs": "EPSG:2154",
        "bbox": [600000.0, 6200000.0, 605000.0, 6205000.0],
    }
    spread = {
        "area_ha": [10.0, 25.0, 50.0],
        "head_ros_m_min": [12.0, 18.0, 15.0],
        "head_dir_deg": [315.0, 310.0, 320.0],
        "events": [{"kind": "accel", "hour": 2, "value": 120}],
        "consistency_notes": ["Vent et propagation alignés."],
    }
    weather = {
        "dryness": {"class": "severe", "days_since_rain": 14, "tmax_7d_mean": 33.5, "rh_min": 18.0},
        "wind_shifts": [{"from_deg": 300, "to_deg": 350, "delta_deg": 50, "time_min": 60}],
        "gust_peaks": [{"gust_kmh": 65, "time_min": 90}],
        "sunset_local": "21:15",
    }

    f1 = Finding(
        id="f1",
        kind="exposure",
        severity="critical",
        title="Camping menacé dans le vallon",
        eta_min=45.0,
        evac_window_min=15.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.5, 43.1]),
        details={"safety_note": "Alerter la gendarmerie immédiatement"},
    )
    f2 = Finding(
        id="f2",
        kind="road_cut",
        severity="high",
        title="Voie D123 coupée",
        eta_min=30.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.51, 43.11]),
        details={},
    )
    f3 = Finding(
        id="f3",
        kind="hazard",
        severity="low",
        title="Poste électrique éloigné",
        eta_min=120.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.8, 43.5]),  # far away
        details={},
    )

    return SituationObject(
        incident=inc,
        spread=spread,
        weather=weather,
        exposure=[f1],
        access=AccessAnalysis(roads_cut=[f2]),
        terrain=TerrainAnalysis(),
        fuel=FuelAnalysis(),
        hazards=[f3],
        water=WaterAnalysis(
            near_flanks=[{"name": "Citerne C1", "source_type": "cistern", "distance_m": 150}],
            uncovered_exposed_zones=[],
        ),
        data_gaps=["Pas de cadastre haute résolution"],
    )


def test_render_for_llm_full():
    sit = _make_dummy_situation()
    rendered = render_for_llm(sit)

    assert "# SITUATION OPÉRATIONNELLE — INCENDIE : TEST FIRE" in rendered
    assert "Département : 11" in rendered
    assert "## 1. CINÉTIQUE ET PROPAGATION DU FRONT" in rendered
    assert "Surface brûlée estimée : 50.0 ha" in rendered
    assert "## 2. CONDITIONS MÉTÉOROLOGIQUES ET SÉCHERESSE" in rendered
    assert "classe SEVERE" in rendered
    assert "Alerte bascule de vent" in rendered
    assert "## 3. CONSTATS OPÉRATIONNELS ET MENACES QUALIFIÉES" in rendered
    assert "[CRITICAL | H+45 min] Camping menacé dans le vallon" in rendered
    assert "Fenêtre évacuation : 15min" in rendered
    assert "[HIGH | H+30 min] Voie D123 coupée" in rendered
    assert "[LOW | H+2 h] Poste électrique éloigné" in rendered
    assert "## 4. LOGISTIQUE HYDRAULIQUE ET ACCÈS" in rendered
    assert "Citerne C1" in rendered
    assert "## 5. LIMITES DU MODÈLE ET LACUNES DE DONNÉES (DATA GAPS)" in rendered
    assert "Pas de cadastre haute résolution" in rendered


def test_render_keeps_only_what_happens_within_the_analysis_window():
    """User analyses H+0 to H+40 min: later findings and events are left out, earlier ones kept."""
    sit = _make_dummy_situation()  # findings at 30, 45 and 120 min; accel at H+2; wind shift at 60; gust at 90
    sit.incident["duration_min"] = 720
    sit.spread["consistency_notes"] = ["Hour 2: fire head spread direction (200.0°) deviates by 80.0° ..."]
    sit.water.near_flanks = [{"hour": 1, "name": "Bassin tôt", "source_type": "pond", "distance_m": 10},
                             {"hour": 5, "name": "Bassin tard", "source_type": "pond", "distance_m": 5}]
    rendered = render_for_llm(sit, horizon_min=40)
    assert "Fenêtre d'analyse : de H+0 à H+40 min" in rendered
    assert "Voie D123 coupée" in rendered
    assert "Camping menacé" not in rendered and "Poste électrique" not in rendered
    assert "Alerte bascule de vent" not in rendered and "Pic de rafale" not in rendered
    assert "accélération" not in rendered
    # nothing tells the model the simulation goes on after the window
    assert "720" not in rendered and "Hour 2" not in rendered
    at_2h = render_for_llm(sit, horizon_min=120)
    assert "Bassin tôt" in at_2h and "Bassin tard" not in at_2h
    full = render_for_llm(sit)
    assert "Fenêtre d'analyse" not in full and "Horizon simulé : 720 min" in full and "Hour 2" in full


def test_render_reports_the_measured_spread_change_not_the_threshold():
    """The brief copied "+100%" (the detection threshold) when the head sped up by 168 %."""
    sit = _make_dummy_situation()
    sit.spread["events"] = [{"kind": "acceleration", "hour": 2, "value": 168.2}, {"kind": "stall", "hour": 3, "value": 64.2}]
    rendered = render_for_llm(sit)
    assert "H+2 : accélération de la tête (+168.2 %)" in rendered
    assert "H+3 : ralentissement de la tête (−64.2 %)" in rendered
    assert "+100%" not in rendered and "-50%" not in rendered


def test_render_gives_building_totals_so_the_llm_does_not_add():
    """The brief needs totals; code computes them (the LLM summed 31 + 12 + ... into invented numbers)."""
    sit = _make_dummy_situation()

    def wui(i: int, zone: str, n: int, eta: float) -> Finding:
        return Finding(id=f"exp:wui:{i}", kind="exposure", severity="critical", title=f"Quartier {i}", eta_min=eta,
                       geometry_ref=GeometryRef(type="point", coordinates=[2.5, 43.1]),
                       details={"zone_type": zone, "building_count": n})

    sit.exposure += [wui(1, "inner", 31, 0.0), wui(2, "inner", 12, 0.0), wui(3, "inner", 4, 90.0), wui(4, "outer", 7, 0.0)]
    rendered = render_for_llm(sit)
    assert "Bilan habitat à moins de 50 m du combustible : 3 quartiers, 47 bâtiments au total, dont 43 atteints dès le début" in rendered
    assert "Bilan habitat à 50-100 m du combustible : 1 quartier, 7 bâtiments au total, dont 7 atteints dès le début" in rendered


def test_render_for_llm_spatial_focus():
    sit = _make_dummy_situation()
    # Focus around [2.5, 43.1] with 2km radius
    focus = {
        "type": "point",
        "coordinates": [2.5, 43.1],
        "radius_m": 2000.0,
    }
    rendered = render_for_llm(sit, focus=focus)

    assert "Focalisation spatiale active : rayon 2000m" in rendered
    assert "Camping menacé dans le vallon" in rendered
    # f3 is at 2.8, 43.5 which is tens of kilometers away -> excluded
    assert "Poste électrique éloigné" not in rendered
    assert "1 constats hors secteur omis" in rendered


def test_render_for_llm_token_budget_truncation():
    sit = _make_dummy_situation()
    # Force very small budget
    rendered = render_for_llm(sit, max_tokens=50)
    assert len(rendered) <= int(50 * 3.8) + 100
    assert "tronquée pour respecter le budget de tokens" in rendered


def test_budget_drops_low_priority_findings_not_water_or_data_gaps():
    """Ribaute: 70+ findings filled the budget and cut sections 4-5, so the note said water points were "non spécifiés"."""
    sit = _make_dummy_situation()
    sit.hazards += [
        Finding(id=f"h{i}", kind="hazard", severity="low", title=f"Poste électrique secondaire numéro {i} en lisière",
                eta_min=150.0, geometry_ref=GeometryRef(type="point", coordinates=[2.5, 43.1]))
        for i in range(300)
    ]
    rendered = render_for_llm(sit)
    assert "tronquée" not in rendered
    assert "Camping menacé dans le vallon" in rendered  # critical findings come first and stay
    assert "## 4. LOGISTIQUE HYDRAULIQUE ET ACCÈS" in rendered and "Citerne C1" in rendered
    assert "Pas de cadastre haute résolution" in rendered
    assert "constats moins prioritaires omis" in rendered
