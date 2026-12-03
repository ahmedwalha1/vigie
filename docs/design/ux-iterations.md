# Vigie UI: research, criteria and 11 tested rounds (2026-12-01)

Status 2026-12-02: round 13 is built into the app (`docs/04-design-brief.md` §15). Result (round 13): `prototype/synthese.html`, `prototype/note.html`, `prototype/connexion.html` (open in a browser; `#dark` in the URL for the dark theme): figures band on top, Geist, teal accent. Round 11 (before the human test) is kept in `prototype/v11/`. Screens: `screens/final_grid.png`. Human preference test (live, records answers): https://claude.ai/artifact/HArtAXmHHAR8cUcFCGpRLK Figma file with directions A, B, C and rounds 2–3: https://www.figma.com/design/Xiu2jy9HJyWSkgy68VySSw (the Starter plan's MCP call limit stopped Figma after round 3; rounds 4–11 are the HTML prototype, same design and tokens).

## 1. What tools like this do, and what the research says

| Finding | Source | What it changed here |
|---|---|---|
| A common operating picture fails when it is fragmented; it works on one screen, easy to read | [Esri, situational awareness](https://www.esri.com/en-us/industries/emergency-management/solutions/situational-awareness), [Walden dissertation on COPs](https://scholarworks.waldenu.edu/dissertations/16593) | Everything for the decision in one screen, no scrolling in Synthèse |
| Map dashboards: the map is the focal point, panels take only the room they need; few visible layers; muted basemap; same colours across linked views | [ArcGIS Calcite map + sidebar sample](https://developers.arcgis.com/calcite-design-system/sample-code/app-map-with-sidebar/), [ArcGIS web maps for dashboards](https://enterprise.arcgis.com/en/dashboards/11.0/reference/create-web-maps-for-dashboards.htm) | Map ≥ 55 % of the screen; muted relief basemap, main roads only; one colour scale shared by map, slider and list |
| Situation awareness has three levels: perception, comprehension, projection | Endsley, via [Opach et al., ISCRAM 2020](https://core.ac.uk/download/388349573.pdf) | Panel ordered **Maintenant** (state + one sentence of meaning) → **Prochaines échéances** → **Ce que le feu atteint** |
| Muted colour by default, saturated colour only for abnormal states; red for the highest priority only; never colour alone (≈ 8 % of men are red-green colour blind) | [INL control-room report](https://inldigitallibrary.inl.gov/sites/sti/sti/Sort_3259.pdf), [Fuji Electric HMI](https://americas.fujielectric.com/improving-operator-decision-making-through-better-hmi-design/), [Springer, operator cognition](https://link.springer.com/chapter/10.1007/978-3-030-47775-2_3) | One solid red block (the late ERP); urgency coded by shape too (filled / thick ring / thin ring / dot) |
| First impressions form in 50–500 ms; low visual complexity and a familiar layout are judged most appealing | [Tuch et al. 2012](https://research.google/pubs/the-role-of-visual-complexity-and-prototypicality-regarding-first-impression-of-websites-working-towards-understanding-aesthetic-judgments/), [Reinecke & Gajos 2013](https://kgajos.seas.harvard.edu/papers/reinecke13aesthetics.pdf) | Familiar header / tools / map / detail layout; 4 font sizes, 3 weights, 1 family; complexity measured each round |
| Incident command tools such as Tablet Command organise the map around base maps and toggleable layers | [Tablet Command mapping](https://www.tabletcommand.com/blog/tablet-command-mapping-and-wildland-response) | Layers stay in a left rail with one small panel per group |

## 2. Criteria and tests (each round)

Rubric (0–2 each): R1 map ≥ 55 %; R2 now / next / reach above the fold; R3 red rare; R4 colour never alone (deuteranopia simulation); R5 contrast ≥ 4.5:1 (3:1 large); R6 ≤ 5 sizes, ≤ 3 weights, 1 accent; R7 familiar layout; R8 plain French with units; R9 controls ≥ 32 px, one primary action; R10 squint test order: fire → most urgent item → primary action.

Automatic tests (`tests/`): `audit.js` in headless Edge (contrast of every text against its real background, sizes, weights, families, control heights, map share, panel fold, tab overflow, light and dark, 1440×900 and 1280×800); `uxtest.py` on screenshots (edge density and colourfulness, the complexity predictors of Reinecke & Gajos; Gaussian blur for the squint test; Machado 2009 deuteranopia simulation).

## 3. Rounds

| # | Change | Test result |
|---|---|---|
| 1 | Three directions in Figma: **A** docked classic (Inter), **B** key-figure band on top (Geist), **C** left navigation + written summary (Source Sans 3) | A 17/20, C 15 (map 54 %), B 14 (incident switch not visibly a control, 5 weights). All: 10–11 font sizes (R6 fail); ERP alert weak in squint (R10); reached vs within-1 h markers identical for deuteranopes (R4 fail). **A kept** |
| 2 | Type scale cut to 4 sizes / 3 weights; ERP alert solid red | R6 pass; squint order now fire → alert → button; alert text 6.7:1 |
| 3 | Map symbols coded by shape as well as colour (filled / thick ring / thin ring / small dot), same symbols in the list | R4 pass |
| 4 | HTML prototype (Figma limit); C's idea: one sentence of meaning above the figures (direction, then what comes next), not a repeat of the numbers | Panel overflows 198 px (R2 fail); "Note COS" tab wraps; dark-mode alert 2.68:1 (R5 fail, found by the audit) |
| 5 | One font family (tabular figures instead of mono); darker alert red in dark mode; tighter panel, 4 next deadlines | Contrast pass in both themes; still overflowing, tabs 13 px too wide |
| 6 | Panel 460 px; slider track uses the fire's hour colours, so it is the hour legend | Tabs fit; fold fits at 1440×900; map 59.4 % |
| 7 | Dark theme reviewed; floating "Légende" removed (slider explains hours, list explains symbols) | One element less on the map; all checks pass in dark |
| 8 | Note COS tab: status + one primary action, section chips, document layout (14 px / 1.6, ≤ 62 characters per line, numbered SAOIECL, doctrine tags) | Too much space between sections (inherited gap); chips 5–7 hidden |
| 9 | Note: document flow, chips wrap | All 7 sections reachable; 4 sections on the first screen |
| 10 | Sign-in page, one screen: real fronts left; promise, form and principles right | No scroll; contrast pass both themes; 2 weights |
| 11 | 1280×800 pass: narrower rail, note status moved to a dot on the "Note COS" tab, compact spacing on short screens; sign-in keeps only the fronts | All checks pass at 1440×900 and 1280×800, light and dark; panel edge density 11.4 % → 10.7 % (calmer) |

## 4. Human preference test and rounds 12–13

The test page shows one screen for 5 seconds (current app or new design, at random), asks which item was most urgent (right answer: the late ERP), then compares both screens side by side in random order (X / Y) and asks for a vote between layouts A, B, C. Answers are stored in the page's database.

| # | Human answer (product owner, asked directly in the session; recorded in the test store) | Change |
|---|---|---|
| test 1 | Prefers the **new design** over the current app; still wants **font/colours** and **panel content** reworked; prefers layout **B** (figures band) | → round 12 |
| 12 | Figures band on top (alert + 5 key figures), Geist, panel = one sentence + all deadlines + what the fire reaches | Automatic checks pass; map 54.9 % at 1440×900, 51.9 % at 1280×800 (the band costs map height; the owner's preference wins over R1). Owner: Geist good, panel good, wants brand colour but less, **no maroon** |
| 13 | Same screen in three accents replacing maroon: teal, blue, green (green clashes with the green "Opérationnel" status) | Contrast passes for all three, both themes. Owner chose **teal** (#0F5D63 light / #5CC4C4 dark); applied to the three screens |

### Blind answers (test page, 5-second protocol)

| When (UTC) | Role | Screen in the 5 s test | Most urgent item named | Recall / first action | Clearer | Would work with | Layout |
|---|---|---|---|---|---|---|---|
| 2026-12-02 08:58 | COS | new (round 11) | "vitesse du front" (miss: the late ERP) | "i forget" / "la propagation" | new | new | B |

Reading: preference for the new design held with randomised X/Y order. In 5 seconds the eye went to the fire, not the alert, which in round 11 sat in the right panel; round 13 (in the app) moves it to the top-left band. From version 2 of the test page the "new" image is the app as built (round 13) and answers carry `screen: "r13"`; the owner's chat answer is no longer counted in the live figures. One blind answer is a signal, not a result.

## 5. Limits

- **One human so far.** The preference data is the product owner's, answered after seeing my explanations, so it is not a blind test. The 5-second test on the page is the unbiased one; it needs the planning cell: share the page and aim for 5 people or more (the usual rule of thumb for finding most usability problems).
- The map in the prototype is a drawn placeholder (relief lines, two roads, the real fronts); the real app keeps IGN imagery available as a basemap option, but the research favours the muted basemap by default.
- Round 1 was rendered by Figma and the rest by the browser; the complexity numbers are compared within the same renderer only.
- The note text in `note.html` uses real facts from the Ribaute situation and real citation ids (D2, D4), rewritten in the decision-support style; it is not an output of the model.
