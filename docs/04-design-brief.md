# 04 — Design brief

## 1. Personality
Calm, precise, operational. **Adjectives:** sober, dense, trustworthy, legible, urgent-when-needed. Tone: short French sentences, imperative verbs on buttons, numbers with units, no exclamation marks, no humour.
Microcopy samples: "Générer la note", "Atteint en 47 min", "Fenêtre d'évacuation dépassée (−12 min)", "Météo récupérée il y a 12 min", "Aide à la décision — le commandant décide."

## 2. Colour (CSS variables; dark is default, A-20)
| Token | Dark | Light |
|---|---|---|
| `--bg` | #0F1318 | #F4F5F7 |
| `--surface` | #171C23 | #FFFFFF |
| `--surface-2` | #1F262F | #ECEEF1 |
| `--border` | #2B3440 | #CCD2DA |
| `--text` | #E6EAF0 | #14181F |
| `--text-muted` | #9AA6B5 | #4F5966 |
| `--primary` | #FF8A3D | #C2410C |
| `--primary-contrast` | #0F1318 | #FFFFFF |
| `--secondary` | #4DA3FF | #1D5FB8 |
| `--success` | #3FB68B | #12795A |
| `--warning` | #F5B93E | #8A5A00 |
| `--error` | #F0564A | #B42318 |
Severity: `critical` #F0564A / #B42318, `high` #FF8A3D / #C2410C, `medium` #F5B93E / #8A5A00, `low` #4DA3FF / #1D5FB8 (dark / light). Each severity also has a distinct icon and its text label.
ETA ramp for assets (dark / light): ≤ 60 min #F0564A / #B42318, ≤ 180 #FF8A3D / #C2410C, ≤ 360 #F5B93E / #8A5A00, > 360 #4DA3FF / #1D5FB8, not reached #6B7685 / #6B7685.
Fire hour polygons: sequential yellow → deep red over the simulated duration (hourly bins, at most 12 colours) (fill 25 % alpha, 2 px outline in the hour colour). Contrast targets in §9. Map basemap: keyless dark (Esri World Dark Gray) in dark theme, light grey equivalent in light theme.

## 3. Typography
Inter (UI), JetBrains Mono (numbers, ETAs, coordinates, citation ids); fall back to system UI stack since fonts are bundled locally (no CDN). Scale (px): 12 caption, 14 body/table, 16 base, 18 section title, 22 page title. Weights 400/500/600. Line height 1.45 body, 1.25 titles. Tabular numerals on all ETAs.

## 4. Tokens
Spacing 4 / 8 / 12 / 16 / 24 / 32. Radius 4 (inputs, chips), 8 (cards, panels). Shadow: panels `0 4px 16px rgba(0,0,0,.35)` dark, `0 2px 8px rgba(0,0,0,.12)` light. 1 px borders preferred to shadows. Right panel 420 px wide (resizable 360–640).

## 5. Layout
Desktop only, min 1440 × 900 (NFR-8). Map fills the viewport; top bar 48 px; bottom slider bar 56 px; right panel 420 px; floating layer panel 240 px top-left. High density: 32 px table rows. Report/brief text column max 72ch.

## 6. Components and states
Each has default, hover, focus (2 px `--secondary` outline, 2 px offset), disabled (50 % opacity, no pointer), and error where relevant.
| Component | Notes |
|---|---|
| Button | primary (filled `--primary`), secondary (outline), ghost, destructive (outline `--error`); min height 32 px |
| Input / select / datetime | label above, helper text, error text with icon |
| Dropzone | dashed border, accepts file types listed; shows file chips |
| Tabs | right panel Constats / Note / Questions; count badge on Constats |
| Finding row | severity chip (icon + label), title, ETA in mono, doctrine badges, provenance badge |
| Chip / badge | severity, provenance (source + age), citation id `D1` (mono), "LLM externe" |
| Slider bar | track with hourly ticks, thumb ≥ 20 px, play/pause, speed 1×/2×/4×, current hour label; arrow keys step |
| Layer panel | checkbox rows with legend swatch |
| Toast | bottom-left, 5 s, error toasts persist until dismissed |
| Modal | new incident only; trap focus, Esc closes |
| Banner | health, offline, stale, outdated brief |
| Editor | monospace-free Markdown textarea with preview toggle |
| Map popup | title, ETA, evac window, source, "Poser une question ici" |
| Table | sticky header, sortable, row hover |

## 7. Iconography and imagery
Line icons (Lucide, MIT) at 16/20 px. Fire = flame, water = droplet, hazard = zap/flame-warning, road cut = slash-road, school = graduation-cap, care home = heart-pulse, building = home. Markers are 24 px with 2 px surface-colour ring. No photographs or illustrations.

## 8. Motion
Slider play advances 1 hour of simulated time per 1 s at 1× with a 300 ms ease-out polygon fade. Panel and tab transitions 150 ms ease-out. Respect `prefers-reduced-motion`: no animation, instant steps.

## 9. Accessibility
Text contrast ≥ 4.5:1 (large text ≥ 3:1) in both themes; non-text UI ≥ 3:1. Severity and reached/not reached are never colour-only (icon + text). All controls keyboard-operable; visible focus; tap/click targets ≥ 32 px (desktop). `lang="fr"`; map has an accessible alternative: the findings list.

## 10. References
- Existing prototype `firefighter-rag/design/` mockups and Esri dark basemap: reuse layout feel (map-first, dark).
- Operations-room tools (e.g. GIS dashboards): dense tables, restrained colour, strong status semantics.
- Take from both: map dominant, one right-hand panel, no decorative elements.

## 11. Update 2026-10-09: brand identity (supersedes the palette in §2 where they differ)
- Brand colour **#551530** (deep maroon) taken from the EDHEC / Climate Innov banner: header, modal headers, primary buttons (lightened to #8f2a5a in the dark theme for contrast).
- Header carries the **EDHEC Business School** and **Climate Innov** logos (white, transparent PNG in `frontend/public/brand/`; `*-dark.png` variants for light backgrounds).
- Surfaces are warm, maroon-tinted neutrals (dark default `#120a0f` / `#1c1118`, light `#f6f1f3` / `#ffffff`); fire accent orange `#ff8a3d` (dark) / `#c2410c` (light) for active tab, times and the slider.
- Map: satellite imagery (IGN) by default; fire perimeters use a yellow → orange → red → magenta → maroon ramp over simulated time; buildings, sites, roads and lines turn red when reached at the slider time.
- The authoritative values are the CSS variables in `frontend/src/styles/tokens.css`.

## 13. Update 2026-12-01 (later): style "Aube" (supersedes §12 for colour, type and layout)
Chosen from three glass mockups (Aube, Nuit, Ardoise) that use the logo maroon and keep red for urgency.
- **Theme:** light by default; dark = "Nuit" (plum-black glass, champagne accent `#e3c893`). The header follows the theme; the white logo files are darkened with a CSS filter in light mode.
- **Colour:** brand and accent = maroon `#551530` (times, active tab, slider, primary button). Map urgency: raspberry `#a3214a` reached, amber `#cf7a2b` within 1 h, sand `#d9ad4b` within 3 h, greys later or never (`URGENCY` in `layers.ts`).
- **Type:** Manrope (UI), Instrument Serif (product name, headings, key figures), JetBrains Mono (times).
- **Layout:** the map fills the window; header, layer rail, side panel, weather chip, legend and time slider float over it as frosted glass (`--glass`, `backdrop-filter`). The map frames the fire in the space the panels leave free.
- **Templates:** the COS note is shown as its seven SAOIECL sections (numbered, with an icon); doctrine rules as cards (rule, why here, quote, action, source and page); chat answers start with a direct sentence, use `###` titles only when long, never `####` (prompt rule + renderer).
- **Product page:** before sign-in, a page presents the assistant (what it does, how, its principles) with the sign-in card in the hero; animated background and the real isochrones drawing themselves; still under reduced motion. Product name in `lib/brand.ts` (rename pending).

## 14. Update 2026-12-01 (evening): docked panels, style lab (supersedes §13 for layout, surfaces and type)
The glass was judged wrong for an operational tool, the serif disliked, and the sign-in page too long.
- **Layout:** header on top (logos, product, incident, **analysis window**, status, theme, account); below it the layer rail, the map and the analysis panel side by side, all solid and docked. Only small cards (weather, legend, slider, flyouts) float over the map.
- **Style lab (temporary):** a "Style" button bottom-left switches, live on the real app, between three palettes (`data-skin`: neutre, papier, ardoise; each light and dark) and four sans fonts (`data-font`: Inter, Geist, Public Sans, Source Sans 3). Once one pair is chosen it is hard-coded in `tokens.css` and `StyleLab.tsx` is deleted.
- **Sign-in page:** one screen, no scrolling: the promise, four features, the fire fronts drawing themselves, the sign-in card, and the principles in one footer line.

## 15. Update 2026-12-02: round 13 built into the app (supersedes §13 and §14)
Chosen after 13 tested rounds and the product owner's answers (`docs/design/ux-iterations.md`).
- **Tokens:** neutral solid surfaces; accent teal `#0F5D63` (dark `#5CC4C4`), used sparingly (product name, active tab, times, slider, primary button); red only for the late-ERP alert and reached items; amber for within the hour. Font Geist (400/500/600), times in tabular figures. The temporary style lab is removed.
- **Layout:** header (incident, analysis window) → **figures band** (late-ERP alert, area, head speed, WUI buildings reached, roads cut, dryness) → layer rail | map | panel (430 px).
- **Synthèse:** one sentence computed from the situation, all deadlines, what the fire reaches (expandable), with the map's symbols. The note status is a dot on the "Note COS" tab.
- **Map:** urgency coded by shape and colour (filled = reached, thick ring = within 1 h, thin ring = within 3 h); the slider track uses the fire's hour colours. Satellite stays the default basemap (a muted basemap needs a new tile service: not added).
- **Note COS:** section chips, numbered sections, ≤ 62 characters per line. **Sign-in:** one screen, fronts left, promise + form + principles right.

## 12. Update 2026-12-01: direction A "console calme" (supersedes §2, §3 and §11 where they differ)
Chosen from three mockups (calm console, map first, briefing first) after the UI was judged too dense and the light theme muddy.
- **Colour:** neutral greys instead of maroon-tinted surfaces; one accent, fire orange (`#ff8a3d` dark / `#c2410c` light), for times, the slider, the active tab and the primary button. Colour otherwise only marks urgency. Maroon `#551530` is kept for the account badge; the header stays dark in both themes so the white logos stay readable.
- **Type:** IBM Plex Sans (UI) and IBM Plex Mono (figures, times, citation ids), loaded from Google Fonts with a system fallback when offline (§3 said bundled locally; see `decisions.md`).
- **Layout:** slim header (small logos, incident switcher, status); layers in an icon rail left of the map, one small panel per group; weather as a compact chip; legend collapsed by default; time slider full width under the map.
- **Map:** fire ramp yellow → orange → red → dark red (no magenta). Sites and buildings not reached within 3 h are small grey markers; red/orange/yellow mark what is threatened. Basemap brightness defaults to 75 %.
- **Side panel:** tabs Synthèse · Constats · Note COS · Doctrine · Questions. Synthèse (default) = six key figures, the next deadlines, all findings grouped by when the fire reaches them (déjà atteint, < 1 h, 1–3 h, plus tard), and the note's status; computed in the browser from `situation.json`, no LLM. Constats = one-line rows with a severity dot.
- **AI at work:** `thinking-orbs` (MIT) replaces spinners where the model works: "composing" while the note is written, "searching" while a question is answered, "working" while the situation builds; still under reduced motion.
