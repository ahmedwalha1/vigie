from rag_cards.match import APPLIES, NA, UNKNOWN, evaluate, match
from rag_cards.schema import Card

SRC = {"doc": "gdo", "page": 79, "quote": "q"}
EGE = Card(id="ege", source=SRC, kind="rule", statement="s", action="a", links=[{"to": "repli", "type": "requires"}],
           when=[{"each": [{"term": "air_temperature_c", "op": ">", "value": 35},
                           {"term": "relative_humidity_pct", "op": "<", "value": 30}]}])
REPLI = Card(id="repli", source=SRC, kind="rule", statement="s", action="a",
             when=[{"term": "dead_end_road", "op": "==", "value": True}])


def test_same_hour_trap():
    hot_wet, cool_dry = {"air_temperature_c": 38, "relative_humidity_pct": 45}, {"air_temperature_c": 25, "relative_humidity_pct": 20}
    assert evaluate(EGE, [hot_wet, cool_dry])[0] == NA  # hot hour and dry hour are not the same hour
    assert evaluate(EGE, [hot_wet, {"air_temperature_c": 37, "relative_humidity_pct": 22}]) == (APPLIES, [1])


def test_missing_value_is_unknown_not_false():
    assert evaluate(EGE, [{"air_temperature_c": 38}])[0] == UNKNOWN
    assert evaluate(EGE, [{"air_temperature_c": 20}])[0] == NA  # false whatever the humidity
    assert evaluate(EGE, [])[0] == UNKNOWN


def test_requires_link_pulls_one_hop_and_applies_first():
    rows = [{"air_temperature_c": 38, "relative_humidity_pct": 20}]
    out = match(rows, [EGE, REPLI])
    assert [(r["card"].id, r["status"], r["via"]) for r in out] == [("ege", APPLIES, None), ("repli", APPLIES, "ege")]
    assert [r["card"].id for r in match([{"air_temperature_c": 20}], [EGE, REPLI])] == ["repli"]  # repli unknown, ege n/a


def test_rebaute_like_rows():
    from rag_cards.adapter import rows
    situation = {"weather": {"hourly": [{"temp_c": 16.7, "rh_pct": 44.0, "wind_kmh": 33.4}]},
                 "access": {"dead_ends_affected": [{"id": "de:1", "eta_min": 45.0}]}}
    r = rows(situation)
    assert r[0]["relative_humidity_pct"] == 44.0 and r[1] == {"dead_end_road": True, "fire_arrival_min": 45.0, "_finding": "de:1"}
    out = match(r, [EGE, REPLI])
    assert [(x["card"].id, x["status"]) for x in out] == [("repli", APPLIES)]  # 16.7 °C: no EGE on this forecast
