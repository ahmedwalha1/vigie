# Wildfire corpus catalog (collection phase)

Goal: collect what French firefighters actually learn and apply on forest fires, then sort it before designing the engine.
Status checked 2026-10-30 with a 1 KB GET. `ok` = server returns a PDF. `browser` = blocks scripts, try in a browser. `dead` = 404, find a new link.
Contents were NOT read: what each document holds comes from search snippets and must be confirmed after download.

**"Becomes" says what each document can turn into:**
- `card`: rules with a condition (if X, then do Y), matched against the Situation Object.
- `tool`: a table, threshold grid or formula that code computes and the LLM calls (it never computes itself).
- `knowledge`: concepts and vocabulary, for chat via chunks.
- `eval`: real cases to test the engine against.

## Already in `D:\DATA\RAG_docs` (kept after filtering)
| Document | Becomes |
|---|---|
| GTO Lutte Feux Forêts Espaces Naturels (2021) | card, tool |
| ONO FDF 2024 | card, tool (engagement and reinforcement levels) |
| Guide emploi moyens aériens | card (conditions for requesting aircraft) |
| GDO Feux Forêts (copy from `firefighter-rag/pdf_input`) | card |
| PEX SDIS 60 (3 p) | eval |
| GDO Commandement, Toxicité fumées, Électricité, Soutien intervenant | card (support) |

## A. Doctrine and strategy
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| guide_strategie_generale | Guide de stratégie générale (DSC, principles: attack on fires as they start, strategy) | knowledge, card | ok | https://enasis.fr/pluginfile.php/14908/mod_label/intro/0%20Guide%20Strategie%20Gale.pdf |
| gnr_fdf_2020 | Guide national de référence FdF (2020 update; mostly training organisation and job sheets) | knowledge (roles) | dead | https://interieur.gouv.fr/content/download/122895/985765/file/GNR%20FdF%202020.pdf |

## B. Training courses (how firefighters learn it)
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| fdf1_milieu_types_feu | FDF1: forest environment, fire types, extinction methods | knowledge | ok | https://enasis.fr/pluginfile.php/14909/mod_label/intro/2021%20FDF%201%20Milieu%20forestier%20-%20types%20de%20feu%20-%20proc%C3%A9d%C3%A9s%20dextinction.pdf |
| fdf1_organisation | FDF1: roles from firefighter up to site commander | knowledge | ok | https://enasis.fr/pluginfile.php/14909/mod_label/intro/2021%20FDF%201%20Organisation%20fonctionnelle.pdf |
| fdf1_vehicules | FDF1: vehicles and forestry equipment (capacities) | tool (resource capacities) | ok | https://enasis.fr/pluginfile.php/14909/mod_label/intro/2021%20FDF%201%20V%C3%A9hicules%20de%20lutte%20et%20mat%C3%A9riels%20de%20forestage.pdf |
| fdf2_mgo_attaque | **FDF2: general conduct of operations and choice of attack type**; "confinement is the rule, evacuation the exception" | **card** | ok | https://enasis.fr/pluginfile.php/14953/mod_label/intro/2021%20FDF%202%20MGO%20choix%20du%20type%20dattaque.pdf |
| livret_apprenant_fdf2 | FDF2 learner booklet (2023) | knowledge, eval | ok | https://enasis.fr/pluginfile.php/70489/mod_resource/content/8/Livret_apprenant%20FDF%202.pdf |
| livret_chef_groupe | FDF3 group leader training booklet (2022) | card, eval | ok | https://enasis.fr/pluginfile.php/95444/mod_resource/content/2/livret%20de%20formation.pdf |
| livret_fdf4_valabre | **FDF4 column leader booklet (Valabre)**: sector command, anticipation | **card**, eval | ok | https://enasis.fr/pluginfile.php/95445/mod_resource/content/1/Livret%20de%20Formation%20FDF4.pdf |
| livret_stagiaire_fdf1_2013 | FDF1 trainee booklet (2013, older) | knowledge | ok | https://enasis.fr/pluginfile.php/6147/mod_resource/content/3/livret%20stagiaire%20FDF%201%202013%20bass%20def.pdf |
| snf_fdf1 … snf_fdf5 | National training scheme sheets FDF1 to FDF5 (FDF5 = site command, MRT) | knowledge | ok | https://preproduction.enasis.fr/pluginfile.php/97293/mod_page/content/30/FDF_1.pdf (replace `FDF_1` with `FDF_2` … `FDF_5`) |
| ip07_fdf_2026 | SDIS standing instruction FDF 2026: PC, **anticipation cell**, AERO officer | **card** | ok | https://enasis.fr/pluginfile.php/232867/mod_resource/content/1/IP%2007%20-%20Feux%20de%20for%C3%AAts%20et%20despaces%20naturels%20-%202026.pdf |
| dcis_chaine_commandement | FDF command chain (slides) | knowledge | ok | https://enasis.fr/pluginfile.php/81133/mod_resource/content/2/4.DCIS_Les%20acteurs%20FDF%20-%20La%20chaine%20de%20commandement.pdf |
| fmapa_fdf_2025 | FDF continuing training 2025 | knowledge | ok | https://enasis.fr/pluginfile.php/14955/mod_label/intro/1%20FMAPA%20FDF%202025.pdf |
| gto_fen_etablissements | Hose lays from CCF/CCRM engines | tool (water, hose lengths) | login required | https://enasis.fr/pluginfile.php/62621/mod_folder/content/0/GTO_FEN_etablissements_CCF_CCRM.pdf |

## C. Operations orders (danger levels to engagement: tables the code can apply)
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| odo_fdf_2021 | Departmental operations order FDF 2021: intervention groups, engagement levels, daily risk sheet | **tool**, card | ok | https://enasis.fr/pluginfile.php/14908/mod_label/intro/ODO%20FDF%202021.pdf |
| od_fdf_ain | Ain departmental order, forest fires | tool, card | ok | https://www.ain.gouv.fr/contenu/telechargement/22737/157407/file/OD%20Feu%20de%20for%C3%AAts.pdf |
| sdis05_od_fdf_2024 | SDIS 05 order FDF 2024 plus 2023 experience report (slides) | tool, eval | ok | https://risknat.org/wp-content/uploads/2024/07/2024_JTech-GIRN_Presentation_SDIS-05-OD-FDF-2024-REX-2023_COLLIER.P.pdf |
| oodff_gironde_2020 | Gironde order FDF 2020 | tool, card | dead | (old gironde.gouv.fr link, 404) |

## D. Experience reports (real decisions, for cards and eval)
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| retex_gironde_landes_2022 | **Official RETEX La Teste / Landiras 2022** | **eval**, card | ok | https://www.gironde.gouv.fr/contenu/telechargement/64007/426953/file/RETEX%20incendies%20-%20Gironde%20et%20Landes%20-%20octobre%202022.pdf |
| crise_fdfen_grandest | Crisis management FDFEN (Grand Est, 2026) | eval | ok | https://www.datagrandest.fr/public/cms/jt-risques-20260604/09_crise_fdfen_vdef.pdf |
| retex_sdis44/56_2022, pex_sdis60_gestion_op, retex_sdis44_conf2023 | SDIS 44, 56, 60 RETEX on the 2022 season | eval | dead | Search the RETEX library on https://pnrs.ensosp.fr (category Feux de forêts et espaces naturels) |

## E. Tactics
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| feux_tactiques_var | Tactical fires: backfire and tactical burning, conditions, legal framework | **card** | ok | https://www.var.gouv.fr/contenu/telechargement/11258/100751/file/les-feux-tactiques.pdf |

## F. Fire behaviour and weather (sources for tools)
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| inrae_modeles_propagation | INRAE: empirical spread models (slope, wind, fuel) | **tool** | browser (HAL page) | https://hal.inrae.fr/hal-02669644/document |
| inrae_redurisk_interface | INRAE: fire behaviour at the wildland-urban interface (2023 slides) | knowledge, card | ok | https://recover.paca.hub.inrae.fr/content/download/4428/40811?version=1 |
| meteofrance_ifm_limites | Météo-France: what the IFM index means and its limits | knowledge, tool | ok | https://oeil.nc/sites/default/files/pdf/FORUM_SURVEILLANCE_ENVIRONNEMENTALE/%234/6-%20METEO%20FRANCE_Forum_incendies_NC.pdf |

## G. DFCI and terrain
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| dfci_guide_bdr_v4 | DFCI equipment guide, Bouches-du-Rhône v4 (2023): track classes, water points | **tool** (track class to vehicle access) | ok | https://www.bouches-du-rhone.gouv.fr/index.php/contenu/telechargement/54812/394986/file/230111_GuideequipementDFCI-v4.pdf |
| dfci_guide_var_complet | Complete DFCI guide, Var | tool, card | ok | https://www.var.gouv.fr/contenu/telechargement/27275/186092/file/guide_complet_dfci.pdf |
| dfci_pistes_var_usage | Var: rules for using DFCI tracks | card | browser | https://mdph.var.fr/documents/20142/1965810/7-PRECONISATIONS+TECH+D%27UTILISATION+DES+PISTES+DFCI.pdf/285bd1a5-a364-b864-b1df-f7bd5039daf3 |
| pdpfci_83 | Var departmental plan for protecting forests against fire | knowledge (local) | ok | https://www.var.gouv.fr/contenu/telechargement/6223/75576/file/Plan_Departemental_de_Protection_des_Forets_Contre_les_Incendies_83-pdf_cle6195f1.pdf |

## H. Population: evacuation and sheltering
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| irma_evac_confinement | IRMa: COS strategy for evacuation and sheltering depends on site defensibility (Gonfaron 2021) | card | ok | https://www.irma-grenoble.com/PDF/risques_infos/N44/44article09.pdf |

## I. Aude context
| id | Document | Becomes | Status | URL |
|---|---|---|---|---|
| corbieres_2032_aude | "Corbières 2032" report after the Ribaute fire (2025) | knowledge (local), eval | ok | https://agriculture.gouv.fr/telecharger/154647 |

## Still missing: ask the planning cell
- SDIS 11 (Aude) departmental FDF operations order, and SDIS 83 (Var) for the dev data.
- A RETEX of the Ribaute fire (Aug 2025).
- Real SAOIECL briefs or orders from the cell, which are the gold standard for output.
- The "méthode d'analyse de la zone d'intervention" course material referenced by FDF2 (not found online).
