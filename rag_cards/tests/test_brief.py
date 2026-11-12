from rag_cards.brief import section
from rag_cards.schema import Card

SRC = {"doc": "Guide-emploi-moyens-aeriens", "page": 33, "quote": "Vent nul ou max. : 15 nds (27 km/h)"}
WIND = Card(id="vent_max", source=SRC, kind="threshold", statement="Le Canadair opère jusqu'à 27 km/h de vent.",
            action="Prévoir d'autres moyens si le vent dépasse 27 km/h.", when=[{"term": "wind_speed_kmh", "op": ">", "value": 27}])
PLATEAU = Card(id="plateau", source={**SRC, "page": 79}, kind="rule", statement="Tapis de feu possible sur plateau.", action="Signaler.",
               when=[{"term": "terrain_form", "op": "==", "value": "plateau"}])


def test_section_cites_and_explains_from_data_only():
    rows = [{"wind_speed_kmh": 22.0, "_hour": 1}, {"wind_speed_kmh": 33.4, "_hour": 2}]
    text, cites = section(rows, [WIND, PLATEAU])
    assert "vent moyen 33.4 > 27 (H+2)" in text and "[C1]" in text
    assert "À vérifier" in text and "relief" in text  # plateau: no terrain data -> unknown, missing data named
    assert [c["page"] for c in cites] == [33, 79] and "fiche non relue" in text


def test_no_rule_triggered():
    text, cites = section([{"wind_speed_kmh": 10.0, "_hour": 1}], [WIND])
    assert "Aucune règle conditionnelle" in text and cites == []


def test_blank_action_shows_doctrine_only():
    card = WIND.model_copy(update={"action": ""})
    text, _ = section([{"wind_speed_kmh": 33.4, "_hour": 2}], [card])
    assert "Doctrine" in text and "Piste d'action" not in text


def test_action_shown_only_on_reviewed_cards():
    rows = [{"wind_speed_kmh": 33.4, "_hour": 2}]
    draft, _ = section(rows, [WIND])
    reviewed, _ = section(rows, [WIND.model_copy(update={"status": "reviewed"})])
    assert "Piste d'action" not in draft and "Prévoir d'autres moyens" in reviewed and "fiche non relue" not in reviewed
