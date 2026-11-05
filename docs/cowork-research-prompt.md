# Prompt for Claude Cowork (Chrome): find public wildfire doctrine documents

Copy everything below the line into Claude Cowork, with the Chrome extension active.

---

## Your task

Search the public web for **downloadable documents (mostly PDF)** that can enrich a French wildfire-doctrine knowledge base. **List them only, do not download anything.** The result is **one Excel file (.xlsx)** with one row per document, so the files can be downloaded later.

## Context

We are building a local assistant for a **cellule anticipation** (the planning cell of a PC de site) of a French fire service (SDIS) during **feux de forêts et d'espaces naturels (FDFEN)**. The first real test case is the **Rebaute/Ribaute fire in the Aude (11), August 2025**: Mediterranean garrigue, maquis and pine.

The assistant cites doctrine to support decisions about:
- crew safety;
- choice of attack;
- aerial and ground resources;
- population protection (confinement or evacuation);
- weather (IFM, wind, humidity);
- terrain;
- command organisation;
- anticipation of fire spread.

The users are fire officers at chef de colonne and chef de site level (FDF4/FDF5).

## What we already have (do NOT list these again)

GDO Feux de forêts et d'espaces naturels (2021) · GTO Lutte contre les FDFEN (2021) · Guide d'emploi des moyens aériens · ONO FDF 2024 · GDO Exercice du commandement et conduite des opérations · GDO Toxicité des fumées · GDO Opérations en présence d'électricité · GDO Soutien de l'intervenant · FDF2 MGO choix du type d'attaque (ENASIS 2021) · Fiche Les feux tactiques (préfecture du Var) · Guide technique des équipements DFCI Bouches-du-Rhône v4 · Guide des équipements DFCI du Var · Guide de stratégie générale (Valabre/ECASC) · IP 07 FDF 2026 SDIS 26 · ODO FDF Ain 2023 · ODO FDF 2021 SDIS 42 · ODFF 2019 SDIS 34 · ODO FDF 2025 SDIS 43 · FMAPA FDF 2025 · FDF1 milieu/types de feu, FDF1 véhicules, FDF1 transmissions, livret stagiaire FDF1 2013 (ENASIS) · Mémento chef de colonne (ENASIS) · RETEX Gironde-Landes 2022 · PEX SDIS 60 · IRMa Gonfaron 2021 · INRAE Le jardin exemplaire (2020) · Météo-France Prévifeu/IFM limites (2017) · PDPFCI du Var 2008 · SNF FDF1–FDF5 (training referentials).

## What we need, by priority

**P1: gaps found when checking the corpus against the FDF4/FDF5 training programmes**
1. **Méthode de raisonnement tactique (MRT)**: full steps (situation, objectifs, idées de manœuvre, ordre initial, anticipation), for chef de site / chef de colonne, preferably feux de forêts.
2. **PC de site / poste de commandement in feux de forêts**: organisation, functions (chef PC, anticipation, renseignement, moyens, logistique, action/transmissions), cellule anticipation methods and products (SITAC, anticipation sheet, fire-spread hypotheses).
3. **Transmissions for FDF**: ordre de base départemental des transmissions (OBDT), ordre particulier / complémentaire des transmissions, tactical channels, air/ground frequencies.
4. **Topography and map reading for fire officers**: reading the terrain, DFCI maps, reconnaissance, "chevelu".

**P2: core doctrine and experience**
5. **Aude (11) / Occitanie**: SDIS 11 ordre départemental FDF, PDPFCI de l'Aude, préfecture de l'Aude arrêtés, any RETEX of the Rebaute/Ribaute fire (2025) or other Aude fires (Corbières 2025, Fabrezan, Lagrasse...).
6. **RETEX / PEX of large Mediterranean fires**: 2016–2025 feux de forêts (Var, Bouches-du-Rhône, Hérault, Gard, Pyrénées-Orientales, Corse, Gironde 2022 other than the one above), ENSOSP/PNRS RETEX, IGA/IGSC inspection reports.
7. **Fire behaviour and fire weather**: INRAE / Irstea / ONF documents on propagation, fire spread rate, flash-over (EGE), slope and wind effects, IFM / Prévifeu method (text version).
8. **Other departmental FDF orders (ODO/OODFF)** from Mediterranean SDIS: 13, 30, 66, 2A/2B, 83, 84, 04, 06, 07. These often contain PC de site organisation, sectorisation, anticipation and transmissions annexes.

**P3: useful context**
9. **Population protection in wildfire**: confinement vs evacuation, defendable space (OLD débroussaillement), guides for mayors (PCS feu de forêt).
10. **Aerial resources**: GAAr, ABE/HBE engagement, coordination air/sol (official, not news).
11. **ENSOSP/ENASIS course material** for FDF3, FDF4 and FDF5 (chef de groupe, colonne, site).

## Rules

- **Official or professional sources only:** DGSCGC / ministère de l'Intérieur, préfectures (gouv.fr), SDIS sites, ENSOSP / PNRS, ENASIS, ECASC/Valabre, INRAE, ONF, Météo-France, DFCI associations, IRMa, parliamentary or inspection reports. No news articles, forums, Scribd/Slideshare copies, or paywalled pages.
- **French documents first.** Others only if they are a recognised wildfire reference (e.g. NWCG Incident Response Pocket Guide), and mark the language.
- **Check every link.** Open each candidate and confirm that the URL leads to the document itself: a PDF, or a page with a direct download link, which you then record as the direct link. If a page needs a login, a cookie wall you would have to accept, or a CAPTCHA, do not bypass it: record it with status "login required" or "blocked".
- **Prefer the most recent version.** If several versions exist, list the newest and note the older ones in "notes".
- **Do not download any file, do not fill in any form, do not accept cookies beyond what is needed to read the page.**
- **Aim for 40–80 relevant documents.** Quality over quantity: skip a document if you cannot tell what it contains.

## Output: one Excel file, `wildfire_doctrine_sources.xlsx`

One sheet named `sources`, one row per document, with these columns in this order:

| column | content |
|---|---|
| `priority` | P1, P2 or P3 (from the list above) |
| `need_id` | the need number above (1–11) |
| `title` | exact document title |
| `issuer` | organisation that publishes it (e.g. DGSCGC, SDIS 13, préfecture de l'Aude, INRAE) |
| `doc_type` | GDO, GTO, ODO/OODFF, OBDT, PDPFCI, RETEX/PEX, course material, guide, report, article |
| `year` | publication or update year (blank if unknown) |
| `language` | fr / en |
| `pages` | number of pages if visible, else blank |
| `url_direct` | direct URL of the file (the link that downloads the PDF) |
| `url_page` | the web page where you found it |
| `status` | ok, login required, blocked, broken |
| `why_useful` | one sentence: what it brings for the cellule anticipation (cite the topic, e.g. "organisation du PC de site en 5 fonctions") |
| `covers_gap` | yes if it directly answers a P1 gap (MRT, PC de site, transmissions, topographie), else no |
| `notes` | older versions, scanned/no text, very large file, anything to check |

Sort by `priority`, then `need_id`, then `year` (newest first). At the end, add a second sheet `summary` with the count of documents per need and the list of needs for which you found nothing.

When you are done, tell me where the Excel file is saved and give a 5-line summary: the best 5 finds and the needs still uncovered.
