# Brief for Google Stitch: redesign of "Vigie"

Send this file together with the screenshots in `screens/` (1440 × 900, real data from the Ribaute fire, Aude, August 2025). A short version to paste as the prompt is at the end (§9).

---

## 1. What we want from you

Recreate **every interface of the app** shown in `screens/` with a better, more modern and calmer visual style and a clearer organisation, **keeping every feature and every piece of information** that is on the screenshots.

Deliver:
1. All screens listed in §6, **light and dark** versions, desktop **1440 × 900** (must also work at 1280 × 800).
2. A small component sheet (buttons, pills, cards, chips, list rows, tabs, inputs, selects, banners, map overlays, urgency symbols).
3. The colour and type tokens you used.

The UI language is **French**: keep the French labels from the screenshots (you may shorten them, never translate them).

---

## 2. What the product is

**Vigie** is a desktop decision-support tool for a **fire-service planning cell** (the officers who prepare the decisions of the incident commander, the *COS*, during a forest fire).

- Input: a **fire-spread simulation** (a series of fire perimeters over time, e.g. 12 hours) plus the start time *t0*.
- The app computes, without AI: where the fire arrives and when, which buildings, sensitive sites (schools, churches, campsites: *ERP*), roads and networks it reaches, the weather (wind, gusts, dryness, sunset), and how fast and where the head of the fire moves.
- From that, a local language model writes a **note for the commander** in the French military format **SAOIECL** (7 sections) and answers **questions**, citing the firefighting **doctrine** (official guides, with page numbers).
- Principles shown in the UI: *the numbers come from the calculation, never from the AI*; *doctrine is always cited*; *the AI runs locally*; *it is decision support: the commander decides*.

**Users:** planning-cell officers in a command post, under time pressure, on a laptop or a large screen. They must understand the situation in a few seconds, then go into detail. Readability, hierarchy and trust matter more than decoration.

---

## 3. Key concepts the design must make obvious

| Concept | What it is | Where it appears |
|---|---|---|
| **Sinistre ouvert** (open incident) | The fire being analysed. The user can switch to another one. | Its own sidebar section "SINISTRE OUVERT", under the menu |
| **Analyser jusqu'à** (analysis hour) | The user limits the whole analysis to the first N hours (H+1 … H+12, or "Tout"). It changes the map, the figures, the findings, the note and the answers. It is chosen when the incident is created and changed in the sidebar. | Sidebar incident card; subtitle "analyse jusqu'à H+3" |
| **H+n** | Time since the start of the simulation (t0). All times are written H+44 min, H+2, H+1 h 44, or a clock time 20h05. | Everywhere |
| **Urgency** | Already reached / within 1 hour / within 3 hours / later. | Map symbols, "Ce que le feu atteint", findings |
| **ERP en retard d'évacuation** | A sensitive site the fire reaches before its evacuation can finish: the most urgent fact. | Alert strip on the dashboard |
| **Constats** (findings) | Every computed fact: building reached, road cut, ridge crossing… with severity and time. | Constats page, dashboard |
| **Note COS** | The SAOIECL note, versioned, editable, exportable to Word / Markdown. It records the analysis hour it was written for. | Note COS page |
| **Doctrine** | Rules and excerpts from official guides, each with source and page, cited as [D1], [D2]… | Doctrine page, note, answers |

---

## 4. Visual direction

**Brand.** The brand colour is the **maroon of the EDHEC / Climate Innov banner: `#551530`** (white logos on maroon). Use it as an **accent**, not as large blocks: the owner found "all white or all maroon" too extreme. Maroon marks identity, primary actions and the active menu item; a soft rose (`#F4E9EE`) is its tint.

**Secondary colour (chosen by the owner): petrol teal `#0B6F6B`** (tint `#E1F1EF`; dark mode `#5FCFC4` on `#163634`). It is the complement of the maroon and brings life without competing with urgency colours. It carries time and information: the analysis-hour chip, deadline time chips, the slider's current time, note section numbers, links, the open map-panel button, the avatar, focus rings. Neutrals are warm light greys. You may refine both colours, but keep maroon + teal.

**Dark mode** (the earlier one was judged poor): neutral graphite, no purple or brown cast, with elevation rising toward the content: page `#0B0C0E` < frame `#101114` < panels `#141518` < cards `#1C1E22`; text `#EEEFF1`, muted `#A2A6AE`; maroon lifted to a raspberry `#E2789F` for text and `#9C2A5C` for primary buttons.

**Urgency colours are reserved** and must never be confused with the brand: already reached = orange-red (`#C8322B`), within 1 h = amber (`#B25A0E`), within 3 h = olive-gold (`#8A6D00`), later = grey. Urgency is also coded **by shape** for colour-blind users: filled disc = reached, thick ring = within 1 h, thin ring = within 3 h, small grey dot = later. Keep that coding identical on the map, in lists and in legends.

**Fire on the map.** Fire perimeters are coloured by hour from yellow to dark brown-red; the time slider track uses the same gradient, so it doubles as the legend.

**Type.** Geist (the owner approved it), tabular figures for times and numbers. Clear hierarchy, few sizes.

**Style the owner liked:** a card-based dashboard (rounded white cards on a light grey panel, pill buttons, a left sidebar menu with an active marker, the open fire as a compact switcher rather than a boxed card), like modern SaaS dashboards. The Note COS page layout (document with numbered sections) works well.

**The owner disliked (avoid):** dense screens where information gets lost; frosted glass; serif display fonts; green palettes; large solid maroon blocks next to pure white; a dashboard that scrolls; a generic "AI template" look (everything one colour, tinted boxes with uppercase labels); the earlier near-black purple dark mode; important controls placed far from their context (the analysis hour used to be in a top bar).

**Constraints:** one screen with **no page scroll** for the dashboard at 1440 × 900; the map stays large; text contrast WCAG AA in both themes; visible keyboard focus; controls at least 32 px high.

---

## 5. Global structure (every page except sign-in)

- **Left sidebar** (≈ 248 px):
  1. Logo "Vigie": maroon rounded square with a two-tone flame (orange outside, yellow inside), 40 px, wordmark beside it (same mark as the favicon and the sign-in page).
  2. (after MENU and GÉNÉRAL, under its own label "SINISTRE OUVERT") **Open fire switcher** (workspace-switcher pattern): flame icon, fire name, "Dép. 11 · t0 05/08/2025 16:16", up/down chevron; clicking it opens the Sinistres dialog. Underneath, one line "Analyse jusqu'à" with the hour as a teal chip select (H+1 … H+11, "Tout (H+12)").
  3. **MENU**: Tableau de bord · Constats (count badge, e.g. 71) · Note COS (dot when the note must be regenerated) · Doctrine · Questions.
  4. **GÉNÉRAL**: Sinistres (opens the incident dialog) · Profil · Thème sombre / clair · Déconnexion.
  5. EDHEC and Climate Innov logos, small, at the bottom.
- **Page header**: page title (e.g. "Tableau de bord") and subtitle (fire name · "analyse jusqu'à H+3"); on the right: button **Note COS** (primary), server status chip ("Opérationnel" / "Modèle indisponible" / "Serveur déconnecté"), user chip (photo or initials, name, "Voir le profil").
- **Content**: the map card and the page's cards.

The **map card** (same map on the dashboard and on the section pages) contains:
- a vertical **layer rail** at the top left: Fond (basemap), Simulation, Enjeux (assets), Réseau (roads, networks), Dangers (hazards), Terrain, **Météo**; each opens a small panel with switches (or the weather details);
- zoom +/−, compass;
- "Légende" (collapsible);
- the **time slider** at the bottom: play/pause, hour ticks (0h … 12h), current time "H+12 h · à 04h16", speed 1×/2×/4×;
- a pop-up when clicking a point: coordinates and "Arrivée du feu" (time or "non atteint"), or the details of a building, site or road;
- map markers: houses and sensitive sites with urgency symbols, cluster counts, fire stations, water points.

---

## 6. Screens to produce (with the matching screenshot)

| # | Screen | Screenshot | Content and behaviour to keep |
|---|---|---|---|
| A | **Sign-in** | `01-connexion.png` (light only today: please also propose the dark version) | One screen, no scroll. Left: the real fire perimeters drawing themselves (animated), caption "Fronts d'une simulation réelle (Ribaute, Aude) à H+2, H+4, H+8 et H+12". Right: logos, eyebrow "Aide à la décision · feux de forêt", title "Anticiper le feu, heure par heure.", short lead, the form (tabs Connexion / Créer un compte, Identifiant, Mot de passe with show/hide, button Se connecter), four principles with ticks. |
| B | **Create account** | `02-connexion-creer-un-compte.png` | Same page, "Créer un compte" tab: password rules shown live. |
| C | **Dashboard** | `04-tableau-de-bord.png`, `05-tableau-de-bord-sombre.png` | No scroll. Alert strip "1 ERP en retard d'évacuation · Église Saint-Laurent : fenêtre dépassée de 60 min". Four key figures, visually prominent (icon tile, clear title, large value): Surface brûlée 19 960 ha (fin de la simulation) · Vitesse de tête 23 m/min (max 75 · cap 86°) · Bâtiments en lisière atteints 1 654 (dont 228 dès H+0) · Routes coupées 77 (13 déjà coupées); the last two open Constats. The large map card. A side column: "Lecture de la situation" (one computed sentence: "Le front avance vers l'est (cap 86°). Il accélère à H+2, puis ralentit à H+3. Rafales jusqu'à 60,8 km/h."), "Prochaines échéances" (time chip + event, e.g. H+44 min Pic de rafale 60,8 km/h; H+2 Accélération du front (+168 %); 20h05 Coucher du soleil), "Ce que le feu atteint" (segmented bar + 4 rows: Déjà atteint 352, Dans l'heure 95, Entre 1 h et 3 h 553, Plus tard 2 464, with the urgency symbols, button "Constats"). |
| D | **Dashboard limited to H+3** | `06-tableau-de-bord-fenetre-H3.png` | Same page after choosing H+3 in the sidebar: every figure, the map and the slider (0–3 h) are limited to the window; the subtitle says "analyse jusqu'à H+3". |
| E | **Map details** | `07` (pop-up), `08` (Fond: basemap Sat. IGN / Sat. Esri / Plan, brightness), `09` (Enjeux: buildings, sensitive sites, lisières), `10` (Réseau: roads, power, gas…), `11` (Météo: current wind with compass, gusts, temperature, humidity, a wind/gust chart over the simulation with the current instant, dryness, sunset, data source and date, "Actualiser la météo"), `12` (Légende expanded) | Keep all items; design the rail, the panels, the pop-up, the legend and the slider as one family. |
| F | **Constats** | `13-constats.png`, `14-constats-selection.png` | Map card + findings panel: severity filter chips with counts (Critique 41, Élevé 9, Moyen 10, Faible 11), one row per finding (severity dot, title, kind, "déjà atteint" or time, evacuation window), "Limites des données" list. Selecting a finding highlights it on the map. |
| G | **Note COS** | `15-note-cos.png`, `16-note-cos-fenetre-H3.png`, `17-note-cos-sombre.png` | Map card + note panel. Toolbar: Régénérer (primary), Exporter (Rapport Word / Markdown), Modifier (edit mode with textarea, Enregistrer). Banners: "Cette note est obsolète…" and "Note rédigée pour toute la simulation ; fenêtre choisie : jusqu'à H+3. Régénérez…". Section chips 1 Situation … 7 Logistique, then the document: title, numbered sections, bullets, doctrine citations [D2] as small tags, footer "Version 1 · toute la simulation · model · aide à la décision : le COS décide". Also a "writing" state while the AI streams the note. |
| H | **Doctrine** | `18-doctrine.png` | Map card + doctrine panel: intro, filter "Fiches relues seulement", "Règles qui s'appliquent" (cards: rule, why here, quote, action, source and page), "Extraits cités dans la note" (citation id, guide, chapter path, excerpt, collapsible). |
| I | **Questions** | `19-questions.png`, `20-questions-sombre.png` | Map card + chat: questions on the right, answers with short headed parts and citation tags, "Information manquante" when the data is not there, input "Poser une question tactique…", send, clear history; a chip shows the spatial scope when a finding is selected; a "searching" state while answering. |
| J | **Profil** | `21-profil.png` | Photo (upload PNG/JPEG/WebP ≤ 2 Mo) or initials, username, "Cellule de planification", count of fires created; "Mot de passe" form (actuel, nouveau ≥ 8 caractères, confirmation, button, success/error message); "Mes sinistres" list (name, département, hours simulated, creation date, "Ouvrir"), note about older fires without an owner. |
| K | **Sinistres: list** | `22-sinistres-liste.png` | Dialog: tabs "Sinistres existants (n)" / "Nouveau sinistre"; each fire with name, département, number of polygons, hours, open, rename, delete. |
| L | **Sinistres: new** | `23-sinistres-nouveau.png` | Form: polygons file (GeoJSON, GeoPackage or zipped shapefile), name, département (search list), simulated duration (hours), **Analyser jusqu'à** (H+1 … Tout), t0 date and time (required, explains it sets the real weather), live validation report (errors ✕, warnings ▲, "Fichier valide"), button "Créer le sinistre". |

**States to design as well** (no screenshot): build in progress (banner "Analyse en cours · étape…" with an animated indicator), no incident yet (empty dashboard inviting to open or create one), server or model unavailable (status chip), weather unavailable, empty note ("Aucune note pour le moment"), empty answers.

---

## 7. Rules to respect

- Keep **every** label, number and control of the screenshots; you may regroup, shorten and restyle, never drop a feature.
- Wording stays decision support: no orders, the commander decides.
- Numbers and times come from the calculation: show them as data (tabular figures, units: ha, m/min, km/h, °, %).
- Red/amber are for urgency only; the brand maroon is for identity and primary actions; the teal secondary is for time and information.
- Map large on every page that shows it; the dashboard fits one screen.

---

## 8. What to send back

The screens of §6 (light and dark), the component sheet and the tokens (colours with hex, type scale, radii, spacing, shadows).

---

## 9. Short prompt to paste into Stitch

> Redesign all the screens of "Vigie" shown in the attached screenshots (1440×900): a French desktop decision-support app for a fire-service planning cell. It turns a wildfire spread simulation into a clear situation (map with fire perimeters by hour, what the fire reaches and when, key figures, deadlines, weather), writes a SAOIECL note for the commander and answers questions citing doctrine. Keep every feature, French label and number from the screenshots; improve the visual style and the organisation.
>
> Structure: left sidebar (logo: maroon square with a two-tone flame; menu Tableau de bord, Constats with count, Note COS with update dot, Doctrine, Questions; Sinistres, Profil, theme, Déconnexion; then a "Sinistre ouvert" section: a switcher with the fire name and t0 that opens the Sinistres dialog, and below it "Analyse jusqu'à" with an hour chip; small logos), page header (title, subtitle with fire and analysis hour, primary "Note COS" button, status chip, user chip), content with a large map card (layer rail with Fond/Simulation/Enjeux/Réseau/Dangers/Terrain/Météo panels, zoom, legend, time slider with an hour-colour gradient). Screens: sign-in (one screen, animated fire fronts + form), create account, dashboard (no scroll: urgent ERP alert, 4 key figures, map, "Lecture de la situation", "Prochaines échéances", "Ce que le feu atteint"), map panels and pop-up, Constats, Note COS (toolbar, banners, section chips, numbered document, citation tags, edit and writing states), Doctrine cards, Questions chat, Profil (photo, password, my fires), Sinistres dialog (list and new-fire form with validation and analysis hour), plus loading, empty and unavailable states. Light and dark.
>
> Style: calm, modern, trustworthy, card-based (rounded cards on a light grey panel, pill buttons, sidebar with active marker). Brand = maroon #551530 from the logo banner, used as an accent (identity, primary actions, active menu), never as large blocks; secondary = petrol teal #0B6F6B (tint #E1F1EF) for time and information (hour chips, deadlines, slider time, links, section numbers). Dark mode: neutral graphite layers rising toward the cards (#0B0C0E, #101114, #141518, #1C1E22), raspberry #E2789F, teal #5FCFC4. Urgency colours reserved: reached orange-red #C8322B, within 1 h amber #B25A0E, within 3 h olive #8A6D00, later grey, also coded by shape (filled disc, thick ring, thin ring, small dot). Font Geist with tabular figures. Avoid: dense screens, glass, serif fonts, green palettes, big maroon blocks against white, scrolling dashboard. WCAG AA contrast. Deliver all screens in light and dark, a component sheet and the tokens.
