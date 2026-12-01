# Ribaute ground-truth test (2026-11-09)

Ground truth: the national RETEX of the Ribaute fire (Aude, 5–28 Aug 2025), presented at ENSOSP on 2 June 2026. Facts and slide numbers are in `rag_cards/eval/ribaute.yaml`. The RETEX is not ingested in the doctrine base, so it cannot leak into the search results.

Incidents:
- `81b4403687f6426c9d1b495b00e72682`: the original test incident.
- `5318b63e6f0449ef95c278127df1b8eb`: the same 235 polygons with the real t0, **2025-08-05 16:16 Europe/Paris**. The polygons start at 2,056 ha, so the offset between ignition and the first polygon is unknown, probably 1–2 h.

## 1. The original test used the wrong day
- **No t0 was given, so `validate.py` set it to *now*** (2026-10-09 14:53).
  - The `t0_defaulted` warning stays in `validation.json`. It never reaches `data_gaps` or the brief.
- **Every weather fact therefore described October 2026:**

  | Field | October 2026 (wrong) | 5 Aug 2025 (archive) |
  |---|---|---|
  | RH | 44% | 21% |
  | Temperature | 16.7 °C | 32.6 °C |
  | Wind | 33 km/h | 30 km/h WNW, gusts 61 km/h |
  | Rain over 15 days | 82 mm | 12 mm |
  | Days since rain | 0 | 14 |
  | Dryness | "low" | "extreme" |

- **Doctrine cards (rag_cards):**
  - October: 2 applied.
  - Real day: 5 apply:
    - RH < 30%: ignition and spread strongly aggravated;
    - above 30 °C: strain on personnel;
    - harvest-period risk;
    - the Canadair wind limit;
    - RH ≥ 50% for the night hours.
  - The EGE card (T ≥ 35 °C) and the E30F card (front slope 14°, not 30°) correctly do not apply.

## 2. Bugs found and fixed
- **Hourly weather always came from the Open-Meteo *forecast* API, which has no data for past dates.**
  - The build fell back to `offline-fallback` with an empty hourly series, and terrain analysis then crashed.
  - Fix: windows that ended more than `thresholds.weather.archive_after_days` (5) days ago use the archive API.
  - A test was added. 123 app tests pass.
- **The Aude road-graph cache (`data/cache/11/graph/roads.pkl`, 9 Oct) no longer unpickled** with pandas 2.3.3.
  - It was rebuilt with `build-cache --dept 11 --step graph --force`; the old file is kept as `roads.pkl.bak-2026-11-09`.
  - The new graph counts 22,051 dead ends and 27,751 single-access zones, against 63,503 and 45,358 before. That is consistent with the linear dead-end rewrite of 9 Oct (decisions log, T-12).
  - Access findings are therefore not comparable between the two incidents.

## 3. Situation vs reality

| Fact (RETEX) | Vigie | Verdict |
|---|---|---|
| 16,000 ha travelled (11,133 burned) in 3 days | Simulation reaches 19,954 ha in 12 h | The polygons overstate the extent by ~25% and compress the time. The scenario is plausible as a worst case, not as a replay. |
| Head speed 3.2–8.2 km/h (p.16) | Head ROS 5–75 m/min (0.3–4.5 km/h) | The simulation's head is 2–4× slower than reality while its area is larger: the growth comes from the flanks. |
| Intensity 17,925–95,462 kW/m, 2–9.5× the GDO's 10,000 | Not computed | Gap: no intensity estimate, so no "unmanageable fire" finding. |
| Safe distance 64–340 m for 90 s (p.16) | Not computed | Gap: no safety-distance finding (`safety` list is empty). |
| 3 campsites protected | Not seen | Gap: the OSM extract (`D:/osm/.../aude`) has no `tourism=camp_site` layer. `data_gaps` says "Campings non traités", but the brief cannot raise it. |
| 1,132 buildings within 50 m of the front | 2,713 inside the final perimeter, 1,008 within 50 m outside it, 3,363 in total | About 3× the real count. Expected from the larger simulated perimeter and the 12 villages that were defended. Usable as an upper bound. |
| Extreme dryness, RH 21%, 32.6 °C, 30 km/h wind | Weather card correct; only the 3 gust peaks become findings | Gap: dryness "extreme" and RH < 30% produce no finding by themselves. Only the doctrine cards raise them. |
| Cellule anticipation activated at 18:30 (2 h 14 after ignition) | - | No comparison possible: Vigie has no notion of command build-up. |

## 4. Doctrine search on 14 questions the cell would have asked
Production search (fused + rerank), top 5 read by Claude.
- **Useful doctrine found (7):**
  - an intensity above 10,000 kW/m is not manageable from the ground (GDO p.71);
  - campsites: confinement is the rule, evacuation the exception "notamment pour … les campings" (GDO p.102);
  - protection of houses (GTO p.22–23, SDIS 84 p.21);
  - reception of reinforcement columns (ONO p.56, p.30);
  - air coordination (GDO p.130, aerial guide p.94–97);
  - multi-day logistics (ONO p.30, p.33);
  - FORMISC engineering detachments (ONO p.27–28).
- **Partial (4):**
  - when to activate a PC de site or cellule anticipation: only its composition (SDIS 34 p.86);
  - mega-fire command (GDO p.143–147);
  - a seriously injured firefighter (Soutien p.50);
  - a closed motorway (SDIS 43, SDIS 84).
- **Missing (3):**
  - safe distances from radiant heat (the RETEX table itself is the best source seen);
  - transmissions when telecom and power networks are down;
  - strategy in a steep massif with few DFCI tracks.

## 5. What this says about the capability
- **The doctrine side holds up.** 11 of 14 real-fire questions return relevant doctrine, and card matching is correct on real weather.
- **The weak points are upstream:** inputs (t0, campsites) and missing derived quantities (fire intensity, safety distance, dryness as a finding).
- **The largest risk found is silent wrong inputs.** A defaulted t0 changed every weather-based conclusion without any visible warning in the brief.

## Open items (not done)
1. ~~Put `t0_defaulted` in `data_gaps` and the brief, or require t0 for a build.~~ Done 2026-11-30: t0 is required (`t0_missing`).
2. Stop the `offline-fallback` from inventing dryness values (moderate, 5 days, 28 °C, 35%) and a sunrise of 2026-07-15. Mark weather as unknown instead. Done 2026-11-30: weather is marked unavailable.
3. Add a campsite layer (OSM `tourism=camp_site`; new data, needs a download) and bring campsites back into sensitive sites (PRD A-21).
4. Consider an intensity / safety-distance estimate and a dryness finding. These would be new analyses and need a design decision.
