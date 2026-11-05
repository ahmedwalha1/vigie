"""The ONLY file that knows the app's data: Vigie situation.json -> rows of vocabulary terms for match.py.
When the data source changes, rewrite this file; reviewed cards stay valid."""

import math

FUEL = {"forest_conifer": "résineux", "forest_broadleaf": "feuillus", "shrubland": "garrigue", "heath": "landes",
        "crop": "cultures"}  # ponytail: coarse land-cover classes; species-level vegetation needs a better fuel map


def rows(situation: dict) -> list[dict]:
    """One row per forecast hour (weather, slope and fuel at the head), one per exposed place or dead end."""
    w = situation.get("weather", {})
    slope = situation.get("terrain", {}).get("front_slope_by_hour", [])
    fuel = situation.get("fuel", {}).get("head_path_classes", [])
    out = []
    for i, h in enumerate(w.get("hourly", [])):  # ponytail: hourly[i] is taken as simulation hour i+1
        row = {"air_temperature_c": h.get("temp_c"), "relative_humidity_pct": h.get("rh_pct"),
               "wind_speed_kmh": h.get("wind_kmh"), "wind_gust_kmh": h.get("gust_kmh"), "_hour": i + 1}
        if i < len(slope) and slope[i].get("mean_slope_deg") is not None:
            row["slope_deg"] = slope[i]["mean_slope_deg"]
            row["slope_pct"] = round(math.tan(math.radians(row["slope_deg"])) * 100, 1)
        if i < len(fuel) and fuel[i].get("fuel_class") in FUEL:
            row["vegetation_type"] = FUEL[fuel[i]["fuel_class"]]
        out.append(row)
    for f in situation.get("exposure", []):  # a list of findings
        out.append({"buildings_exposed": f.get("details", {}).get("building_count"), "fire_arrival_min": f.get("eta_min"),
                    "_finding": f.get("id")})
    for f in situation.get("access", {}).get("dead_ends_affected", []):
        out.append({"dead_end_road": True, "fire_arrival_min": f.get("eta_min"), "_finding": f.get("id")})
    return [{k: v for k, v in r.items() if v is not None} for r in out]
