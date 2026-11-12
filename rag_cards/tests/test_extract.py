from rag_cards import extract


def test_hourly_conditions_of_one_quote_form_one_same_hour_group(monkeypatch):
    when = [{"term": "air_temperature_c", "op": ">", "value": 35}, {"term": "relative_humidity_pct", "op": "<", "value": 30},
            {"term": "terrain_form", "op": "==", "value": "plateau"}]
    monkeypatch.setattr(extract, "_chat", lambda *a: {"when": when})
    monkeypatch.setattr(extract, "verified", lambda q, c: True)
    assert extract.conditions("q", "") == [{"each": when[:2]}, when[2]]
    monkeypatch.setattr(extract, "_chat", lambda *a: None)  # failed call: no condition, never a crash
    assert extract.conditions("q", "") == []


def test_conditions_rejected_by_the_verifier_are_dropped(monkeypatch):
    when = [{"term": "air_temperature_c", "op": ">", "value": 35}, {"term": "wind_gust_kmh", "op": ">", "value": 22}]
    monkeypatch.setattr(extract, "_chat", lambda *a: {"when": when})
    monkeypatch.setattr(extract, "verified", lambda q, c: c["term"] != "wind_gust_kmh")
    assert extract.conditions("q", "") == [when[0]]
