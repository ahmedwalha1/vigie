# 03 — App flow

Single user, local, no login (A-12). UI in French; labels below are English with the French label in parentheses where it matters.

## 1. Screen inventory
| ID | Screen | Purpose | Features |
|---|---|---|---|
| S-1 | Incident list (Incidents) | Open, rename, delete incidents; health banner (RAG, Ollama, caches) | F-10 |
| S-2 | New incident dialog (Nouvel incident) | Upload polygons, set name, t0, ignition, département; shows validation report | F-1, F-10 |
| S-3 | Workspace (Poste de planification) | Map + time slider + layer panel + right panel host | F-2, F-5, F-9, F-11 |
| S-3a | Findings tab (Constats) | Findings sorted by urgency with provenance badges and data gaps | F-5, F-9 |
| S-3b | Brief tab (Note de situation) | Generate, edit, version, export the SAOIECL brief | F-6, F-7 |
| S-3c | Chat tab (Questions) | Scoped Q&A with cited doctrine | F-6, F-8 |
| S-4 | Settings (Paramètres) | Read-only view of effective `config.yaml` values, LLM provider status, cache status, theme | F-10 |

## 2. Primary journeys
**J-1 Create an incident (F-1, F-10)**
1. S-1 → "Nouvel incident".
2. S-2: drop polygon file(s); enter name, t0 (with timezone), ignition (optional; click on mini-map or lat/lon; defaults to centroid of the first polygon with warning); total simulation duration (default 12 h) or step in minutes when the file has no time attribute.
3. System validates; report shows CRS, polygons found and duration, semantics detected, repairs, errors.
4. If no errors: "Créer" → incident saved → S-3 opens and the build job starts automatically.

**J-2 Build the situation (F-2–F-5)**
1. Status strip in S-3 shows steps: ToA → spread → static layers (cold cache only) → weather → analyses → doctrine.
2. On completion the map shows polygons, assets by ETA; S-3a lists findings.
3. On failure, the failed step is named with retry; partial results stay visible.

**J-3 Explore the timeline (F-9)**
1. Move slider or press play; the polygon at the selected time shows, and assets with ETA ≤ that time turn "reached".
2. Click a finding or asset → map zooms, popup shows ETA, evac window, source.

**J-4 Generate and export the brief (F-6, F-7)**
1. S-3b → "Générer la note". Progress: triggers → doctrine retrieval → writing.
2. Brief streams into an editable Markdown editor; citations `[D1]` link to passages in a side list.
3. Edit → "Enregistrer une version"; "Exporter" → Markdown (Must), DOCX (Should), "Imprimer / PDF" (Could).
4. If weather is refreshed later, the brief shows an "obsolète" banner (FR-63).

**J-5 Ask about an area (F-8)**
1. S-3c: click on map or draw a sector; focus chip appears ("rayon 1 km autour de …").
2. Type question → streamed answer with cited passages; follow-ups reuse history.
3. "Effacer le focus" returns to whole-incident scope.

**J-6 Candidate routes (F-11)**
1. In S-3, "Itinéraires" tool → click base point → pick target areas from the list (exposed sites, single-access zones).
2. Routes draw on the map with travel estimate and the road cut that blocks them, if any.

**J-7 Refresh weather (F-4, F-10)**
1. Provenance badge "météo : il y a 3 h" → "Actualiser".
2. Weather and dependent analyses rebuild; badge age resets; brief marked obsolete.

## 3. Navigation map
```mermaid
flowchart LR
  S1[S-1 Incidents] -->|Nouvel incident| S2[S-2 New incident]
  S2 -->|Créer| S3[S-3 Workspace]
  S1 -->|Ouvrir| S3
  S3 --- S3a[S-3a Constats]
  S3 --- S3b[S-3b Note]
  S3 --- S3c[S-3c Questions]
  S3 -->|Retour| S1
  S1 --> S4[S-4 Paramètres]
  S3 --> S4
```

## 4. Per-screen behaviour
**S-1:** table (name, created, polygons, duration, final area, status). Actions: open, rename, delete (inline confirm). Banner lists unhealthy dependencies: RAG not loaded / Qdrant locked (R-1), Ollama unreachable, Var cache missing (with the CLI command to build it).

**S-2:** drag-drop zone; fields name, t0 + timezone (default Europe/Paris), département (auto-detected from ignition, editable), ignition. Validation report is a list with icons (error ✕, warning ▲, ok ✓) and text, never colour only. "Créer" disabled while errors exist.

**S-3 layout:** top bar (incident name, build status, theme toggle, settings), map (centre), right panel with three tabs, bottom slider bar (whole simulated duration, play/pause, speed). Floating layer panel (toggles for FR-54 layers) and tool buttons (Focus point, Draw sector, Routes, Measure ETA).
- **Measure ETA tool:** click → tooltip "ETA : 47 min" (via `arrival_time`) or "non atteint dans la simulation".
- **Asset colours:** ETA ramp (see 04) plus an icon and ETA label; grey when not reached in the simulation.

**S-3a:** each row: severity chip (text + icon), title, ETA, evac window if any, kind, doctrine badges (`D1 D3`). Filters: severity, kind. Footer: data gaps list.

**S-3b:** toolbar (Générer, Enregistrer, Exporter, Versions), editor, right list of doctrine passages (citation id, document, section, excerpt). Header shows model name, rendition token estimate, and "LLM externe" badge when applicable.

**S-3c:** message list, focus chip, input. Each answer lists its cited passages and the findings used.

**S-4:** read-only tables (thresholds with defaults), provider/model, cache status per département with sizes, theme.

## 5. States
| State | Behaviour |
|---|---|
| Loading | Skeletons for lists; build strip with step names; slider disabled until ToA ready |
| Empty | S-1 "Aucun incident" with create button; S-3a "Aucun constat" when nothing is reached |
| Validation error | Blocking list in S-2, no incident created |
| Build step failed | Step marked failed with message and "Réessayer"; later steps skipped, earlier results usable |
| Offline | Banner "hors ligne — données en cache" with ages; weather refresh disabled |
| LLM unavailable | Generate/ask disabled with reason; findings and map still work |
| RAG unavailable | Brief can generate without doctrine only after explicit confirmation; brief says "doctrine indisponible" |
| Stale | Weather older than config (default 3 h) → amber badge; brief "obsolète" after refresh |
| Not reached | Assets/points with no ETA show "non atteint dans la simulation" |
| Permission denied | Not applicable (single user) |

## 6. Roles and permissions
One implicit role (analyst) with full access. v2 may add read-only viewer (out of scope).

## 7. Background events
- Build job (steps in J-2) with progress polling.
- Cold static cache build via CLI `python -m cell.cli build-cache --dept 11` (not triggered from the UI).
- No notifications or emails.
