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
