from rag_cards import applicable as app
from rag_cards import brief

SIT = {"weather": {"hourly": [{"wind_kmh": 10}, {"wind_kmh": 20}, {"wind_kmh": 33}]},
       "exposure": [{"id": "near", "eta_min": 30, "details": {}}, {"id": "far", "eta_min": 200, "details": {}}]}


def test_horizon_drops_later_hours_and_places(monkeypatch):
    seen = []
    monkeypatch.setattr(app, "match", lambda rows, *a, **k: seen.append(rows) or [])
    monkeypatch.setattr(brief, "match", lambda rows, *a, **k: [])
    app.applicable(SIT, horizon_min=90)
    kept = seen[0]
    assert [r["_hour"] for r in kept if "_hour" in r] == [1, 2]  # hour 3 starts at 120 min, after the window
    assert [r["_finding"] for r in kept if "_finding" in r] == ["near"]
    app.applicable(SIT)  # no window: everything
    assert len(seen[1]) == 5
