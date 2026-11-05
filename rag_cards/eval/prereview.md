# Pre-review of the 29 cards with conditions (Claude, 2026-11-05)

These 29 cards are the ones the brief can trigger. Nothing here is marked `reviewed`: approving doctrine is the planning cell's call.
Each line gives a recommendation and the reason. Applying it means editing `rag_cards/cards/<id>.yaml` and setting `status: reviewed`, or deleting the file.

## Keep (core planning value), set `reviewed` after reading the quote

| card | why | check before approving |
|---|---|---|
| `ege_risk_thresholds` (GDO p.79) | Flash-over conditions: T > 35 °C and RH < 30 % in the same hour | The quote also gives wind 20–50 km/h; consider adding `wind_speed_kmh >= 20` and `<= 50` to the same `each` group. |
| `ege_risk_thresholds_e30f` (GDO p.39) | "Règle des 30": slope, temperature, humidity and wind all at 30 | The quote writes the slope as 30°. Many sources give the rule as 30 %; check the GDO intent. The adapter provides both. |
| `agricole_risque_moisson_temps` (GDO p.25) | Harvest fires: T ≥ 30 °C and RH < 30 % | none |
| `eg_conditions_hygrometrie_inf_30` (GDO p.36) | RH < 30 %: ignition and spread strongly aggravated | none |
| `propagation_risk_humidity` (GDO p.36) | RH > 50 %: low ignition risk, slower spread | Informative (lowers concern). Keep it if the brief should also show reassuring rules. |
| `temp_30_penibilite_personnel` (GDO p.35) | > 30 °C: crew hardship and dehydration | none |
| `temp_35_c_aggravant` (GDO p.35) | > 35 °C: aggravating factor | none |
| `ege_relief_conditions_plateau` (GDO p.79) | Plateau: carpet-of-fire flash-over even in sparse vegetation | Needs relief data (unknown on Rebaute). |
| `relief_col_danger` (GDO p.34) | Cols open the spread cone | Same idea as `croute_col`; keep one. |
| `distance_sapeurs_pompiers_rte` (GDO p.89) | Stay > 5 m from RTE works even when de-energised | Needs power-line data. |
| `vent_operatoire_max` (aerial guide p.33) | Fokker 27 drop limit: wind > 27 km/h | The statement does not name the aircraft; add "Fokker 27" to it. |
| `vent_max_op` (p.29), `vent_max_op_2` (p.37) | Drop wind limits 36 and 45 km/h | Same: name the aircraft (see each page's heading). |

## Keep, low priority (aircraft availability at base)

| card | why |
|---|---|
| `vent_limit_ground_rolling` (p.20), `vent_limit_ground_movement` (p.30), `vent_roulage_sol_limite` (p.24), `wind_limit_100kmh` (p.57) | Taxiing stopped at 75, 96 and 100 km/h means aircraft are grounded. Useful for the planning cell, but it is base wind, not fire wind. `vent_roulage_sol_limite` and `vent_limit_ground_movement` repeat the same 96 km/h rule for two aircraft. |
| `vent_decollage_atterrissage_limite` (p.24), `wind_limit_takeoff_landing` (p.20), `wind_limit_takeoff_landing_2` (p.30) | Crosswind limits. The condition uses mean wind, which is an approximation; mark `needs_local_data: [crosswind]` or accept the approximation. |

## Fix

| card | problem | fix |
|---|---|---|
| `eg_conditions_foehn_hygrometrie_inf_10` (GDO p.36) | The two conditions (≤ 10 and ≤ 5) are redundant, and the sentence describes foehn, not a rule | Keep only `relative_humidity_pct <= 10`, set `kind: principle`, or delete it. |
| `croute_col` (Var DFCI p.36) | Duplicate of `relief_col_danger` | Delete one. |
| `sncf_commander_clarity` (ip07 p.18) | Drôme (SDIS 26) instruction, not national doctrine | Keep only if local instructions are wanted in the Aude; otherwise delete. |

## Delete (not useful for a planning cell during a fire)

| card | why |
|---|---|
| `vent_thresholds_classification` (aerial guide p.81) | A wind classification table; "wind < 20 km/h" alone means nothing as a rule |
| `temp_40_frequentisation` (GDO p.35) | A climate trend statement, not a rule |
| `agricultural_cut_maintenance` (Var DFCI p.20) | Maintenance of crop gaps: prevention works, not fire time |
| `debroussaillement_houppiers_cote_aval` (p.26), `debroussaillement_houppiers_topographie_favorable` (p.25) | Design rules for DFCI tracks |
| `pente_long_durabilite` (BdR DFCI p.16) | Track design (most durable slope) |

**Summary:**
- **keep:** 13 now, plus 7 low priority;
- **fix:** 3;
- **delete:** 6.

The Rebaute brief only triggers `propagation_risk_humidity` and `vent_operatoire_max`, so reviewing those two first makes the brief fully reviewed for that fire.
