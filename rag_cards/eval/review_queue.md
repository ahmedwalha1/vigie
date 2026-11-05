# Card review queue

Set `status: reviewed` in `rag_cards/cards/<id>.yaml` (edit statement/conditions if needed), or delete the file.
Order: cards with conditions (used by the brief), then the rest, spec-sheet lines last.

| # | id | doc p. | statement | conditions | warnings |
|---|---|---|---|---|---|
| 1 | pente_long_durabilite | 230111_Guideequipement p.16 | Pour une durabilité optimale sous climat méditerranéen, la pente en long doit se situer entre 3 % et 8 %. | slope_pct <= 8 | 2 |
| 2 | agricole_risque_moisson_temps | GDO-Feux-Forets-Espace p.25 | Le risque d'incendie agricole augmente significativement lorsque la température dépasse 30 °C. | air_temperature_c >= 30; relative_humidity_pct < 30 | 0 |
| 3 | relief_col_danger | GDO-Feux-Forets-Espace p.34 | Les cols et les points de divergence de talwegs constituent des points névralgiques déterminants. | terrain_form == col | 1 |
| 4 | temp_30_penibilite_personnel | GDO-Feux-Forets-Espace p.35 | Au-delà de 30 °C, la pénibilité d'intervention pour le personnel au sol et le risque de déshydratation s'accroissent considérablement. | air_temperature_c >= 30 | 0 |
| 5 | temp_35_c_aggravant | GDO-Feux-Forets-Espace p.35 | Les températures supérieures à 35 °C constituent un facteur aggravant. | air_temperature_c >= 35 | 0 |
| 6 | temp_40_frequentisation | GDO-Feux-Forets-Espace p.35 | Les températures supérieures à 40 °C sont devenues fréquentes sur l'intégralité du territoire national. | air_temperature_c >= 40 | 0 |
| 7 | eg_conditions_foehn_hygrometrie_inf_10 | GDO-Feux-Forets-Espace p.36 | En régime de foehn, l'humidité atmosphérique peut s'abaisser à moins de 10 %, voire de 5 %. | relative_humidity_pct <= 10; relative_humidity_pct <= 5 | 1 |
| 8 | eg_conditions_hygrometrie_inf_30 | GDO-Feux-Forets-Espace p.36 | En dessous de 30 %, l'éclosion et la propagation du feu sont très fortement aggravées. | relative_humidity_pct < 30 | 1 |
| 9 | propagation_risk_humidity | GDO-Feux-Forets-Espace p.36 | Lorsque l'hygrométrie dépasse 50 %, le risque d'éclosion du feu est faible et sa propagation est ralentie. | relative_humidity_pct >= 50 | 0 |
| 10 | ege_risk_thresholds_e30f | GDO-Feux-Forets-Espace p.39 | Le risque de feux de forêts est considéré comme majeur lorsque la pente dépasse 30 degrés, la température dépasse 30 °C, l'hygrométrie est inférieure à 30 % et  | air_temperature_c >= 30; relative_humidity_pct <= 30; wind_speed_kmh >= 30; slope_deg >= 30 | 0 |
| 11 | ege_relief_conditions_plateau | GDO-Feux-Forets-Espace p.79 | Sur les plateaux, même avec une faible densité végétale, une herbe basse ou un petit maquis clairsemé peut entraîner un phénomène de tapis de feu. | terrain_form == plateau | 1 |
| 12 | ege_risk_thresholds | GDO-Feux-Forets-Espace p.79 | Le risque d'embrasement généralisé éclair est favorisé par des températures supérieures à 35 °C, un vent entre 20 et 50 km/h et une hygrométrie inférieure à 30  | air_temperature_c >= 35; relative_humidity_pct < 30 | 0 |
| 13 | distance_sapeurs_pompiers_rte | GDO-Feux-Forets-Espace p.89 | Les sapeurs-pompiers ne doivent pas s'approcher de moins de 5 mètres des ouvrages RTE lors d'une mise hors tension. | power_line_in_fire_path == True | 0 |
| 14 | vent_limit_ground_rolling | Guide-emploi-moyens-ae p.20 | Le roulage au sol est interdit lorsque la force du vent dépasse 75 km/h. | wind_speed_kmh >= 75 | 0 |
| 15 | wind_limit_takeoff_landing | Guide-emploi-moyens-ae p.20 | Le vent traversier ne doit pas dépasser 40 km/h pour les aéronefs terrestres ni 22 km/h pour les hydravions. | wind_speed_kmh > 40 | 1 |
| 16 | vent_decollage_atterrissage_limite | Guide-emploi-moyens-ae p.24 | Le vent traversier ne doit pas dépasser 45 km/h pour le décollage ou l'atterrissage. | wind_speed_kmh > 45 | 1 |
| 17 | vent_roulage_sol_limite | Guide-emploi-moyens-ae p.24 | Le roulage au sol est interdit lorsque la force du vent dépasse 96 km/h. | wind_speed_kmh >= 96 | 0 |
| 18 | vent_limit_ground_movement | Guide-emploi-moyens-ae p.30 | Le roulage au sol est interdit lorsque la force du vent dépasse 96 km/h. | wind_speed_kmh >= 96 | 0 |
| 19 | wind_limit_takeoff_landing_2 | Guide-emploi-moyens-ae p.30 | Le vent traversier ne doit pas dépasser 55 km/h pour le décollage ou l'atterrissage. | wind_speed_kmh > 55 | 1 |
| 20 | wind_limit_100kmh | Guide-emploi-moyens-ae p.57 | Le vent doit rester inférieur à 52 nœuds (100 km/h) pour permettre le roulage. | wind_speed_kmh >= 100 | 0 |
| 21 | vent_thresholds_classification | Guide-emploi-moyens-ae p.81 | Le vent est classé faible si il est inférieur à 20 km/h, moyen s'il est inférieur à 40 km/h et fort s'il dépasse 25 nœuds. | wind_speed_kmh < 20 | 0 |
| 22 | agricultural_cut_maintenance | dfci_guide_var_complet p.20 | L'entretien régulier des zones interstitielles (fossés, talus, haies et friches) est impératif. | vegetation_type == cultures | 0 |
| 23 | debroussaillement_houppiers_topographie_favorable | dfci_guide_var_complet p.25 | Porter la distance entre les houppiers à 5 mètres si le terrain est plat ou si la pente du versant exposé au vent dominant est inférieure à 10 %. | slope_pct <= 10 | 2 |
| 24 | debroussaillement_houppiers_cote_aval | dfci_guide_var_complet p.26 | Éloigner les cimes du côté aval de la bande de roulement le long d'un versant. | terrain_form == versant | 0 |
| 25 | croute_col | dfci_guide_var_complet p.36 | Les cols constituent des points critiques en raison de la convergence des vents et des accélérations. | terrain_form == col | 0 |
| 26 | sncf_commander_clarity | ip07_fdf_2026 p.18 | Le COS doit identifier sans confusion le type de tension et la situation précise de la ligne. | power_line_in_fire_path == True | 0 |
| 27 | vent_max_op | Guide-emploi-moyens-ae p.29 | Le vent doit être nul ou inférieur à 20 nœuds. | wind_speed_kmh > 36 | 2 |
| 28 | vent_operatoire_max | Guide-emploi-moyens-ae p.33 | Les opérations sont limitées à un vent nul ou maximum de 15 nœuds. | wind_speed_kmh > 27 | 2 |
| 29 | vent_max_op_2 | Guide-emploi-moyens-ae p.37 | Le vent doit être nul ou inférieur à 25 nœuds. | wind_speed_kmh > 45 | 2 |
| 30 | reconnaissance_continuity_principle | 2021 FDF 2 MGO choix d p.5 | La reconnaissance doit être dynamique et continue tout au long du sinistre. |  | 0 |
| 31 | confinement_vs_evacuation_rule | 2021 FDF 2 MGO choix d p.6 | L'évacuation est réservée aux cas exceptionnels, car elle est généralement dangereuse. |  | 0 |
| 32 | attack_phase_equipment_access_principle | 2021 FDF 2 MGO choix d p.7 | L'engin de l'unité doit laisser libre accès aux autres Centres de Commandement et de Feu (CCF) selon les besoins. |  | 0 |
| 33 | attack_phase_impact_limitation | 2021 FDF 2 MGO choix d p.7 | L'objectif est de limiter l'impact sur les personnes, les animaux et les biens tout en évitant l'élargissement du front. |  | 0 |
| 34 | attack_phase_mobility_principle | 2021 FDF 2 MGO choix d p.7 | Le dispositif opérationnel doit maintenir une mobilité et une rapidité de déplacement pour s'adapter à l'évolution du sinistre. |  | 0 |
| 35 | attack_phase_objectives | 2021 FDF 2 MGO choix d p.7 | La phase d'attaque doit impliquer une action directe sur l'évolution naturelle du feu. |  | 0 |
| 36 | attack_phase_safety_priority | 2021 FDF 2 MGO choix d p.7 | L'efficacité et la rapidité de la phase d'attaque doivent être menées tout en priorisant l'aspect sécuritaire. |  | 0 |
| 37 | attack_phase_stages_definition | 2021 FDF 2 MGO choix d p.8 | Le feu est fixé lorsque la progression s'arrête à l'extérieur du contour actuel. |  | 1 |
| 38 | attack_phase_stages_definition_2 | 2021 FDF 2 MGO choix d p.8 | Le feu est maîtrisé lorsque les moyens disponibles empêchent toute progression et que l'intensité diminue. |  | 1 |
| 39 | attack_flank_priority | 2021 FDF 2 MGO choix d p.11 | L'attaque de flanc vise à engager les moyens sur l'avant du flanc le plus défavorable. |  | 0 |
| 40 | attack_perce_condition | 2021 FDF 2 MGO choix d p.11 | L'attaque par percée de flancs est mise en œuvre en cas de front de feu violent ou de difficulté d'accès. |  | 1 |
| 41 | attack_front_objective | 2021 FDF 2 MGO choix d p.12 | L'objectif de l'attaque de front est de stopper la propagation du feu le plus rapidement possible. |  | 0 |
| 42 | attack_front_wind_condition | 2021 FDF 2 MGO choix d p.12 | L'attaque de front par l'extérieur est possible uniquement lorsque le vent est nul à modéré. |  | 1 |
| 43 | defense_dynamic_movement | 2021 FDF 2 MGO choix d p.13 | Pour une ligne d'appui dynamique, les engins doivent progresser en colonne, espacés sur ordre. |  | 0 |
| 44 | defense_static_positioning | 2021 FDF 2 MGO choix d p.13 | Pour une ligne d'appui statique, les engins doivent être espacés sur ordre et en position statique. |  | 0 |
| 45 | tactical_fire_objective | 2021 FDF 2 MGO choix d p.15 | Le feu tactique a pour objectif de stopper la propagation d'un incendie sur une lisière. |  | 0 |
| 46 | dih_mission_scope | 2021 FDF 2 MGO choix d p.16 | Les détachements d'intervention héliportés (DIH) agissent sur des zones inaccessibles aux moyens de lutte terrestres. |  | 0 |
| 47 | dis_mission_scope | 2021 FDF 2 MGO choix d p.16 | Les détachements d'intervention spécialisés (DIS) interviennent dans des zones inaccessibles aux moyens conventionnels. |  | 0 |
| 48 | feu_elliptique_vent | 2021 FDF 2 MGO choix d p.19 | La forme majoritaire des feux devient elliptique lorsque le vent et/ou la pente sont présents. |  | 1 |
| 49 | feu_isotrope_plan | 2021 FDF 2 MGO choix d p.19 | Un feu se développe de manière isotrope (distribution circulaire identique dans toutes les directions) lorsqu'il évolue sans vent sur une surface plane. |  | 0 |
| 50 | crepitement_sec_virulence | 2021 FDF 2 MGO choix d p.22 | Un crépitement sec mais fort indique que le feu est virulent ou qu'il vient de toucher un combustible de choix. |  | 1 |
| 51 | ronflement_grand_feu | 2021 FDF 2 MGO choix d p.22 | Un ronflement puissant caractérise un grand feu qui génère son propre vent local. |  | 1 |
| 52 | odeur_essences_volatiles | 2021 FDF 2 MGO choix d p.23 | Une forte odeur aromatique d'herbes à grillades, de térébenthine ou d'essences volatiles indique que la végétation privée d'eau libère des essences volatiles. |  | 0 |
| 53 | objective_contain_initial | 230111_Guideequipement p.4 | Il faut maîtriser les éclosions au stade initial. |  | 0 |
| 54 | objective_limit_catastrophe | 230111_Guideequipement p.4 | Il faut limiter les développements catastrophiques. |  | 0 |
| 55 | objective_prevent_fire | 230111_Guideequipement p.4 | L'objectif primordial est d'empêcher les feux en identifiant les causes, estimant et prévoyant le risque. |  | 0 |
| 56 | principle_anticipation | 230111_Guideequipement p.4 | L'anticipation est une règle absolue qui exige de résoudre les problèmes d'incendie aussi loin que possible en amont. |  | 0 |
| 57 | principle_cut_effectiveness | 230111_Guideequipement p.4 | Une coupure n'est efficace que lorsqu'elle est tenue. |  | 1 |
| 58 | principle_global_approach | 230111_Guideequipement p.4 | L'approche globale repose sur l'indispensable complémentarité de la prévention et de la lutte. |  | 0 |
| 59 | principle_confinement_rule | 230111_Guideequipement p.5 | Le confinement doit rester la règle. |  | 0 |
| 60 | ege_conditions_flash_over | 230111_Guideequipement p.9 | Les gaz produits par la distillation des végétaux peuvent être piégés et s'accumuler dans le fond de vallons, thalwegs ou cuvettes. |  | 4 |
| 61 | pdpfci_approval | 230111_Guideequipement p.11 | Le Plan Départemental de Protection de la Forêt Contre l'Incendie doit être approuvé par le Préfet. |  | 1 |
| 62 | eau_authorisation | 230111_Guideequipement p.12 | Les travaux modifiant notablement le régime des eaux ou leur qualité nécessitent une autorisation ou déclaration. |  | 1 |
| 63 | ebc_cut_declaration | 230111_Guideequipement p.12 | Les coupes d'arbres en zone EBC nécessitent une déclaration préalable, sauf exceptions OLD, PSG ou aménagement. |  | 1 |
| 64 | maitrise_fonciere | 230111_Guideequipement p.12 | Les ouvrages DFCI doivent avoir une maîtrise foncière. |  | 1 |
| 65 | principle_anticipate_ecological_issues | 230111_Guideequipement p.13 | Les principaux enjeux paysagers et écologiques doivent être identifiés en amont. |  | 0 |
| 66 | principle_conformity_and_competence | 230111_Guideequipement p.13 | Les modalités de réalisation doivent être conformes aux normes en vigueur, réalistes et applicables par des équipes compétentes. |  | 0 |
| 67 | principle_minimize_impact | 230111_Guideequipement p.13 | Les caractéristiques (positionnement, contours et formes) des aménagements doivent être définies pour minimiser les impacts potentiels. |  | 0 |
| 68 | principle_prefer_least_impact | 230111_Guideequipement p.13 | La préférence technique est donnée à l'option la moins impactante sur le plan écologique et paysager. |  | 0 |
| 69 | piste_largeur_minimale | 230111_Guideequipement p.14 | La largeur minimale de la chaussée d'une piste DFCI en terrain naturel doit être de 4 mètres. |  | 0 |
| 70 | accotement_aval_charge | 230111_Guideequipement p.15 | La charge d'éprouvage minimale pour l'accotement aval est de 25 tonnes. |  | 0 |
| 71 | plateforme_croisement | 230111_Guideequipement p.15 | La largeur de la plate-forme conditionne essentiellement les possibilités de croisement. |  | 0 |
| 72 | voies_eau_espacement | 230111_Guideequipement p.15 | L'espacement des voies d'eau dans la chaussée doit être de 50 mètres sur les secteurs pentus. |  | 0 |
| 73 | piste_rayon_courbure_minimal | 230111_Guideequipement p.16 | Le rayon de courbure intérieur minimal pour les pistes en zone à forte pente ou lacets doit être de 11 mètres. |  | 0 |
| 74 | profondeur_fosse_recommandee | 230111_Guideequipement p.17 | La profondeur d'un fossé doit être de 25 cm au niveau du côté amont et de 40 cm au niveau du côté aval. |  | 0 |
| 75 | soutenement_talus_instable | 230111_Guideequipement p.17 | Tous les talus instables et de grande hauteur doivent être équipés d'un soutènement à la base. |  | 0 |
| 76 | dfci_barrier_min_height | 230111_Guideequipement p.20 | La hauteur minimale d'une barrière métallique pour fermer une piste DFCI en périphérie de massif doit être de 4 mètres. |  | 0 |
| 77 | eau_capacite_enterree_max | 230111_Guideequipement p.21 | Une capacité de 120 mètres cubes est possible dans des conditions favorables. |  | 0 |
| 78 | eau_capacite_enterree_min | 230111_Guideequipement p.21 | Les citernes enterrées doivent avoir une capacité minimale de 60 mètres cubes. |  | 0 |
| 79 | eau_densite_citerne | 230111_Guideequipement p.21 | Une citerne DFCI doit être disponible pour chaque 350 hectares. |  | 0 |
| 80 | eau_surete_personnel | 230111_Guideequipement p.21 | Le personnel doit respecter un débroussaillement de 50 mètres autour des points d'eau. |  | 0 |
| 81 | eau_trappe_visite_enterree | 230111_Guideequipement p.21 | Les citernes enterrées doivent avoir une trappe de visite avec échelle et serrure DFCI. |  | 0 |
| 82 | eau_trappe_visite_mixed | 230111_Guideequipement p.22 | Les points d'eau mixtes doivent avoir un demi-raccord NF S61-703 directement accessible. |  | 0 |
| 83 | coupure_objectif_biomasse | 230111_Guideequipement p.23 | Les travaux sur les coupures de combustible visent à maîtriser le développement de la biomasse. |  | 0 |
| 84 | coupure_objectif_circulation | 230111_Guideequipement p.23 | La première étape d'une coupure de combustible doit permettre la circulation des engins de lutte. |  | 0 |
| 85 | coupure_objectif_cloisonnement | 230111_Guideequipement p.23 | Les coupures de combustible doivent permettre le cloisonnement des massifs. |  | 0 |
| 86 | coupure_objectif_continuite | 230111_Guideequipement p.23 | Une coupure de combustible doit présenter une rupture végétale horizontale et verticale. |  | 0 |
| 87 | coupure_objectif_reduction | 230111_Guideequipement p.23 | Les coupures de combustible doivent réduire la puissance d'un front de feu. |  | 0 |
| 88 | coupure_objectif_siege | 230111_Guideequipement p.23 | Une coupure de combustible doit constituer une zone d'appui aux moyens de lutte. |  | 0 |
| 89 | bds_vegetation_control_methods | 230111_Guideequipement p.26 | La végétation arbustive et herbacée sur une bande débroussaillée de sécurité doit être maîtrisée. |  | 0 |
| 90 | dfci_cutting_height_limit | 230111_Guideequipement p.27 | Les abattages doivent être effectués au niveau du sol. |  | 1 |
| 91 | dfci_cutting_location_priority | 230111_Guideequipement p.27 | Les éclaircies doivent être situées prioritairement au-delà et en continuité des zones de coupures de combustibles. |  | 0 |
| 92 | dfci_stratification_avoidance | 230111_Guideequipement p.27 | Il est interdit d'avoir une superposition de strates après le débroussaillement. |  | 0 |
| 93 | dfci_ventilation_height_limit | 230111_Guideequipement p.27 | L'élagage doit être effectué sur un tiers de la hauteur des arbres. |  | 1 |
| 94 | dfci_phase_duration_limit | 230111_Guideequipement p.28 | Les éclaircies doivent être réalisées en un maximum de deux ou trois phases. |  | 1 |
| 95 | dfci_phase_max_count | 230111_Guideequipement p.28 | Le nombre maximum de phases pour une éclaircie DFCI est de trois. |  | 1 |
| 96 | dfci_phase_spacing_limit | 230111_Guideequipement p.28 | Les phases d'éclaircie doivent être espacées de trois à cinq ans. |  | 1 |
| 97 | piste_signalisation_caracteres | 230111_Guideequipement p.29 | Utiliser des caractères blancs sur fond rouge avec un listel de 1 cm et une hauteur de lettre de 7 cm. |  | 0 |
| 98 | piste_signalisation_cote | 230111_Guideequipement p.29 | Positionner les bornes DFCI sur le côté droit de l'entrée de la piste. |  | 0 |
| 99 | piste_signalisation_dimension_plaque | 230111_Guideequipement p.29 | Fixer les plaques aluminium réfléchissantes DFCI avec une longueur de 27.5 cm et une hauteur de 20 cm. |  | 0 |
| 100 | piste_signalisation_distance | 230111_Guideequipement p.29 | Installer des panneaux directionnels DFCI à 50 mètres avant l'embranchement d'une piste. |  | 0 |
| 101 | piste_signalisation_interdiction | 230111_Guideequipement p.29 | Interdire l'accès aux pistes forestières en périphérie du massif. |  | 0 |
| 102 | feux_sol_reunion_temperature | GDO-Feux-Forets-Espace p.23 | La température au cœur des roches volcaniques et du sol peut atteindre 200 °C. |  | 0 |
| 103 | sensibilite_feux_outremer | GDO-Feux-Forets-Espace p.23 | Les massifs forestiers d'outre-mer situés dans des régions humides en toute saison sont peu sensibles au feu. |  | 1 |
| 104 | agricole_risque_ogm_huile | GDO-Feux-Forets-Espace p.24 | Les cultures génétiquement modifiées telles que le colza possèdent une teneur accrue en huile. |  | 0 |
| 105 | feux_sol_reunion_epoque | GDO-Feux-Forets-Espace p.24 | La période de risque pour les feux de sol sur l'île de la Réunion s'étend d'octobre à décembre. |  | 1 |
| 106 | sensibilite_feux_continentaux | GDO-Feux-Forets-Espace p.24 | Lors de sécheresses exceptionnelles, les espèces résistantes mal au stress hydrique basculent vers une sensibilité forte à l'incendie. |  | 2 |
| 107 | relief_acceleration_threshold | GDO-Feux-Forets-Espace p.31 | La vitesse du feu est modifiée lorsque la pente atteint un pourcentage élevé. |  | 2 |
| 108 | relief_exposition_nord | GDO-Feux-Forets-Espace p.33 | Les expositions Nord subissent un rayonnement solaire plus faible et portent une végétation moins sèche. |  | 0 |
| 109 | relief_exposition_sud | GDO-Feux-Forets-Espace p.33 | Les expositions Sud subissent un rayonnement solaire plus important favorisant la combustion. |  | 0 |
| 110 | relief_favorable_lutte | GDO-Feux-Forets-Espace p.34 | Les actions de lutte sont efficaces et sûres dans les situations topographiques favorables. |  | 0 |
| 111 | relief_venturi_danger | GDO-Feux-Forets-Espace p.34 | Les situations topographiques de danger potentiel doivent être évitées. |  | 0 |
| 112 | propagation_threshold_3_percent | GDO-Feux-Forets-Espace p.37 | En conditions météorologiques moyennes, la vitesse de propagation de l'incendie est estimée à 3 % de la vitesse du vent moyen. |  | 1 |
| 113 | propagation_wind_direction | GDO-Feux-Forets-Espace p.37 | La direction du vent détermine la forme finale de la zone brûlée par rapport au point d'origine. |  | 0 |
| 114 | propagation_wind_speed_impact | GDO-Feux-Forets-Espace p.37 | La vitesse du vent conditionne directement l'ampleur potentielle du sinistre. |  | 0 |
| 115 | propagation_extreme_stress | GDO-Feux-Forets-Espace p.38 | En situation de stress hydrique extrême avec végétation dense en graminées, la vitesse de propagation peut atteindre entre 4 % et 10 % de la vitesse du vent. |  | 0 |
| 116 | propagation_wind_strength_factor | GDO-Feux-Forets-Espace p.39 | Plus la violence du vent est grande, plus l'axe de propagation et la rapidité du feu sont accentués. |  | 1 |
| 117 | iepx_niveau_3 | GDO-Feux-Forets-Espace p.43 | Lorsque l'indice IEPx atteint le niveau 3 sur 5. |  | 0 |
| 118 | iepx_niveau_4 | GDO-Feux-Forets-Espace p.43 | Lorsque l'indice IEPx atteint le niveau 4 sur 5. |  | 0 |
| 119 | iepx_niveau_5 | GDO-Feux-Forets-Espace p.43 | Lorsque l'indice IEPx atteint le niveau 5 sur 5. |  | 1 |
| 120 | ifm_maximum_calculation | GDO-Feux-Forets-Espace p.43 | L'indice forêt météo doit être calculé au moment le plus défavorable de la journée. |  | 0 |
| 121 | ifm_level_6_threshold | GDO-Feux-Forets-Espace p.45 | Lorsque l'indice atteint le niveau 6 (Extrême), la zone est extrêmement sensible et le niveau de sécheresse est extrême. |  | 3 |
| 122 | meteo_indicators_national | GDO-Feux-Forets-Espace p.45 | L'analyse nationale du danger météorologique d'incendie repose sur trois indicateurs principaux. |  | 0 |
| 123 | d_broussaillement_objectif | GDO-Feux-Forets-Espace p.47 | Le débroussaillement vise à réduire la quantité de combustible végétal pour diminuer l'intensité et limiter la propagation des incendies. |  | 0 |
| 124 | pyrolyse_temp_limit | GDO-Feux-Forets-Espace p.59 | Les produits de pyrolyse restent non inflammables jusqu'à 280 °C. |  | 0 |
| 125 | niveau_6_surface_inf | GDO-Feux-Forets-Espace p.60 | Le niveau de puissance est classé exceptionnel lorsque la surface menacée par le feu dépasse 10 000 hectares. |  | 0 |
| 126 | seuil_bruleur_distance | GDO-Feux-Forets-Espace p.61 | Une brûlure de la peau peut survenir à une distance comprise entre 50 et 55 mètres du front de flamme en l'absence d'équipements de protection individuelle. |  | 0 |
| 127 | seuil_douleur_distance | GDO-Feux-Forets-Espace p.61 | Le seuil de douleur pour les intervenants sans EPI est atteint à une distance comprise entre 65 et 70 mètres du front de flamme. |  | 0 |
| 128 | surface_fire_equipment_risk | GDO-Feux-Forets-Espace p.64 | Les engins agricoles contenant de grandes quantités de carburant et d'huile hydraulique sont à risque de propagation du sinistre. |  | 0 |
| 129 | surface_fire_height_limit | GDO-Feux-Forets-Espace p.64 | Les feux de récoltes sur pied se caractérisent par un front de flamme atteignant entre 3 et 4 mètres de hauteur. |  | 0 |
| 130 | surface_fire_mistral_speed | GDO-Feux-Forets-Espace p.64 | Dans la partie sud du Pays, le vent du Mistral peut rendre la vitesse de propagation des feux de surface rapide. |  | 0 |
| 131 | surface_fire_speed_limit | GDO-Feux-Forets-Espace p.64 | Pour les feux de surface se développant librement sur garrigue ou landes, la vitesse de propagation est comprise entre 0,5 et 1 km/h. |  | 0 |
| 132 | surface_fire_speed_oleaginous | GDO-Feux-Forets-Espace p.64 | Les récoltes oléagineux présentent un flux thermique important. |  | 0 |
| 133 | surface_fire_stubble_height_limit | GDO-Feux-Forets-Espace p.64 | Les feux de chaumes se caractérisent par des flammes dont la hauteur est généralement inférieure ou égale à 1 mètre. |  | 0 |
| 134 | surface_fire_stubble_contact_risk | GDO-Feux-Forets-Espace p.66 | Le risque incendie sur les champs coupés non déchaumés est fort en raison du contact possible des pots d'échappement avec le chaume. |  | 0 |
| 135 | surface_fire_uniformity_factor | GDO-Feux-Forets-Espace p.66 | L'uniformité de la végétation sur de grandes surfaces est un facteur majorant du développement du sinistre. |  | 0 |
| 136 | surface_fire_wind_factor | GDO-Feux-Forets-Espace p.66 | Le développement rapide et difficilement contrôlable des feux virulents est augmenté par le vent. |  | 0 |
| 137 | pyrocummulus_height_threshold | GDO-Feux-Forets-Espace p.69 | Les nuages pyrocumulus se forment lorsque le mélange se déplace entre 0 et 15 km dans la troposphère. |  | 0 |
| 138 | pyrocumulonimbus_altitude_threshold | GDO-Feux-Forets-Espace p.69 | La formation de pyrocumulonimbus est possible si la colonne convective atteint une altitude supérieure à 15 km. |  | 0 |
| 139 | eg_conditions_favorables | GDO-Feux-Forets-Espace p.71 | Le nombre de sautes de feu augmente lorsque le vent est fort ou que l'hygrométrie est faible. |  | 1 |
| 140 | eg_difficulte_maitrise | GDO-Feux-Forets-Espace p.71 | Un front de feu devient très difficilement maîtrisable si la puissance atteint 10 000 kW/m. |  | 0 |
| 141 | eg_maitrise_puissance | GDO-Feux-Forets-Espace p.71 | La maîtrise d'un incendie au sol est possible jusqu'à une puissance de 2000 kW/m. |  | 0 |
| 142 | eg_portee_fonctionnelle | GDO-Feux-Forets-Espace p.71 | La portée des sautes de feu dépend du diamètre, de la masse et de la température des particules. |  | 0 |
| 143 | eg_risque_accident | GDO-Feux-Forets-Espace p.71 | Un risque d'accident existe lors de la prise en tenaille des secours entre le front de feu et les foyers secondaires. |  | 0 |
| 144 | angle_panache_45_degrees | GDO-Feux-Forets-Espace p.73 | Si le panache est incliné à moins de 45°. |  | 2 |
| 145 | panache_etire_bouffees_noir | GDO-Feux-Forets-Espace p.73 | Si le panache de fumée s'étire avec des bouffées tirant vers le noir. |  | 1 |
| 146 | panache_inclin_gris_noir | GDO-Feux-Forets-Espace p.73 | Si le panache est incliné, gris tournant au noir de temps en temps, consistant et augmentant de volume à vue d'œil. |  | 1 |
| 147 | panache_vertical_gris_transparent | GDO-Feux-Forets-Espace p.73 | Si le panache de fumée est vertical, gris voire transparent. |  | 1 |
| 148 | feu_elliptique_wind_driven | GDO-Feux-Forets-Espace p.74 | Si le feu se développe en présence de vent et/ou de pente. |  | 1 |
| 149 | feu_isotropique_surface_plane | GDO-Feux-Forets-Espace p.74 | Si le feu se développe sans vent sur une surface plane. |  | 0 |
| 150 | inversion_thermique_confinement | GDO-Feux-Forets-Espace p.74 | Si un phénomène d'inversion thermique existe et qu'une zone de torréfaction se trouve au-dessous. |  | 1 |
| 151 | ege_front_acceleration | GDO-Feux-Forets-Espace p.79 | Lors d'un embrasement généralisé éclair, la vitesse du front de flamme accélère subitement entre 5 et 40 m/s et la température dépasse 1 500 °C. |  | 0 |
| 152 | ege_safety_principle | GDO-Feux-Forets-Espace p.79 | En l'absence d'enjeu majeur tel que la vie humaine ou des habitations directement menacées, il ne faut pas exposer les personnels au sol en première action. |  | 0 |
| 153 | ege_sensory_indicators | GDO-Feux-Forets-Espace p.79 | Les signes sensoriels d'un embrasement généralisé éclair incluent une vision trouble, une forte coloration orange, une sensation de compression d'air et des son |  | 0 |
| 154 | abandon_lance_alimentee | GDO-Feux-Forets-Espace p.83 | Ne jamais laisser une lance alimentée sans surveillance lors du retour vers le véhicule en cas de fuite. |  | 0 |
| 155 | cabine_point_recueil | GDO-Feux-Forets-Espace p.83 | La cabine du véhicule reste le lieu unique de regroupement pour la sécurisation du personnel. |  | 0 |
| 156 | montee_citerne_mouvement | GDO-Feux-Forets-Espace p.83 | Interdire strictement toute personne à bord de la citerne pendant l'attaque ou le déplacement du véhicule. |  | 0 |
| 157 | permanence_tuyaux_eau | GDO-Feux-Forets-Espace p.83 | Maintenir un débit d'eau continu et constant dans le réseau de tuyauterie. |  | 0 |
| 158 | progression_zones_brulees | GDO-Feux-Forets-Espace p.83 | Se déplacer uniquement dans des zones entièrement consumées lors d'incendies de récoltes ou de chaume. |  | 0 |
| 159 | connaissance_techniques_repli | GDO-Feux-Forets-Espace p.84 | La maîtrise parfaite des techniques de repli et d'autoprotection collective doit être validée lors de chaque prise de garde ou de groupe préventif. |  | 1 |
| 160 | fermeture_engin | GDO-Feux-Forets-Espace p.84 | Assurer la fermeture hermétique des vitres, portes et volets de ventilation du véhicule. |  | 0 |
| 161 | guidage_passages_difficiles | GDO-Feux-Forets-Espace p.84 | Assurer la direction et le pilotage des engins lors des traversées complexes ou des manœuvres collectives. |  | 0 |
| 162 | itineraire_repli_partage | GDO-Feux-Forets-Espace p.84 | Établir et communiquer un itinéraire ou une zone de repli spécifique pour les véhicules et le personnel. |  | 0 |
| 163 | niveau_eau_minimum | GDO-Feux-Forets-Espace p.84 | Conserver un volume d'eau minimal strictement suffisant pour protéger le véhicule et les occupants. |  | 1 |
| 164 | positionnement_engins_depart | GDO-Feux-Forets-Espace p.84 | Placer les véhicules dans la direction du départ telle qu'indiquée par le chef de groupe. |  | 0 |
| 165 | quitter_engin_exception | GDO-Feux-Forets-Espace p.84 | Quitter le véhicule uniquement sur ordre si l'analyse temporelle estime que l'extérieur devient thermiquement plus favorable que l'intérieur. |  | 0 |
| 166 | cos_reconditionnement_avant_engagement | GDO-Feux-Forets-Espace p.87 | Le Commandant Opérationnel (COS) doit prévoir une période de reconditionnement avant tout engagement. |  | 0 |
| 167 | cos_reconditionnement_avant_retour | GDO-Feux-Forets-Espace p.87 | Une période de reconditionnement est nécessaire après le désengagement d'un détachement et avant son transit retour. |  | 0 |
| 168 | eau_non_boitable | GDO-Feux-Forets-Espace p.87 | L'eau issue des citernes des engins ou des points d'eau d'incendie est interdite à la consommation. |  | 0 |
| 169 | hydratation_apport_minimal | GDO-Feux-Forets-Espace p.87 | L'apport d'eau potable doit être d'au moins 3,5 à 5 litres par jour. |  | 0 |
| 170 | hydratation_reglement | GDO-Feux-Forets-Espace p.87 | L'hydratation doit se faire par ingestion régulière d'eau avant l'apparition de la soif. |  | 0 |
| 171 | anticipate_long_day_fatigue | GDO-Feux-Forets-Espace p.88 | Une intervention prolongée avec un retard de relève peut causer de la fatigue physique et psychique. |  | 1 |
| 172 | cos_ensure_engagement_compatibility | GDO-Feux-Forets-Espace p.88 | Le COS doit veiller à ce que les durées d'engagement des personnels soient compatibles avec l'intensité des missions. |  | 0 |
| 173 | cos_proceed_with_relief | GDO-Feux-Forets-Espace p.88 | Le COS doit procéder à des relèves lorsqu'il le juge nécessaire. |  | 0 |
| 174 | limit_intense_effort | GDO-Feux-Forets-Espace p.88 | L'effort intense doit être limité dans le temps. |  | 0 |
| 175 | duree_mise_hors_tension_ouvrage | GDO-Feux-Forets-Espace p.89 | La mise hors tension de l'ouvrage doit durer de l'ordre de plusieurs dizaines de minutes. |  | 1 |
| 176 | safety_railway_electrical_arcs | GDO-Feux-Forets-Espace p.90 | Les interventions sur ou près du réseau ferré présentent des risques électriques et d'accident par heurt. |  | 0 |
| 177 | safety_railway_hydraulic_threshold | GDO-Feux-Forets-Espace p.90 | La mise en œuvre de dispositifs hydrauliques sous pression est interdite dans un périmètre de 3 mètres autour de la caténaire sans autorisation. |  | 0 |
| 178 | safety_railway_protection_criteria | GDO-Feux-Forets-Espace p.90 | Les demandes de protection doivent être appréhendées en relation avec les enjeux présents et la sécurité des intervenants. |  | 0 |
| 179 | safety_railway_traffic_control | GDO-Feux-Forets-Espace p.90 | Le Centre Opérationnel de Sécurité peut demander au COGC, via le CODIS, la marche prudente, l'arrêt ou la coupure d'urgence du courant. |  | 0 |
| 180 | ege_attaque_naissante_prioritaire | GDO-Feux-Forets-Espace p.92 | L'attaque massive des feux naissants est prioritaire en toutes circonstances. |  | 0 |
| 181 | ege_capacite_surdimensionnee | GDO-Feux-Forets-Espace p.92 | La capacité de réponse doit être significative et surdimensionnée lorsque les dangers d'éclosion et de propagation sont les plus grands. |  | 1 |
| 182 | ege_concentration_efforts | GDO-Feux-Forets-Espace p.92 | Privilégier une stratégie mobile, agressive et une concentration des efforts à un moment et un endroit donnés pour que l'action massive et combinée ait un impac |  | 0 |
| 183 | ege_confinement_exception | GDO-Feux-Forets-Espace p.92 | Le confinement doit rester la règle et l'évacuation ne devient exception que si le site menacé présente une vulnérabilité spécifique. |  | 0 |
| 184 | ege_indicateurs_meteo | GDO-Feux-Forets-Espace p.93 | Comprendre et interpréter les indicateurs météorologiques en les associant à l'activité opérationnelle et la vulnérabilité des enjeux. |  | 0 |
| 185 | groupe_fdf_commandement | GDO-Feux-Forets-Espace p.96 | Un chef de groupe FDF peut engager un groupe FDF supplémentaire ou attendre l'échelon supérieur. |  | 0 |
| 186 | uiff_commandement | GDO-Feux-Forets-Espace p.96 | Le chef d'unité d'intervention feux de forêts exerce un commandement unique sur l'UIFF. |  | 0 |
| 187 | uiff_composition | GDO-Feux-Forets-Espace p.96 | Une unité d'intervention feux de forêts doit être composée de deux CCF de classe M ou S. |  | 1 |
| 188 | recognition_continuity_principle | GDO-Feux-Forets-Espace p.101 | La reconnaissance doit être dynamique et continue tout au long du sinistre. |  | 0 |
| 189 | drone_authorization | GDO-Feux-Forets-Espace p.102 | L'emploi d'un drone nécessite l'autorisation concertée du chef de noria ou de la coordination aérienne. |  | 0 |
| 190 | drone_fallback | GDO-Feux-Forets-Espace p.102 | Si la liaison radio permanente n'est pas assurée, le drone doit être posé. |  | 0 |
| 191 | drone_notification | GDO-Feux-Forets-Espace p.102 | La présence de drones doit être signalée à l'AERO. |  | 0 |
| 192 | drone_notification_emiz | GDO-Feux-Forets-Espace p.102 | La présence d'un aéronef télépiloté doit être signalée à l'EMIZ en cas de demande d'aéronefs bombardiers d'eau nationaux en renfort. |  | 0 |
| 193 | drone_notification_rule | GDO-Feux-Forets-Espace p.102 | La présence d'un aéronef télépiloté doit être signalée au COS ou à l'AERO. |  | 0 |
| 194 | drone_radio_link | GDO-Feux-Forets-Espace p.102 | Le télépilote doit maintenir une liaison radio permanente avec le COS ou l'AERO. |  | 0 |
| 195 | drone_stateless_regulation | GDO-Feux-Forets-Espace p.102 | Lorsqu'un aéronef télépiloté évolue sans présence d'autres aéronefs, son emploi relève de la règlementation générale. |  | 1 |
| 196 | drone_with_departmental_regulation | GDO-Feux-Forets-Espace p.102 | En présence d'un aéronef départemental, le SIS doit fixer les règles de cohabitation et/ou de séparation temporelle ou géographique. |  | 1 |
| 197 | drone_with_state_regulation | GDO-Feux-Forets-Espace p.102 | En présence d'un aéronef d'État, il est impératif qu'il soit posé avant l'arrivée sur zone des moyens nationaux. |  | 1 |
| 198 | evacuation_authority | GDO-Feux-Forets-Espace p.102 | Les décisions d'évacuation sont la responsabilité exclusive du DOS sur proposition du CO. |  | 0 |
| 199 | evacuation_coordination | GDO-Feux-Forets-Espace p.102 | Un contact étroit doit être établi entre le COS et le COPG dès que possible. |  | 0 |
| 200 | evacuation_risk_factors | GDO-Feux-Forets-Espace p.102 | Les évacuations sont généralement interdites en raison des risques d'encombrement et d'exposition aux fumées. |  | 0 |
| 201 | evacuation_timing | GDO-Feux-Forets-Espace p.102 | Toute décision d'évacuation nécessite un minimum d'anticipation et de préparation. |  | 0 |
| 202 | imminent_danger_protocol | GDO-Feux-Forets-Espace p.102 | Le COS doit prendre immédiatement des mesures en cas de péril imminent. |  | 0 |
| 203 | phase_attack_coordination | GDO-Feux-Forets-Espace p.103 | Chaque échelon du commandement donne des ordres et les vérifie. |  | 0 |
| 204 | phase_attack_efficiency_safety | GDO-Feux-Forets-Espace p.103 | La phase d'attaque doit être menée de la manière la plus efficace et la plus rapide tout en gardant à l'esprit l'aspect sécuritaire. |  | 0 |
| 205 | phase_attack_objectives | GDO-Feux-Forets-Espace p.103 | Cette phase consiste à avoir une action directe sur l'évolution libre du feu. |  | 0 |
| 206 | phase_attack_agricultural_support | GDO-Feux-Forets-Espace p.104 | Dans le cas des feux de chaumes et/ou de récoltes, les secours peuvent être appuyés par les agriculteurs sur place. |  | 0 |
| 207 | phase_attack_fire_fixation_conditions | GDO-Feux-Forets-Espace p.104 | Les conditions à réunir pour fixer le feu sont : des moyens suffisants, des aménagements adaptés et un positionnement des moyens en lien avec la cinétique du fe |  | 0 |
| 208 | phase_attack_initial_potential | GDO-Feux-Forets-Espace p.104 | La phase initiale d'attaque peut se mener en utilisant l'intégralité du potentiel hydraulique et humain disponible. |  | 0 |
| 209 | phase_attack_mobility | GDO-Feux-Forets-Espace p.104 | Le dispositif déployé doit conserver une certaine mobilité et rapidité de déplacement. |  | 0 |
| 210 | eteindre_feu_method | GDO-Feux-Forets-Espace p.105 | Il faut éviter toute reprise de feu sous l'effet du vent en traitant minutieusement les points incandescents. |  | 0 |
| 211 | eteindre_feu_special_cases | GDO-Feux-Forets-Espace p.105 | Pour les feux de chaumes et de champs, l'étalement des ballots de paille enflammés peut être nécessaire. |  | 0 |
| 212 | fixer_feu_definition | GDO-Feux-Forets-Espace p.105 | L'action de fixer le feu est considérée comme accomplie lorsque la propagation du sinistre est arrêtée ou significativement réduite. |  | 1 |
| 213 | maitriser_feu_criteria | GDO-Feux-Forets-Espace p.105 | Le feu doit baisser d'intensité grâce à des moyens suffisants pour passer de la phase de fixation à la maîtrise. |  | 0 |
| 214 | maitriser_feu_special_cases | GDO-Feux-Forets-Espace p.105 | Les souches et fumerolles dans le brûlé doivent être traitées comme les points incandescents. |  | 0 |
| 215 | ataque_flanc_condition | GDO-Feux-Forets-Espace p.106 | Utiliser l'attaque de flanc comme manœuvre offensive principale. |  | 0 |
| 216 | maitriser_feu_aerial_support | GDO-Feux-Forets-Espace p.106 | Le recours à des moyens aériens munis de capteurs thermiques peut s'avérer utile. |  | 0 |
| 217 | maitriser_feu_redimensionnement | GDO-Feux-Forets-Espace p.106 | Toutes les surfaces ne peuvent pas être noyées ; il faut privilégier les zones susceptibles de générer une reprise de feu. |  | 0 |
| 218 | maitriser_feu_soil_warning | GDO-Feux-Forets-Espace p.106 | Une attention particulière doit être apportée au sol, notamment lorsqu'il est tourbeux. |  | 0 |
| 219 | ataque_front_condition | GDO-Feux-Forets-Espace p.107 | Le vent doit être nul à modéré pour réaliser une attaque de front. |  | 1 |
| 220 | ataque_perce_condition | GDO-Feux-Forets-Espace p.107 | Mettre en œuvre l'attaque par percée de flanc en cas de front de feu violent ou de difficulté d'accès. |  | 0 |
| 221 | rotation_engins | GDO-Feux-Forets-Espace p.107 | Prévoir la rotation des engins pour éviter toute rupture dans l'alimentation et/ou l'attaque. |  | 0 |
| 222 | ataque_front_violence | GDO-Feux-Forets-Espace p.108 | Le front de feu doit être peu violent pour envisager l'attaque de front. |  | 1 |
| 223 | defense_points_sensible_definition | GDO-Feux-Forets-Espace p.109 | Les points sensibles sont définis comme des sites stratégiques ayant des conséquences sur les personnes, les biens, les animaux ou la continuité de l'activité h |  | 0 |
| 224 | line_appui_positionnement_minimal | GDO-Feux-Forets-Espace p.110 | Le nombre minimal d'engins à positionner simultanément est de deux. |  | 1 |
| 225 | ege_urgence_physiologique | GDO-Feux-Forets-Espace p.115 | Effectuer une relève avant tout autre engagement. |  | 0 |
| 226 | cos_command_uniquete | GDO-Feux-Forets-Espace p.120 | Un seul commandant des opérations de secours coordonne et dirige les opérations à tout moment. |  | 0 |
| 227 | cos_engagement_proportionnel | GDO-Feux-Forets-Espace p.120 | L'engagement des moyens doit être proportionné aux enjeux et aux conditions opérationnelles. |  | 0 |
| 228 | cos_sicherheit_principe | GDO-Feux-Forets-Espace p.121 | La sécurité est un point d'attention permanent du COS. |  | 0 |
| 229 | cos_tactique_adaptation | GDO-Feux-Forets-Espace p.121 | La tactique du COS dépend du sinistre, du terrain, des conditions météorologiques et des moyens disponibles. |  | 0 |
| 230 | cos_posture_adaptation | GDO-Feux-Forets-Espace p.122 | Le COS doit adapter le dispositif opérationnel aux objectifs à atteindre. |  | 0 |
| 231 | cos_posture_analysis_situation | GDO-Feux-Forets-Espace p.122 | Le COS doit analyser la situation incluant le cadre général, le sinistre, la zone d'intervention et les conditions météorologiques. |  | 0 |
| 232 | cos_posture_anticipation | GDO-Feux-Forets-Espace p.122 | Le COS doit placer son raisonnement dans le cadre d'une anticipation suffisante. |  | 0 |
| 233 | cos_posture_contact_physical | GDO-Feux-Forets-Espace p.122 | La prise de contact entre le COS désigné et le COS en fonction doit être physique. |  | 0 |
| 234 | cos_posture_reconditionning | GDO-Feux-Forets-Espace p.123 | En cas d'échec de manœuvre, l'unité doit être reconditionnée rapidement. |  | 0 |
| 235 | cos_posture_tactics_elements | GDO-Feux-Forets-Espace p.123 | Les idées de manœuvre doivent tenir compte de la confrontation des éléments favorables et défavorables. |  | 0 |
| 236 | accord_chefs_norias | GDO-Feux-Forets-Espace p.127 | Un accord doit être obtenu entre les chefs de noria ou le pilote coordonnateur. |  | 0 |
| 237 | equipements_radio_compatibles | GDO-Feux-Forets-Espace p.127 | Les aéronefs doivent être équipés de matériel radio compatible et opérationnel. |  | 1 |
| 238 | formation_integration_dispositifs | GDO-Feux-Forets-Espace p.127 | Les pilotes doivent avoir effectué la formation relative à l'intégration des dispositifs aériens en feux de forêts. |  | 0 |
| 239 | radio_indicatifs_bombardiers | GDO-Feux-Forets-Espace p.127 | Les aéronefs bombardiers d'eau doivent utiliser l'indicatif radio MORANE. |  | 1 |
| 240 | radio_indicatifs_observeurs | GDO-Feux-Forets-Espace p.127 | Les aéronefs d'observation ou de coordination doivent utiliser l'indicatif radio HORUS. |  | 1 |
| 241 | veille_reseaux_radio | GDO-Feux-Forets-Espace p.127 | Une veille effective et permanente doit être assurée sur les réseaux radio utilisés. |  | 1 |
| 242 | volume_evolution_appareils | GDO-Feux-Forets-Espace p.127 | Le volume d'évolution des appareils doit être compatible avec l'emploi ou les largages en quinonce. |  | 1 |
| 243 | coord_air_condition_complex | GDO-Feux-Forets-Espace p.130 | Un coordonnateur aérien spécifique doit être engagé si le nombre d'appareils, la difficulté du chantier ou les types d'avions diffèrent, ou si une demande expli |  | 1 |
| 244 | coord_air_condition_simple | GDO-Feux-Forets-Espace p.130 | Lorsque l'opération est de nature simple, un coordonnateur aérien spécifique n'est pas requis. |  | 0 |
| 245 | coord_air_frequency_rule | GDO-Feux-Forets-Espace p.130 | Les fréquences opérationnelles doivent être indiquées par le COZ avant le début de la mission. |  | 0 |
| 246 | absence_autorites | GDO-Feux-Forets-Espace p.134 | En cas d'absence de ces dernières, le pilote prend l'opportunité tactique de l'exécution du largage après en avoir informé le CODIS concerné. |  | 1 |
| 247 | autorisation_largage | GDO-Feux-Forets-Espace p.134 | Une autorisation de largage est requise. |  | 1 |
| 248 | contact_sol_largage | GDO-Feux-Forets-Espace p.134 | Le nombre de largages effectués. |  | 1 |
| 249 | coz_refusal_criteria | GDO-Feux-Forets-Espace p.134 | Le COA ou le CB doivent refuser tout largage si les conditions sont jugées défavorables ou si la sécurité du personnel est insuffisante. |  | 0 |
| 250 | doute_largage | GDO-Feux-Forets-Espace p.134 | Dans le doute, le pilote diffère impérativement le largage. Le COS (ou l'AERO) en sera informé par le commandant de bord d'un avion isolé ou le chef de noria. |  | 1 |
| 251 | droit_repli_tactique | GDO-Feux-Forets-Espace p.134 | Si le commandant de bord juge que les demandes d'intervention ne sont pas conformes à la sécurité ou techniquement irréalisables. |  | 0 |
| 252 | interdiction_largage | GDO-Feux-Forets-Espace p.134 | Le nombre de largages effectués sans autorisation. |  | 1 |
| 253 | mesures_securite_sol | GDO-Feux-Forets-Espace p.134 | Les mesures appropriées relatives à la sécurité des personnes au sol. |  | 0 |
| 254 | priorite_liaisons | GDO-Feux-Forets-Espace p.134 | Les liaisons radio entre le COS (ou l'AERO) et les avions restant prioritaires. |  | 0 |
| 255 | sis_activation_criteria | GDO-Feux-Forets-Espace p.135 | Le SIS active ses pélicandromes si un circuit de guet armé couvre son département, si une intervention est demandée pour son département, ou si le contexte opér |  | 0 |
| 256 | heli_briefing_timing | GDO-Feux-Forets-Espace p.136 | Un hélicoptère doit intervenir impérativement au début ou à la fin de la journée. |  | 0 |
| 257 | heli_command_role | GDO-Feux-Forets-Espace p.136 | Un hélicoptère de commandement doit être déployé dès que le feu atteint une importance significative ou lorsque plusieurs types de moyens aériens sont présents. |  | 0 |
| 258 | heli_marking_priority | GDO-Feux-Forets-Espace p.137 | L'hélicoptère doit participer prioritairement à la constitution d'une ligne d'appui au retardant. |  | 0 |
| 259 | heli_parking_requirement | GDO-Feux-Forets-Espace p.137 | Les COS doivent prévoir une zone de poser située à proximité immédiate de leur PC opérationnel. |  | 0 |
| 260 | renforts_ad_hoc | GDO-Feux-Forets-Espace p.137 | Des détachements ad-hoc ou spécialisés tels que DIH, DIS, modules interfaces urbains ou feux tactiques peuvent être engagés pour s'adapter aux particularités du |  | 0 |
| 261 | renforts_logistiques | GDO-Feux-Forets-Espace p.137 | Les demandes de renforts extérieurs peuvent couvrir les moyens logistiques et de soutien mécaniques, d'hébergement et d'alimentation. |  | 0 |
| 262 | renfort_autonomie_heures | GDO-Feux-Forets-Espace p.138 | Les moyens extra-zonaux mobilisés doivent être logistiquement autonomes pendant les 48 premières heures. |  | 0 |
| 263 | renfort_minimal_jours | GDO-Feux-Forets-Espace p.138 | Les moyens extra-zonaux mobilisés pour les renforts terrestres doivent assurer un engagement minimal de 7 jours. |  | 0 |
| 264 | renforts_equipment_pii | GDO-Feux-Forets-Espace p.138 | Les sapeurs-pompiers concourant aux opérations de renfort doivent être dotés d'équipements de protection individuelle conformes aux exigences techniques. |  | 0 |
| 265 | renforts_formation_acquis | GDO-Feux-Forets-Espace p.138 | Les engagements de détachements prévisionnels visent le maintien des acquis par l'exécution de manœuvres et ne doivent pas servir à assurer des formations manqu |  | 0 |
| 266 | renforts_phase_accueil | GDO-Feux-Forets-Espace p.138 | Le déploiement des renforts doit tenir compte de la phase d'accueil et de préparation réalisée par le département bénéficiaire ainsi qu'une phase de repos préal |  | 0 |
| 267 | renforts_proximit_e | GDO-Feux-Forets-Espace p.138 | Les colonnes extra-zonales les plus éloignées de la zone à risque sont sollicitées pour des engagements préventifs, tandis que les plus proches sont préférentie |  | 0 |
| 268 | renforts_qualification_medical | GDO-Feux-Forets-Espace p.138 | Les sapeurs-pompiers concourant aux opérations de renfort doivent être médicalement aptes et titulaires des qualifications adaptées. |  | 1 |
| 269 | nfs_51_517_exclusion | GDO-Feux-Forets-Espace p.139 | Les camions-citerne ruraux sont exclus du domaine d'application de la norme NFS 51-517. |  | 0 |
| 270 | renfort_autonomie_logistique_heures | GDO-Feux-Forets-Espace p.139 | La cellule logistique doit assurer l'autonomie complète de la colonne sur une période minimum de 48 heures. |  | 0 |
| 271 | grp_218_communication | GDO-Feux-Forets-Espace p.140 | Le GRP 218 doit être veillé en permanence durant le trajet. |  | 0 |
| 272 | sis_antares_analogique | GDO-Feux-Forets-Espace p.140 | Si un groupe d'une colonne est fourni par un SIS uniquement équipé de moyens de transmissions numériques de type F ANTARES G. |  | 1 |
| 273 | renforts_engagement_conjoint | GDO-Feux-Forets-Espace p.141 | Dans les phases de lutte active, les renforts ne peuvent être engagés que conjointement avec les moyens locaux. |  | 0 |
| 274 | renforts_fatigue_accueil | GDO-Feux-Forets-Espace p.141 | Une période d'accueil et de reconditionnement est obligatoire si le chef de colonne juge que la fatigue du détachement empêche un engagement immédiat. |  | 0 |
| 275 | ege_disengagement_decision | GDO-Feux-Forets-Espace p.142 | Le département bénéficiaire remet à disposition de l'EMIZ dont il relève les détachements de renfort. |  | 0 |
| 276 | ege_giff_engagement | GDO-Feux-Forets-Espace p.142 | Un GIFF ne doit pas être dissocié lors de son engagement. |  | 0 |
| 277 | ege_personnel_transport | GDO-Feux-Forets-Espace p.142 | Le transport des personnels relevés et de la relève doit être adapté au contexte et à la disponibilité. |  | 0 |
| 278 | ege_reinforcement_coordination | GDO-Feux-Forets-Espace p.142 | Les moyens de renfort doivent être engagés conjointement avec les dispositifs départementaux. |  | 0 |
| 279 | ege_rest_threshold | GDO-Feux-Forets-Espace p.142 | Toute période d'activité supérieure ou égale à 16 heures doit être suivie d'une période de repos. |  | 0 |
| 280 | ege_vehicle_stationing | GDO-Feux-Forets-Espace p.142 | Si des renforts sont engagés depuis des zones éloignées, l'option de maintenir les rames de véhicules sur des sites de stationnement identifiés doit être étudié |  | 0 |
| 281 | ege_weather_dissemination | GDO-Feux-Forets-Espace p.142 | Les indices de danger météo du jour doivent être diffusés. |  | 0 |
| 282 | renforts_reconstitution_heure | GDO-Feux-Forets-Espace p.142 | La colonne doit être reconstituée dans son intégralité en moins d'une heure pour être engagée dans un autre département. |  | 1 |
| 283 | renforts_soutien_medical | GDO-Feux-Forets-Espace p.142 | Les éléments de soutien médical restent a priori en contact avec leur colonne. |  | 0 |
| 284 | megafeux_complexity_factors | GDO-Feux-Forets-Espace p.146 | La réponse aux méga-feux doit intégrer la complexité, l'agilité et la surprise. |  | 0 |
| 285 | megafeux_consequences_domains | GDO-Feux-Forets-Espace p.146 | La réponse aux méga-feux doit passer de la seule lutte contre le feu à la gestion de la lutte contre les conséquences directes et indirectes du feu. |  | 0 |
| 286 | megafeux_f_naufrag_g | GDO-Feux-Forets-Espace p.146 | La réponse aux méga-feux doit intégrer la prise en compte de F naufragés du feu G. |  | 0 |
| 287 | egm_feu_mega_paradigme | GDO-Feux-Forets-Espace p.149 | Le traitement des méga-feux engendre un changement de paradigme dans l'école française de la lutte contre les feux. |  | 0 |
| 288 | indicateur_percentage_maaitrise | GDO-Feux-Forets-Espace p.149 | L'indicateur de pourcentage de maîtrise doit être affiché en complément du code couleur. |  | 0 |
| 289 | visualisation_contour_feu | GDO-Feux-Forets-Espace p.149 | La représentation visuelle du sinistre doit identifier clairement les lisières actives et celles maîtrisées. |  | 0 |
| 290 | ifm_selection_criteria | GDO-Feux-Forets-Espace p.163 | Sélectionner l'indice IFM F pour les prévisions en zone sud-ouest. |  | 0 |
| 291 | nep_seasonal_usage | GDO-Feux-Forets-Espace p.164 | L'indice NEP sert à évaluer le danger en situation hivernale et printanière. |  | 0 |
| 292 | vpso_calculation_method | GDO-Feux-Forets-Espace p.164 | Calculer la vitesse de propagation sud-ouest (VPSO) en utilisant la méthode canadienne PCI. |  | 0 |
| 293 | cos_bulletin_usage | GDO-Feux-Forets-Espace p.165 | Le bulletin Feu en cours décrit les conditions météorologiques à pas horaires pour les 12 prochaines heures. |  | 0 |
| 294 | prometheus_model_input | GDO-Feux-Forets-Espace p.166 | Le modèle Prométhéus doit être renseigné avec la planimétrie et les cartes de combustibles. |  | 0 |
| 295 | tapis_feu_temp_gaz | GDO-Feux-Forets-Espace p.171 | Les éléments combustibles issus de la distillation ne se mélangent pas avec l'air ambiant lorsque la température dépasse 1000 °C. |  | 0 |
| 296 | dih_meteorological_conditions | GTO-Lutte-Feux-Forets- p.25 | La mission du détachement d'intervention héliporté doit être différée en cas de conditions météorologiques défavorables ou d'une propagation trop violente. |  | 1 |
| 297 | dir_capacity_linear | GTO-Lutte-Feux-Forets- p.28 | Le détachement d'intervention retardant peut poser un linéaire de 1 km sur 6 mètres de large. |  | 0 |
| 298 | dir_operational_continuity | GTO-Lutte-Feux-Forets- p.28 | La pose de ligne de retardant peut être effectuée de jour comme de nuit. |  | 0 |
| 299 | j_lance_1000k_screen_dimensions | GTO-Lutte-Feux-Forets- p.30 | Une lance queue de paon alimentée par un tuyau souple DN 70 et débitant 1000 litres par minute crée un écran d'environ 10 mètres de hauteur et 30 mètres de larg |  | 0 |
| 300 | j_lance_500k_debit_max | GTO-Lutte-Feux-Forets- p.30 | Le débit maximal d'une lance J lance 500 K alimentée par un tuyau souple DN 45 est de 500 litres par minute. |  | 0 |
| 301 | j_lance_500k_screen_dimensions | GTO-Lutte-Feux-Forets- p.30 | Une lance queue de paon 500 l/min avec un tuyau souple DN 45 crée un écran d'environ 7 mètres de hauteur et 25 mètres de largeur. |  | 0 |
| 302 | p13_cooking_equipment_prohibition | GTO-Lutte-Feux-Forets- p.33 | Le réchaud à gaz est interdit. |  | 1 |
| 303 | p13_personal_hygiene_items | GTO-Lutte-Feux-Forets- p.33 | Chacun doit pouvoir disposer d'un duvet, de linge de rechange, d'accessoires de toilette, de papier toilette, de mouchoirs en papier, d'une source lumineuse ave |  | 0 |
| 304 | p13_personnel_duration_limit | GTO-Lutte-Feux-Forets- p.33 | Le personnel peut rester plus de 24 heures sur le terrain. |  | 0 |
| 305 | p13_preventive_night_extension | GTO-Lutte-Feux-Forets- p.33 | Les dispositifs préventifs peuvent être prolongés de nuit. |  | 0 |
| 306 | pfi_clothing_materials | GTO-Lutte-Feux-Forets- p.37 | Les sous-vêtements doivent être en coton avec des lacets serrés et les pieds bien calés. |  | 0 |
| 307 | pfi_cos_adaptation | GTO-Lutte-Feux-Forets- p.37 | Le COS et le personnel d'encadrement peuvent compléter ou adapter les mesures de sécurité générales. |  | 0 |
| 308 | pfi_difficulty_reporting | GTO-Lutte-Feux-Forets- p.37 | En cas de difficulté ou de problème, rendre compte immédiatement à l'échelon hiérarchique supérieur. |  | 0 |
| 309 | pfi_energy_intake | GTO-Lutte-Feux-Forets- p.37 | L'alimentation doit être équilibrée avec des repas quotidiens et un apport de sucre rapide. |  | 0 |
| 310 | pfi_equipment_compliance | GTO-Lutte-Feux-Forets- p.37 | Tous les intervenants doivent porter les équipements de protection individuelle définis par le chef de détachement. |  | 0 |
| 311 | pfi_hand_hygiene | GTO-Lutte-Feux-Forets- p.37 | Les personnels doivent se laver les mains avant chaque repas. |  | 0 |
| 312 | pfi_hydration_prevention | GTO-Lutte-Feux-Forets- p.37 | Les personnels doivent boire avant d'avoir soif. |  | 0 |
| 313 | pfi_hygiene_frequency | GTO-Lutte-Feux-Forets- p.37 | Une toilette même succincte doit être effectuée pour éviter les irritations. |  | 0 |
| 314 | pfi_recovery_periods | GTO-Lutte-Feux-Forets- p.37 | Il faut mettre à profit les périodes de récupération. |  | 0 |
| 315 | pfi_vehicle_windows | GTO-Lutte-Feux-Forets- p.37 | Les occupants des véhicules doivent fermer les vitres et les portières. |  | 0 |
| 316 | pfi_water_consumption | GTO-Lutte-Feux-Forets- p.37 | L'eau de la citerne du véhicule ne doit jamais être utilisée sur des plaies ni buue. |  | 1 |
| 317 | constant_radio_contact | GTO-Lutte-Feux-Forets- p.42 | Maintenir un contact radio constant entre tous les échelons hiérarchiques. |  | 0 |
| 318 | emergency_vehicle_route | GTO-Lutte-Feux-Forets- p.42 | Définir un itinéraire de secours en cas de fuite du véhicule. |  | 0 |
| 319 | marking_with_lances | GTO-Lutte-Feux-Forets- p.42 | Jalonner le long de l'établissement avec des lances de 20/7 et des tuyaux de 20 mètres. |  | 0 |
| 320 | pyro_resistance_zone_priority | GTO-Lutte-Feux-Forets- p.42 | Privilégier la zone brûlée pour l'établissement ou la lutte. |  | 0 |
| 321 | vehicle_cabin_survival | GTO-Lutte-Feux-Forets- p.42 | La cabine du véhicule est l'unique espace de survie face à un événement brutal. |  | 0 |
| 322 | autonomie_lance_queue_paon | GTO-Lutte-Feux-Forets- p.53 | Une lance queue de paon DN 45 offre une autonomie de 6 minutes avec une citerne à moitié remplie. |  | 0 |
| 323 | groupe_moyens_hydrauliques | GTO-Lutte-Feux-Forets- p.53 | Le groupe dispose du temps nécessaire pour déployer des moyens hydrauliques tels que canons ou lances. |  | 0 |
| 324 | placement_engins_sens_depart | GTO-Lutte-Feux-Forets- p.53 | Le déplacement des engins doit se faire entre 50 et 300 mètres. |  | 0 |
| 325 | signalement_position_groupe | GTO-Lutte-Feux-Forets- p.54 | Il faut signaler la position du groupe. |  | 0 |
| 326 | giff_passive_defense_safety_request | GTO-Lutte-Feux-Forets- p.55 | Le chef de groupe doit signaler la position du groupe. |  | 0 |
| 327 | giff_passive_defense_trigger | GTO-Lutte-Feux-Forets- p.55 | Lorsque la virulence du feu et la fulgurance de son avancée surprennent le GIFF et empêchent toute manœuvre. |  | 1 |
| 328 | safety_drop_authority | GTO-Lutte-Feux-Forets- p.56 | Le commandant des opérations (COS), quelle que soit sa hiérarchie, peut autoriser ou annuler un largage de sécurité. |  | 0 |
| 329 | safety_drop_authorization | GTO-Lutte-Feux-Forets- p.56 | Le largage de sécurité nécessite un accord préalable du COS ou de l'AERO. |  | 0 |
| 330 | safety_drop_guidance | GTO-Lutte-Feux-Forets- p.56 | Le pilote ou le commandant de bord doit être guidé par l'appelant. |  | 0 |
| 331 | safety_drop_height | GTO-Lutte-Feux-Forets- p.56 | Le largage de sécurité doit être effectué à une hauteur suffisante. |  | 1 |
| 332 | safety_drop_marking | GTO-Lutte-Feux-Forets- p.56 | Le largage de sécurité doit bénéficier d'un marquage par hélicoptère. |  | 0 |
| 333 | safety_drop_nature | GTO-Lutte-Feux-Forets- p.56 | Le largage de sécurité n'est jamais considéré comme un G appui aérien lourd (GAL). |  | 0 |
| 334 | safety_drop_target | GTO-Lutte-Feux-Forets- p.56 | L'identification et le repérage du véhicule ou du groupe constituent la principale difficulté opérationnelle. |  | 0 |
| 335 | manoeuvre_direction_eau | GTO-Lutte-Feux-Forets- p.57 | Toutes les manœuvres de tuyauterie doivent être exécutées dans la direction allant du point d'eau vers le point d'attaque. |  | 1 |
| 336 | p60_claye_portage_optionnelle | GTO-Lutte-Feux-Forets- p.60 | Lorsque la claie de portage de 25 mm ne possède pas le tuyau de 45 mm optionnel. |  | 0 |
| 337 | route_max_speed_60 | GTO-Lutte-Feux-Forets- p.69 | La vitesse maximale sur route est de 60 km/h. |  | 0 |
| 338 | urban_max_speed_50 | GTO-Lutte-Feux-Forets- p.69 | La vitesse maximale en agglomération est de 50 km/h. |  | 0 |
| 339 | retournement_laisser_passage | GTO-Lutte-Feux-Forets- p.70 | Le chef de détachement et les chefs d'agrès doivent laisser le passage sur la piste. |  | 0 |
| 340 | retournement_synchronisation_marche_arriere | GTO-Lutte-Feux-Forets- p.70 | Les marches arrière des véhicules lors du retournement doivent être synchronisées entre les chefs d'agrès et les conducteurs. |  | 0 |
| 341 | retournement_adaptation_urgence | GTO-Lutte-Feux-Forets- p.71 | Le chef de détachement adapte la manœuvre de retournement en cas d'urgence. |  | 0 |
| 342 | evolution_devers_limite_ccf | GTO-Lutte-Feux-Forets- p.72 | Le dévers d'un terrain accidenté ne doit pas dépasser 30 % pour être franchi par un CCF. |  | 0 |
| 343 | evolution_obstacle_reconnaissance | GTO-Lutte-Feux-Forets- p.72 | Si le contournement d'un obstacle est impossible, une reconnaissance est obligatoire avant son franchissement. |  | 0 |
| 344 | evolution_pente_limite_ccf | GTO-Lutte-Feux-Forets- p.72 | La pente d'un terrain accidenté ne doit pas dépasser 50 % pour être franchie par un CCF. |  | 0 |
| 345 | evolution_pneumatique_degradation | GTO-Lutte-Feux-Forets- p.72 | Une exposition prolongée à la chaleur, même d'intensité modérée, diminue de façon irréversible les propriétés mécaniques du pneumatique. |  | 0 |
| 346 | ccf_stop_attack_commander_tasks | GTO-Lutte-Feux-Forets- p.76 | Le chef de l'UIFF doit reconnaître la zone d'action, déterminer le point d'attaque, l'emplacement des CCF, veiller à la permanence de l'eau et assurer la liaiso |  | 0 |
| 347 | ccf_stop_attack_conditions | GTO-Lutte-Feux-Forets- p.76 | L'établissement est possible lorsque la pénétration des véhicules dans le massif forestier est impossible. |  | 1 |
| 348 | ccf_stop_attack_configuration | GTO-Lutte-Feux-Forets- p.76 | L'attaque doit être menée sur feu non violent. |  | 0 |
| 349 | ccf_stop_attack_types | GTO-Lutte-Feux-Forets- p.76 | Les types d'établissements possibles sont : l'établissement de la LDT, CCF à l'arrêt ; l'établissement de 1 lance 150/500 à 120 m ou 2 lances 150/500 à 60 m ; l |  | 0 |
| 350 | ccf_stop_attack_unit_composition | GTO-Lutte-Feux-Forets- p.76 | La mise en œuvre se fait sur la base d'une unité d'intervention feu de forêt composée de 1 VLHR, 2 CCF et 5 personnels. |  | 0 |
| 351 | ccf_citerne_vide_demontage | GTO-Lutte-Feux-Forets- p.77 | La citerne doit être complètement vide pour procéder au démontage. |  | 1 |
| 352 | ccf_citerne_vide_demontage_recommandation | GTO-Lutte-Feux-Forets- p.78 | La citerne doit être complètement vide pour procéder au démontage. |  | 1 |
| 353 | ufen_engagement_options | GTO-Lutte-Feux-Forets- p.79 | Le chef de l'UFEN peut engager l'ensemble des personnels ou établir un CCF isolé en complément d'une manœuvre pédestre. |  | 0 |
| 354 | ufen_equipment_distribution | GTO-Lutte-Feux-Forets- p.79 | La répartition des seaux pompes, battes à feu, outils de pionnier, râteaux Rich et matériel de forestage doit être faite de manière judicieuse selon la nature d |  | 0 |
| 355 | ufen_extinction_equipment | GTO-Lutte-Feux-Forets- p.79 | L'extinction pédestre utilisant des battes à feu, seaux pompes et outils de forestage peut être réalisée par tout ou partie du personnel. |  | 0 |
| 356 | ufen_front_limit | GTO-Lutte-Feux-Forets- p.79 | La capacité d'une unité complète à traiter un front de feu est limitée à 100 mètres. |  | 0 |
| 357 | ufen_layon_support | GTO-Lutte-Feux-Forets- p.79 | Les opérations d'extinction peuvent utiliser le terrain et les pentes existants comme appui. |  | 0 |
| 358 | ufen_layon_technique | GTO-Lutte-Feux-Forets- p.79 | Il est recommandé d'exécuter un layon d'appui en aval du feu pour l'extinguire lorsque le feu atteint ce dernier. |  | 0 |
| 359 | ufen_visual_contact | GTO-Lutte-Feux-Forets- p.79 | Le chef de l'UFEN doit maintenir un contact visuel constant sur les deux engins de l'unité. |  | 0 |
| 360 | manoeuvre_organisation_1_lance | GTO-Lutte-Feux-Forets- p.80 | Un établissement de manœuvre offensive peut comporter 1 lance 500 ou 2 lances 150. |  | 0 |
| 361 | manoeuvre_organisation_2_lances | GTO-Lutte-Feux-Forets- p.80 | Un établissement de manœuvre offensive peut comporter jusqu'à 2 lances 500. |  | 0 |
| 362 | manoeuvre_organisation_grande_longueur | GTO-Lutte-Feux-Forets- p.80 | Un établissement de manœuvre offensive peut être une configuration de grande longueur supérieure à 440 mètres. |  | 0 |
| 363 | giff_2_lances_500_distance_threshold | GTO-Lutte-Feux-Forets- p.81 | Si la distance entre les deux lances dépasse 120 mètres. |  | 1 |
| 364 | eg_pipe_break_protection | GTO-Lutte-Feux-Forets- p.84 | La division feux de forêts à clapet maintient en eau l'établissement sur les pentes positives en cas de rupture accidentelle de tuyaux. |  | 0 |
| 365 | eg_pump_engine_selection | GTO-Lutte-Feux-Forets- p.84 | Les deux engins possédant le meilleur indice de pompe, de la série G H, doivent être utilisés pour refouler dans l'établissement. |  | 0 |
| 366 | eg_pipe_first_length | GTO-Lutte-Feux-Forets- p.85 | Les personnels doivent établir les premiers 120 mètres de tuyaux de diamètre 45 mm. |  | 0 |
| 367 | lga_ldt_cote_oppose | GTO-Lutte-Feux-Forets- p.89 | Les engins doivent établir des lignes d'appui statiques (LDT) du côté opposé au front de flammes. |  | 0 |
| 368 | lga_max_tuyaux_cos | GTO-Lutte-Feux-Forets- p.89 | Le nombre maximum de tuyaux est déterminé par le COS ou son représentant. |  | 1 |
| 369 | lga_min_lance_500 | GTO-Lutte-Feux-Forets- p.89 | Chaque CCF doit établir une lance de 500 mètres au minimum. |  | 0 |
| 370 | lga_prefer_canon | GTO-Lutte-Feux-Forets- p.89 | Si les engins sont équipés de canons, privilégier leur emploi. |  | 0 |
| 371 | lga_situation_feu | GTO-Lutte-Feux-Forets- p.89 | Les chefs de secteur, chef de GIFF et chefs d'agrès doivent rester attentifs aux sautes de feu compromettant la sécurité. |  | 0 |
| 372 | lga_stationnement_loin_vegetation | GTO-Lutte-Feux-Forets- p.89 | Il faut favoriser le stationnement des engins au plus loin de la végétation. |  | 0 |
| 373 | lga_zone_securite | GTO-Lutte-Feux-Forets- p.89 | Il doit être laissé une zone de sécurité entre les engins et le front de feu. |  | 0 |
| 374 | attack_offensive_flank | GTO-Lutte-Feux-Forets- p.95 | Préférez la manœuvre offensive par percée de flanc en utilisant la zone arrière. |  | 0 |
| 375 | attack_penetration_burned | GTO-Lutte-Feux-Forets- p.95 | Pénétrez par la zone déjà brûlée en remontant dans les parties brûlées. |  | 0 |
| 376 | attack_rear_diffuse | GTO-Lutte-Feux-Forets- p.95 | Procédez à l'attaque du front de feu par l'arrière avec des lances en jet diffusé. |  | 0 |
| 377 | avoid_drainage_falls | GTO-Lutte-Feux-Forets- p.95 | Attention aux fossés de drainage pour éviter le risque de renversement. |  | 1 |
| 378 | equipment_ldt_ldv | GTO-Lutte-Feux-Forets- p.95 | Utilisez préférentiellement la LDT quand la puissance du feu ne nécessite pas la LDV. |  | 0 |
| 379 | launcher_safety_distance | GTO-Lutte-Feux-Forets- p.95 | Si le porte-lance ne marche pas à côté de l'engin, il doit impérativement être longé sur le CCF. |  | 0 |
| 380 | progressive_engagement | GTO-Lutte-Feux-Forets- p.95 | Engagez les engins progressivement. |  | 0 |
| 381 | use_artificial_breaches | GTO-Lutte-Feux-Forets- p.95 | S'appuyez sur des pare-feu artificiels comme les routes, labours ou la part de feu créée par les engins. |  | 0 |
| 382 | water_conservation | GTO-Lutte-Feux-Forets- p.95 | Économisez l'eau et privilégiez la rapidité et la mobilité. |  | 0 |
| 383 | chaume_technique_ldt | GTO-Lutte-Feux-Forets- p.96 | Compte tenu de la puissance réduite des feux de chaumes, l'emploi de la LDT en marche sera systématique. |  | 0 |
| 384 | miscanthus_limitation_action | GTO-Lutte-Feux-Forets- p.96 | En l'absence de moyens suffisants et compte tenu du caractère localisé de la culture Miscanthus, on limitera l'action des moyens de lutte. |  | 1 |
| 385 | miscanthus_risque_calorique | GTO-Lutte-Feux-Forets- p.96 | Le Miscanthus possède un potentiel calorifique comparable à celui d'une garrigue haute. |  | 0 |
| 386 | vigne_olive_truffiere_pourcentage_combustibilite | GTO-Lutte-Feux-Forets- p.96 | Dans les vignes enherbées, oliveraies et truffières, le plus souvent seule la strate herbacée participe à la combustion. |  | 1 |
| 387 | chaume_1er_ccf_vide | GTO-Lutte-Feux-Forets- p.97 | Lorsque le premier CCF est vide, le suivant prend la relève. |  | 0 |
| 388 | chaume_front_ascendant | GTO-Lutte-Feux-Forets- p.97 | Ne jamais attaquer un front de feu ascendant en position haute. |  | 2 |
| 389 | chaume_porte_lance_cabine | GTO-Lutte-Feux-Forets- p.97 | Le porte-lance remonte obligatoirement dans la cabine de l'engin. |  | 0 |
| 390 | chaume_vitesse_propagation | GTO-Lutte-Feux-Forets- p.97 | Compte tenu de la vitesse de propagation de ce type de feu, les engins doivent être engagés au fur et à mesure de leur arrivée. |  | 0 |
| 391 | tactique_feu_definition | GTO-Lutte-Feux-Forets- p.103 | Le feu tactique vise à stopper la propagation d'un incendie sur une lisière en lui privant de combustible. |  | 0 |
| 392 | tactique_autorisation_cos | GTO-Lutte-Feux-Forets- p.104 | Une autorisation obligatoire du COS est requise pour l'exécution d'un feu tactique. |  | 1 |
| 393 | tactique_efficacite_front | GTO-Lutte-Feux-Forets- p.104 | La zone brûlée par le feu tactique doit être suffisamment efficace pour ne pas être franchie par le front de feu initial. |  | 0 |
| 394 | tactique_information_aero | GTO-Lutte-Feux-Forets- p.104 | L'information du feu tactique autorisé doit être communiquée aux chefs de secteurs et à l'officier Aéro. |  | 0 |
| 395 | tactique_personnel_forme | GTO-Lutte-Feux-Forets- p.104 | L'emploi d'un personnel formé est obligatoire, avec a minima un cadre feux tactiques. |  | 1 |
| 396 | cos_adjoint_role | Guide-emploi-moyens-ae p.6 | Le COS peut être assisté par un adjoint. |  | 0 |
| 397 | cos_decision_execution | Guide-emploi-moyens-ae p.6 | Les acteurs doivent exécuter les décisions arrêtées par l'autorité opérationnelle. |  | 0 |
| 398 | attaque_stades_etreindre | Guide-emploi-moyens-ae p.7 | La phase Éteindre vise à supprimer tout point incandescent. |  | 0 |
| 399 | attaque_stades_maetriser | Guide-emploi-moyens-ae p.7 | La phase Maîtriser vise à circonscrire le feu par un dispositif continu. |  | 0 |
| 400 | confinement_prevalence_evacuation_exception | Guide-emploi-moyens-ae p.7 | La priorité absolue est le confinement de la population. |  | 0 |
| 401 | etreindre_criterium_absence_incandescence | Guide-emploi-moyens-ae p.7 | Le feu est considéré comme éteint lorsqu'aucun point incandescent ne peut plus être décelé sur les lisières. |  | 1 |
| 402 | fixer_criterium_arret_propagation | Guide-emploi-moyens-ae p.7 | La phase Fixer est considérée comme terminée lorsque la propagation du sinistre s'arrête. |  | 1 |
| 403 | maetriser_criterium_absence_flamme | Guide-emploi-moyens-ae p.7 | La phase Maîtriser est terminée lorsqu'aucune flamme ne subsiste sur les lisières. |  | 1 |
| 404 | surveillance_objectif_prevention_reprise | Guide-emploi-moyens-ae p.7 | La surveillance a pour objectif principal la prévention de toute reprise de feu. |  | 0 |
| 405 | alerte_positions_avions | Guide-emploi-moyens-ae p.15 | Les équipages d'avions peuvent être placés en alerte selon trois positions définies par des délais de décollage spécifiques. |  | 1 |
| 406 | disponibilite_avions_etat_hiver | Guide-emploi-moyens-ae p.15 | En dehors de la saison estivale, une disponibilité minimale de 4 avions amphibies et 4 S2F est exigible. |  | 0 |
| 407 | disponibilite_avions_etete | Guide-emploi-moyens-ae p.15 | Pendant la saison estivale, l'objectif opérationnel est une disponibilité totale des moyens aériens. |  | 0 |
| 408 | helicopter_alert_hours | Guide-emploi-moyens-ae p.15 | Assurer une permanence minimale d'un équipage sur les bases d'hélicoptères entre 09 h et le coucher du soleil. |  | 0 |
| 409 | ceiling_limit | Guide-emploi-moyens-ae p.20 | L'interdiction d'intervention s'applique lorsque le plafond nuageux est inférieur ou égal à 220 mètres. |  | 0 |
| 410 | dropping_limit_frequency | Guide-emploi-moyens-ae p.20 | Le nombre de largages ne doit pas dépasser 60 par équipage et par jour. |  | 0 |
| 411 | dropping_limit_sun | Guide-emploi-moyens-ae p.20 | Les largages sont interdits entre le coucher du soleil et le lever du soleil. |  | 1 |
| 412 | canadair_runway_length | Guide-emploi-moyens-ae p.21 | La longueur de la piste nécessaire pour le décollage et l'atterrissage est de 1 400 mètres. |  | 0 |
| 413 | canadair_runway_resistance | Guide-emploi-moyens-ae p.21 | La résistance de la piste doit être d'au moins 9 TRSI ou 18 LCN. |  | 0 |
| 414 | canadair_water_length | Guide-emploi-moyens-ae p.21 | Le plan d'eau doit mesurer au moins 2 000 mètres de longueur, 100 mètres de largeur et 2 mètres de profondeur. |  | 0 |
| 415 | canadair_water_type | Guide-emploi-moyens-ae p.21 | Le rinçage complet du moteur et du fuselage nécessite 50 litres d'eau. |  | 0 |
| 416 | facteur_charge_limite | Guide-emploi-moyens-ae p.24 | Le facteur de charge ne doit pas dépasser 3,17 G en vol lisse ni 2 G avec les volets sortis. |  | 0 |
| 417 | plafond_nuageux_limite | Guide-emploi-moyens-ae p.24 | L'intervention aérienne est interdite lorsque le plafond nuageux sur la zone est inférieur à 220 mètres. |  | 0 |
| 418 | seuil_app_eau | Guide-emploi-moyens-ae p.29 | Le taux d'application de référence pour l'eau seule est de 1,6 litre par mètre carré. |  | 0 |
| 419 | seuil_app_retardant | Guide-emploi-moyens-ae p.29 | Le taux d'application de référence pour une solution retardante est de 0,8 litre par mètre carré. |  | 0 |
| 420 | volume_largage | Guide-emploi-moyens-ae p.29 | Le volume total à larguer est de 2 800 litres. |  | 0 |
| 421 | dropping_limit_frequency_2 | Guide-emploi-moyens-ae p.30 | Le nombre de largages ne doit pas dépasser 60 par équipage et par jour. |  | 0 |
| 422 | dropping_limit_sun_2 | Guide-emploi-moyens-ae p.30 | Les largages sont interdits entre le coucher et le lever du soleil. |  | 1 |
| 423 | structural_limit_rest | Guide-emploi-moyens-ae p.30 | L'avion ne doit pas se poser avec sa charge complète sans avoir préalablement délesté une soute. |  | 0 |
| 424 | rendement_eau_seule | Guide-emploi-moyens-ae p.33 | Le rendement de référence pour l'utilisation d'eau seule est un taux d'application de 1,6 litre par mètre carré. |  | 0 |
| 425 | volume_largage_total | Guide-emploi-moyens-ae p.33 | Le volume total de charge larguée par opération est de 4 900 litres. |  | 0 |
| 426 | rendement_eau_seul | Guide-emploi-moyens-ae p.37 | Le taux d'application de référence pour l'eau seule est de 1,6 litre par mètre carré. |  | 0 |
| 427 | rendement_retardant | Guide-emploi-moyens-ae p.37 | Le taux d'application de référence pour une solution retardante est de 0,8 litre par mètre carré. |  | 0 |
| 428 | capacite_emport_externe | Guide-emploi-moyens-ae p.38 | La charge maximum à l'élingue externe est de 750 kg. |  | 0 |
| 429 | capacite_emport_personnel | Guide-emploi-moyens-ae p.38 | La capacité d'emport interne en personnel se situe entre 3 et 5 personnes. |  | 0 |
| 430 | capacite_emport_treuil | Guide-emploi-moyens-ae p.38 | La capacité d'emport par treuil se situe entre 135 et 175 kg. |  | 0 |
| 431 | alo_u3_restoration_time | Guide-emploi-moyens-ae p.39 | Le temps de restauration est de 1 heure si le repas a été pris sur le terrain, ou de 1 heure 30 minutes sinon. |  | 0 |
| 432 | restauration_temps_repas | Guide-emploi-moyens-ae p.41 | Le temps de restauration est de 1 heure si le repas a été pris sur le terrain, sinon il est de 1 heure 30. |  | 0 |
| 433 | capacite_emport_personnel_2 | Guide-emploi-moyens-ae p.42 | La capacité d'emport interne en personnel est de 3 passagers supplémentaires par rapport à l'équipage. |  | 0 |
| 434 | maintenance_periode | Guide-emploi-moyens-ae p.43 | Une visite périodique de maintenance est obligatoire toutes les 25 heures de vol. |  | 0 |
| 435 | capacite_emport_exterieur | Guide-emploi-moyens-ae p.44 | La charge maximum à l'élingue pour le transport externe est de 2 500 kg. |  | 0 |
| 436 | capacite_emport_personnel_3 | Guide-emploi-moyens-ae p.44 | La capacité d'emport interne en personnel varie de 10 à 16 passagers selon la mission, en plus des membres d'équipage. |  | 0 |
| 437 | restauration_temps | Guide-emploi-moyens-ae p.45 | Le temps de restauration est de 1 heure si le repas a été pris sur le terrain, ou de 1 heure 30 minutes dans les autres cas. |  | 0 |
| 438 | eau_crew_min | Guide-emploi-moyens-ae p.46 | L'équipage du dispositif d'assistance plan d'eau doit être composé d'au moins deux personnes. |  | 1 |
| 439 | eau_ecopage_direction | Guide-emploi-moyens-ae p.46 | L'écopage sur un plan d'eau doit être effectué de préférence face au vent. |  | 0 |
| 440 | eau_equipment_min | Guide-emploi-moyens-ae p.46 | Le dispositif d'assistance plan d'eau doit être constitué d'une embarcation avec un moteur d'au moins 40 CV et un cordage d'au moins 50 mètres. |  | 0 |
| 441 | eau_longueur_minimale | Guide-emploi-moyens-ae p.46 | La longueur minimale de la zone à contrôler sur un plan d'eau est de 2 000 mètres. |  | 0 |
| 442 | eau_non_repertoriee_distance_surete | Guide-emploi-moyens-ae p.46 | Les navires, engins, baigneurs et plongeurs doivent se maintenir à une distance minimale de 500 mètres de l'axe de passage. |  | 0 |
| 443 | eau_non_repertoriee_procedure | Guide-emploi-moyens-ae p.46 | Sur un plan d'eau non répertorié, aucun préavis ne peut être donné. |  | 0 |
| 444 | eau_non_repertoriee_zone_libre | Guide-emploi-moyens-ae p.46 | La zone dégagée doit rester libre pendant une durée d'une heure. |  | 0 |
| 445 | eau_profondeur_minimale | Guide-emploi-moyens-ae p.46 | La profondeur minimale requise pour la zone à contrôler sur un plan d'eau est de 2 mètres. |  | 0 |
| 446 | puma_access_main_angle | Guide-emploi-moyens-ae p.46 | L'accès principal se situe à l'arrière gauche du fuselage avec une approche sous un angle de 45 degrés. |  | 0 |
| 447 | pelicandrome_staff_minimum | Guide-emploi-moyens-ae p.47 | Un minimum de 3 personnes est requis pour le fonctionnement d'une station de remplissage. |  | 0 |
| 448 | radio_link_requirement | Guide-emploi-moyens-ae p.47 | La liaison radio entre le chef d'équipe du pélicandrome et les avions sur la fréquence commune pélicandrome prévue à l'Ordre Particulier des Transmissions doit  |  | 0 |
| 449 | helicopter_patrol_requirement | Guide-emploi-moyens-ae p.49 | Un détachement d'intervention héliporté doit être composé de personnels spécialisés et d'une patrouille d'au moins deux hélicoptères pour la sécurité. |  | 0 |
| 450 | landing_area_air_obstacles | Guide-emploi-moyens-ae p.49 | Il doit y avoir absence d'obstacle aérien dans la zone de poser. |  | 2 |
| 451 | landing_area_authority_decision | Guide-emploi-moyens-ae p.49 | L'aire de pose doit être proposée par le COS ou l'aéro, mais la décision d'atterrissage est prise par le pilote. |  | 0 |
| 452 | landing_area_elevation_preference | Guide-emploi-moyens-ae p.49 | L'aire de poser doit être située sur un point haut plutôt que dans une cuvette. |  | 2 |
| 453 | landing_area_ground_condition | Guide-emploi-moyens-ae p.49 | Le terrain de l'aire de poser ne doit pas être poussiéreux. |  | 1 |
| 454 | landing_area_ground_objects | Guide-emploi-moyens-ae p.49 | Il ne doit y avoir aucun objet susceptible de s'envoler à proximité. |  | 1 |
| 455 | landing_area_surface_quality | Guide-emploi-moyens-ae p.49 | L'aire de poser doit présenter une surface dure, unie et plate avec des devers limités. |  | 1 |
| 456 | zone_emport_definition | Guide-emploi-moyens-ae p.49 | Une zone d'emport doit être une surface plane. |  | 1 |
| 457 | zone_emport_situation | Guide-emploi-moyens-ae p.49 | La zone d'emport doit être proche du feu pour gagner du temps. |  | 0 |
| 458 | fatigue_interruption | Guide-emploi-moyens-ae p.57 | Le commandant de bord a le pouvoir de interrompre une mission si l'état de fatigue de son équipage le justifie. |  | 0 |
| 459 | fatigue_limit_80h | Guide-emploi-moyens-ae p.57 | Le cumul des heures de vol par les personnels navigants ne doit pas dépasser 80 heures. |  | 0 |
| 460 | fatigue_replacement | Guide-emploi-moyens-ae p.57 | Si un équipage doit interrompre une mission pour des raisons de fatigue, le commandant de bord doit demander un remplaçant. |  | 0 |
| 461 | risk_decision_commander | Guide-emploi-moyens-ae p.57 | Une fois l'engagement confirmé, la décision finale d'intervention appartient aux commandants de bord. |  | 0 |
| 462 | wave_height_1m | Guide-emploi-moyens-ae p.57 | L'amplitude de la houle ne doit pas dépasser 3,5 pieds. |  | 0 |
| 463 | disengagement_authority_efficiency | Guide-emploi-moyens-ae p.61 | L'efficacité des largages justifie également une décision de désengagement. |  | 0 |
| 464 | disengagement_authority_fire_status | Guide-emploi-moyens-ae p.61 | Le COS ou le chef d'état major de zone peut décider du désengagement en fonction de la situation du feu. |  | 0 |
| 465 | disengagement_authority_safety | Guide-emploi-moyens-ae p.61 | La sécurité aérienne prime sur les autres critères pour le désengagement. |  | 0 |
| 466 | disengagement_criteria_efficiency | Guide-emploi-moyens-ae p.61 | La décision de désengagement basée sur l'efficacité des largages peut être prise par le COS (avec consultation) ou le chef d'état major de zone. |  | 1 |
| 467 | disengagement_criteria_fire_status | Guide-emploi-moyens-ae p.61 | Les moyens aériens doivent être désengagés sur le plan tactique lorsque le feu est maîtrisé. |  | 0 |
| 468 | disengagement_criteria_operational | Guide-emploi-moyens-ae p.61 | Le désengagement des moyens aériens doit également être considéré au regard de la situation opérationnelle. |  | 0 |
| 469 | disengagement_criteria_safety | Guide-emploi-moyens-ae p.61 | La décision de désengagement basée sur la sécurité aérienne peut être prise par le commandant de bord, le chef de noria ou ICARE. |  | 1 |
| 470 | deseengagement_decision_maker_departement | Guide-emploi-moyens-ae p.62 | Lorsqu'un feu se déclare dans un département où des moyens aériens sont déjà attribués à un autre feu, le CODIS concerné décide de l'affectation. |  | 0 |
| 471 | deseengagement_decision_maker_multiple_zones | Guide-emploi-moyens-ae p.62 | Si plusieurs zones sont simultanément concernées par les arbitrages entre feux, l'arbitrage et la bascule sont effectués par le COAD. |  | 0 |
| 472 | deseengagement_decision_maker_zone | Guide-emploi-moyens-ae p.62 | Si le territoire concerné par les arbitrages entre plusieurs feux est une seule Zone, le CIRCOSC effectue les arbitrages et les bascules. |  | 0 |
| 473 | hgs_safety_principle | Guide-emploi-moyens-ae p.67 | La Hauteur Garantie de Sécurité (H.G.S.) garantit que les personnels ne subissent aucun dommage lors du largage. |  | 0 |
| 474 | hoe_effectiveness_principle | Guide-emploi-moyens-ae p.67 | La Hauteur Optimale d'Efficacité (H.O.E.) garantit une efficacité du largage adaptée au couvert végétal et à l'intensité du vent. |  | 0 |
| 475 | hoe_rct_eau_threshold | Guide-emploi-moyens-ae p.67 | La Hauteur Optimale d'Efficacité (H.O.E.) est d'environ 30 mètres pour les produits retardants à court terme (RCT) et l'eau. |  | 0 |
| 476 | hoe_rlt_threshold | Guide-emploi-moyens-ae p.67 | La Hauteur Optimale d'Efficacité (H.O.E.) est d'environ 40 mètres pour les produits retardants à long terme (RLT). |  | 0 |
| 477 | topo_restriction_evolution | Guide-emploi-moyens-ae p.67 | Les pentes et le nivellement peuvent restreindre l'aire d'évolution et causer des impossibilités de dégagement. |  | 1 |
| 478 | turbulence_contraintes_appareil | Guide-emploi-moyens-ae p.67 | Les turbulences augmentent les contraintes sur les appareils et altèrent la précision du largage. |  | 0 |
| 479 | vent_corrections_alatoires | Guide-emploi-moyens-ae p.67 | Les variations du vent rendent les corrections de trajectoire aléatoires. |  | 0 |
| 480 | vent_impact_atomisation | Guide-emploi-moyens-ae p.67 | L'instabilité du vent en direction et intensité accélère l'atomisation et augmente la dispersion. |  | 1 |
| 481 | visibilite_autorisation_cos | Guide-emploi-moyens-ae p.68 | L'interaction du vent et les incertitudes topographiques obligent à obtenir une autorisation avant le largage. |  | 0 |
| 482 | cadence_pelicandromes_count | Guide-emploi-moyens-ae p.73 | Lorsque la gestion des cadences de largages est activée, il faut impliquer l'activation simultanée de deux ou trois pélicandromes. |  | 0 |
| 483 | coordination_regulation | Guide-emploi-moyens-ae p.73 | Lorsque la coordination est activée, les présentations doivent être régulées dans le temps et l'espace. |  | 0 |
| 484 | decision_time_definition | Guide-emploi-moyens-ae p.74 | L'heure de décision de ligne d'appui est notée H, l'heure estimée d'arrivée des avions est H+x et l'heure où le feu attaque la ligne d'appui est H+Y. |  | 0 |
| 485 | presentation_interval_threshold | Guide-emploi-moyens-ae p.74 | Les présentations individuelles échelonnées régulièrement sont préférables aux arrivées massives avec un intervalle de 3/4 minutes. |  | 0 |
| 486 | eclosion_risk_rule | Guide-emploi-moyens-ae p.75 | Lorsque le risque d'éclosion est élevé, il faut prendre toute mesure pour permettre aux moyens aériens d'attaquer un feu au plus vite après son éclosion. |  | 2 |
| 487 | gaar_all_aircraft_engaged_risk | Guide-emploi-moyens-ae p.75 | À l'occasion d'un grand feu ou de simultanéité de feux, il est fréquent que tous les avions bombardiers d'eau soient engagés. |  | 0 |
| 488 | gaar_continuity_requirement | Guide-emploi-moyens-ae p.75 | Lorsque le largage et le reconditionnement sont effectués, l'avion reprend son GAAR. |  | 0 |
| 489 | gaar_fokker_canadair_single_aircraft | Guide-emploi-moyens-ae p.75 | Le Fokker et le Canadair effectuent la mission GAAR avec un appareil. |  | 0 |
| 490 | gaar_preventive_deployment | Guide-emploi-moyens-ae p.75 | Le CIRCOSC, le CCASC (en Corse), les CODIS, la BASC ou les détachements concernés doivent mettre préventivement en vol des avions bombardiers d'eau chargés de r |  | 0 |
| 491 | gaar_relay_planning_factors | Guide-emploi-moyens-ae p.75 | Les relèves sur zone doivent être prévues en tenant compte des heures de début et de fin de mission, du délai de décollage de l'avion de relève, du délai de tra |  | 0 |
| 492 | gaar_risk_level_criteria | Guide-emploi-moyens-ae p.75 | Le CIRCOSC exprime le besoin de couverture selon la zone, l'horaire et l'emport. |  | 0 |
| 493 | gaar_risk_zone_basis | Guide-emploi-moyens-ae p.75 | Les zones de mission GAAR doivent être établies en fonction de la géographie du risque. |  | 0 |
| 494 | gaar_severe_risk_concomitant | Guide-emploi-moyens-ae p.75 | Les mises en place des moyens préventifs aériens et terrestres lourds sont concomitantes les jours à risques très sévères aggravés. |  | 0 |
| 495 | gaar_tracker_double_aircraft | Guide-emploi-moyens-ae p.75 | Les Tracker effectuent la mission GAAR avec deux appareils. |  | 0 |
| 496 | gaar_aircraft_selection | Guide-emploi-moyens-ae p.76 | La mission de GAAR est normalement dévolue aux Tracker opérant en binômes. |  | 0 |
| 497 | gaar_load_type_risk | Guide-emploi-moyens-ae p.76 | Si les risques d'intervention sont élevés, l'emport de produit RLT est systématique. |  | 1 |
| 498 | gaar_position_reporting | Guide-emploi-moyens-ae p.76 | Les comptes-rendus de position se font sur demande du CIRCOSC. |  | 0 |
| 499 | gaar_refill_confirmation | Guide-emploi-moyens-ae p.76 | L'utilisation d'un pélicandrome ou d'un plan d'eau doit être confirmée au CODIS concerné. |  | 0 |
| 500 | gaar_refill_considerations | Guide-emploi-moyens-ae p.76 | Les possibilités de remplissage à l'intérieur ou à proximité des secteurs à surveiller doivent être prises en compte. |  | 0 |
| 501 | gaar_refill_points_activation | Guide-emploi-moyens-ae p.76 | Tous les pélicandromes des secteurs survolés doivent être activés dès le déclenchement des missions de GAAR. |  | 0 |
| 502 | indirecte_charge_placement | Guide-emploi-moyens-ae p.77 | Placer la charge larguée parallèlement à la lisière en feu ou légèrement dans la zone menacée. |  | 0 |
| 503 | la_risque_fort_vent | Guide-emploi-moyens-ae p.77 | Lorsque le vent est fort, l'orientation de la ligne d'appui retardante doit éviter d'être perpendiculaire à la progression des flammes. |  | 2 |
| 504 | la_risque_interval_irregulier | Guide-emploi-moyens-ae p.77 | L'intervalle entre deux aéronefs ne doit pas être inférieur à 3 minutes. |  | 0 |
| 505 | la_risque_saturation_pelicandromes | Guide-emploi-moyens-ae p.77 | Pour éviter la saturation des pélicandromes, il faut fixer plusieurs points de ravitaillement. |  | 0 |
| 506 | la_risque_transit_court | Guide-emploi-moyens-ae p.77 | La durée de transit entre le point de remplissage et le feu doit être supérieure à 30 minutes. |  | 1 |
| 507 | mode_largage_definition | Guide-emploi-moyens-ae p.78 | Le mode de largage dépend de la nature de la végétation, de l'importance du foyer et de l'intensité du vent. |  | 0 |
| 508 | concertation_cos_pilotes | Guide-emploi-moyens-ae p.79 | Le choix d'une tactique est fait par le COS en concertation avec les pilotes. |  | 0 |
| 509 | tactique_dialogue_pilotes_cos | Guide-emploi-moyens-ae p.79 | Un dialogue doit s'établir entre les pilotes et le COS pour définir les choix stratégiques. |  | 0 |
| 510 | rotation_duration_classification | Guide-emploi-moyens-ae p.80 | La durée de la rotation est classée en faible (<15 minutes), moyenne (15 à 30 minutes) et longue (>30 minutes). |  | 2 |
| 511 | tactique_parametres_influence | Guide-emploi-moyens-ae p.80 | Le choix tactique est influencé par la localisation du feu, le relief, le type de végétation et les conditions météo. |  | 3 |
| 512 | tactique_parametres_principaux | Guide-emploi-moyens-ae p.80 | Les paramètres principaux influençant le choix tactique sont le relief, la végétation, la météorologie et les temps de rotation. |  | 0 |
| 513 | tactique_parametres_rotation | Guide-emploi-moyens-ae p.80 | Le temps de rotation des aéronefs, la présence de points sensibles et la stratégie avec les moyens au sol influencent le choix tactique. |  | 0 |
| 514 | vegetation_density_classification | Guide-emploi-moyens-ae p.80 | La densité de végétation se classe en quatre catégories : rase ou basse, moyenne et haute dense, moyenne et haute non dense, et haute dense sans sous-bois. |  | 0 |
| 515 | cost_efficiency_principle | Guide-emploi-moyens-ae p.81 | Lorsque deux produits offrent la même efficacité opérationnelle, on doit choisir celui qui présente le coût unitaire le plus bas. |  | 0 |
| 516 | ground_vehicle_product_preference | Guide-emploi-moyens-ae p.81 | Les avions terrestres doivent être préférentiellement équipés de retardants à action longue durée. |  | 0 |
| 517 | pelican_range_limitation | Guide-emploi-moyens-ae p.81 | La règle concernant le pélicandrome n'est d'application que lorsque la distance de tir est inférieure à 10 kilomètres. |  | 1 |
| 518 | vegetation_rotation_long_term_preference | Guide-emploi-moyens-ae p.81 | Si la durée de rétention du produit est longue, on privilégie l'utilisation du retardant long terme (RLT). |  | 0 |
| 519 | wind_strength_slope_adjustment | Guide-emploi-moyens-ae p.81 | En présence de fortes pentes, il faut augmenter la valeur estimée de la force du vent. |  | 1 |
| 520 | combined_air_ground_necessity | Guide-emploi-moyens-ae p.82 | L'engagement des moyens aériens nécessite systématiquement celui de moyens terrestres. |  | 0 |
| 521 | dosage_inversely_proportional_density | Guide-emploi-moyens-ae p.82 | Le dosage des produits retardants doit être inversement proportionnel à la densité de la végétation et à la force du vent. |  | 1 |
| 522 | retardant_use_near_habitations | Guide-emploi-moyens-ae p.82 | L'utilisation de retardants à long terme n'est pas interdite par la présence d'habitations si le risque de propagation est présent. |  | 0 |
| 523 | tactical_change_obligation | Guide-emploi-moyens-ae p.83 | Il existe une obligation de changer d'objectif ou de désengager les moyens aériens si la faisabilité est compromise. |  | 0 |
| 524 | tactical_feasability_pilot_decision | Guide-emploi-moyens-ae p.83 | La faisabilité d'une attaque aérienne ne peut être confirmée ou infirmée que par le pilote. |  | 0 |
| 525 | cos_air_confirmation_criteria | Guide-emploi-moyens-ae p.90 | La confirmation ou l'infirmation de la possibilité d'exécution de la mission ne doit reposer que sur les critères aéronautiques. |  | 0 |
| 526 | cos_air_contact_delay | Guide-emploi-moyens-ae p.90 | Le délai d'arrivée des aéronefs au COS ou à l'AÉRO doit être voisin de 5 minutes. |  | 0 |
| 527 | cos_air_drop_authorization | Guide-emploi-moyens-ae p.90 | Le COS (Aéro) doit impérativement donner l'autorisation de largage aux aéronefs. |  | 0 |
| 528 | cos_air_obstacles_range | Guide-emploi-moyens-ae p.90 | Les obstacles artificiels doivent être signalés si leur présence est connue dans un rayon de 4 à 5 km. |  | 0 |
| 529 | cos_air_rescue_aircraft_range | Guide-emploi-moyens-ae p.90 | La présence d'aéronefs de secours doit être signalée si elle est détectée dans la zone d'intervention. |  | 1 |
| 530 | cos_air_wind_info | Guide-emploi-moyens-ae p.90 | Le COS (Aéro) doit fournir une indication de l'intensité et de la direction du vent si ces paramètres ont été mesurés. |  | 0 |
| 531 | contact_radio_avant_penetration | Guide-emploi-moyens-ae p.101 | Tout avion ou hélicoptère d'intervention doit établir un contact radio et obtenir des informations avant de pénétrer le volume de protection. |  | 0 |
| 532 | eviter_saturation_volume_protection | Guide-emploi-moyens-ae p.101 | En cas d'engagement massif d'aéronefs de différents types, il faut éviter la saturation du volume de protection. |  | 0 |
| 533 | autorisation_largage_contact_sol | Guide-emploi-moyens-ae p.102 | Tout largage ou série de largages doit être effectué après autorisation et un contact avec le sol. |  | 1 |
| 534 | differe_largages_assurance_protection | Guide-emploi-moyens-ae p.102 | Les largages doivent être différés si le pilote n'a pas l'assurance que les troupes au sol se sont protégées. |  | 1 |
| 535 | refus_largage_conditions_defavorables | Guide-emploi-moyens-ae p.102 | Le Coordinateur aérien ou le Commandant de Bord doit refuser le largage si les conditions sont jugées défavorables ou la sécurité insuffisante. |  | 0 |
| 536 | survol_feu_analyse_environnement | Guide-emploi-moyens-ae p.102 | En début d'intervention et lors de tout changement d'objectif, les pilotes doivent effectuer un ou plusieurs tours du feu. |  | 0 |
| 537 | vol_basse_altitude_exception | Guide-emploi-moyens-ae p.102 | Les aéronefs d'intervention doivent descendre en dessous de la hauteur réglementaire pour la lutte contre les incendies de forêts. |  | 0 |
| 538 | radio_usage_after_incident | Guide-emploi-moyens-ae p.103 | En cas d'accident ou d'incident grave d'aéronef, les intervenants doivent limiter l'utilisation de la radio. |  | 0 |
| 539 | heli_surface_safety_vehicle | Guide-emploi-moyens-ae p.104 | Il est sécurisant de disposer à proximité de l'aire de poser choisie d'un véhicule d'incendie avec une équipe. |  | 0 |
| 540 | helicopter_marking_pilot_requirement | Guide-emploi-moyens-ae p.104 | La mission de marquage pour largages monitorés ou non ne peut être réalisée que par les pilotes ayant suivi le stage « Pilote Hélicoptère Feux de Forêts ». |  | 1 |
| 541 | pilot_coordinator_safety_condition | Guide-emploi-moyens-ae p.108 | Le pilote coordonnateur doit refuser ou faire modifier une manœuvre si elle est incompatible avec les règles de sécurité. |  | 0 |
| 542 | pilot_coordinator_safety_responsibility | Guide-emploi-moyens-ae p.108 | Le pilote coordonnateur doit s'assurer que la sécurité aérienne est prioritaire. |  | 0 |
| 543 | pilot_coordinator_safety_threshold | Guide-emploi-moyens-ae p.108 | La suspension ou l'annulation de la mission est déclenchée lorsque le pilote coordonnateur estime que la sécurité est compromise. |  | 1 |
| 544 | investigation_alert_level | Guide-emploi-moyens-ae p.109 | Le régime d'alerte de l'équipage d'investigation doit être défini quotidiennement. |  | 1 |
| 545 | investigation_prioritization | Guide-emploi-moyens-ae p.109 | La mission de reconnaissance est prioritaire. |  | 0 |
| 546 | aero_officer_delegation | Guide-emploi-moyens-ae p.110 | La mission d'officier aéro est confiée à un cadre sapeur-pompier par délégation du COS. |  | 0 |
| 547 | aero_officer_logistics | Guide-emploi-moyens-ae p.110 | L'officier aéro doit suivre le soutien logistique des appareils. |  | 0 |
| 548 | aero_officer_position | Guide-emploi-moyens-ae p.110 | L'officier aéro peut exercer sa mission depuis le sol ou depuis un vecteur aérien non bombardier. |  | 0 |
| 549 | aero_officer_radio_indicator | Guide-emploi-moyens-ae p.110 | L'officier aéro utilise l'indicatif 'Aéro' suivi du nom du feu sur la fréquence Air/Sol. |  | 0 |
| 550 | aero_officer_release | Guide-emploi-moyens-ae p.110 | Les moyens aériens doivent être libérés en fin d'intervention. |  | 0 |
| 551 | aero_officer_safety_rule | Guide-emploi-moyens-ae p.110 | Il est interdit de modifier l'objectif d'un aéronef une fois sa présentation amorcée. |  | 1 |
| 552 | principle_anticipation_2 | dfci_guide_var_complet p.7 | L'anticipation est une règle absolue pour résoudre les problèmes d'incendie aussi loin que possible en amont. |  | 0 |
| 553 | principle_global_approach_3 | dfci_guide_var_complet p.7 | L'approche globale repose sur l'indispensable complémentarité de la prévention et de la lutte. |  | 0 |
| 554 | flash_over_formation | dfci_guide_var_complet p.13 | Les gaz pyrogènes issus de la distillation végétale peuvent s'accumuler dans les fonds de vallons ou thalwegs. |  | 2 |
| 555 | flash_over_intensity | dfci_guide_var_complet p.13 | Un embrasement généralisé éclair se produit lorsque 6 hectares s'embrasent en 1 minute. |  | 0 |
| 556 | flash_over_safety | dfci_guide_var_complet p.13 | Les zones propices à l'accumulation de gaz pyrogènes sont interdites aux implantations d'ouvrages de zone d'appui. |  | 0 |
| 557 | front_development | dfci_guide_var_complet p.14 | Le développement du front de feu sous l'effet du vent est responsable de la majorité de la surface brûlée. |  | 0 |
| 558 | habitation_protection_difficulty | dfci_guide_var_complet p.14 | La protection des habitations devient impossible si les abords ne sont pas débroussaillés selon la réglementation. |  | 0 |
| 559 | tactical_sequence | dfci_guide_var_complet p.14 | L'ordre opérationnel est d'abord l'arrêt du front, ensuite la remontée des flancs et enfin la fixation de l'arrière. |  | 0 |
| 560 | condition_defensive_sans_preparation | dfci_guide_var_complet p.16 | Sans préparation du terrain, les combattants sont contraints à la défensive. |  | 0 |
| 561 | distance_minimale_approche | dfci_guide_var_complet p.16 | Les personnels équipés ne peuvent pas s'approcher à moins de 25 mètres d'un tel front de feu. |  | 0 |
| 562 | radiation_seuil_douleur | dfci_guide_var_complet p.16 | Le seuil de douleur pour une personne non protégée est de 0,2 W/cm². |  | 0 |
| 563 | zone_appui_debroussaillement_50m | dfci_guide_var_complet p.17 | Le débroussaillement autour d'une zone d'appui élémentaire doit avoir une largeur minimale de 50 mètres, excluant la chaussée. |  | 0 |
| 564 | zone_appui_piste_2eme_cat | dfci_guide_var_complet p.17 | Une zone d'appui élémentaire doit être desservie par une piste ou route de 2ème catégorie. |  | 0 |
| 565 | zone_appui_points_eau_30m3 | dfci_guide_var_complet p.17 | Les zones d'appui élémentaires doivent être équipées de points d'eau d'une capacité minimale de 30 mètres cubes, espacés d'environ 2 kilomètres. |  | 1 |
| 566 | dfci_access_density | dfci_guide_var_complet p.18 | Le réseau de pistes ou de voies du DFCI doit permettre un accès rapide aux zones sensibles. |  | 0 |
| 567 | dfci_grass_strip_width | dfci_guide_var_complet p.18 | Le glacis de végétation doit avoir une largeur minimale de 2 mètres. |  | 0 |
| 568 | dfci_road_category | dfci_guide_var_complet p.18 | La voie de circulation doit respecter les caractéristiques d'une piste de 2ème catégorie. |  | 0 |
| 569 | dfci_road_equipment_access | dfci_guide_var_complet p.18 | Les voies du DFCI doivent permettre l'acheminement des engins de lutte. |  | 0 |
| 570 | dfci_safety_clearance_height | dfci_guide_var_complet p.18 | Le gabarit de sécurité doit mesurer au moins 4 mètres de hauteur. |  | 0 |
| 571 | strategic_cut_position_principle | dfci_guide_var_complet p.18 | La sélection des zones d'appui pour former un ouvrage stratégique doit tenir compte d'une position topographique particulièrement favorable. |  | 0 |
| 572 | strategic_cut_width_threshold | dfci_guide_var_complet p.18 | Si la largeur du débroussaillement d'un ouvrage d'appui principal est inférieure à 100 mètres. |  | 0 |
| 573 | cut_width_elongation_threshold | dfci_guide_var_complet p.19 | La largeur du débroussaillement d'une zone d'appui peut être portée au-delà de 100 mètres. |  | 0 |
| 574 | secondary_track_width_threshold | dfci_guide_var_complet p.19 | La largeur minimale d'une piste secondaire implantée en aval d'une zone d'appui est de 4 mètres. |  | 0 |
| 575 | agricultural_cut_compatibility | dfci_guide_var_complet p.20 | Les cultures et leurs pratiques doivent garantir une faible combustibilité durant l'été. |  | 1 |
| 576 | agricultural_cut_regularity | dfci_guide_var_complet p.20 | Les parcelles doivent être régulièrement exploitées et entretenues pour contribuer à l'aménagement d'une zone d'appui. |  | 0 |
| 577 | agricultural_cut_water_access | dfci_guide_var_complet p.20 | La coupure agricole doit comporter des points d'eau utilisables par les services de lutte. |  | 1 |
| 578 | agricultural_cut_width_minimum | dfci_guide_var_complet p.20 | La coupure agricole doit comporter une piste d'au moins 4 mètres de largeur. |  | 0 |
| 579 | piste_3eme_cat_largeur_minimale | dfci_guide_var_complet p.23 | La largeur utilisable d'une piste à usage de DFCI classée en 3ème catégorie doit être d'au moins 3,5 mètres. |  | 0 |
| 580 | debroussaillement_houppiers_cote_risque | dfci_guide_var_complet p.25 | Maintenir les houppiers à une distance minimale de 5 mètres du peuplement non débroussaillé. |  | 0 |
| 581 | debroussaillement_houppiers_general | dfci_guide_var_complet p.25 | Maintenir une distance de 3 mètres entre les houppiers pour obtenir la discontinuité horizontale. |  | 0 |
| 582 | debroussaillement_largeur_cote_aval | dfci_guide_var_complet p.25 | La largeur du débroussaillement doit être augmentée du côté aval si le risque majeur provient de la zone en contrebas. |  | 0 |
| 583 | debroussaillement_largeur_cote_vegetation | dfci_guide_var_complet p.25 | La largeur du débroussaillement doit être augmentée du côté où la végétation est la plus dense. |  | 0 |
| 584 | debroussaillement_largeur_cote_vent | dfci_guide_var_complet p.25 | La largeur du débroussaillement doit être augmentée du côté du vent dominant, tel que le mistral ou le vent d'est. |  | 0 |
| 585 | debroussaillement_largeur_minimale_asymetrique | dfci_guide_var_complet p.25 | Lorsqu'un débroussaillement est dissymétrique, la plus petite largeur ne doit pas être inférieure à 10 mètres. |  | 0 |
| 586 | debroussaillement_largeur_minimale_symetrique | dfci_guide_var_complet p.25 | La largeur totale du débroussaillement latéral ne doit pas être inférieure à 50 mètres. |  | 0 |
| 587 | debroussaillement_espaces_feuillus_adultes | dfci_guide_var_complet p.26 | Conserver un certain couvert dans les peuplements de chênes verts, chênes pubescents ou châtaigniers adultes. |  | 1 |
| 588 | debroussaillement_espaces_feuillus_adultes_densite | dfci_guide_var_complet p.26 | Conserver un maximum de 5 brins par cépée et réaliser une mise à distance de 3 mètres entre les brins (troncs) de cépées voisines. |  | 0 |
| 589 | debroussaillement_espaces_pins_parasols | dfci_guide_var_complet p.26 | Déroger à la mise à distance des houppiers dans les futaies matures de pins parasols. |  | 0 |
| 590 | debroussaillement_espaces_selection_prioritaire | dfci_guide_var_complet p.26 | Éliminer en priorité les espèces mimosas, eucalyptus et cyprès lors de l'éclaircie sélective. |  | 0 |
| 591 | glacis_ouvrage_liaison_houppiers | dfci_guide_var_complet p.27 | La hauteur minimale des houppiers au-dessus de la bande roulante pour les ouvrages de liaison est de 4 mètres. |  | 0 |
| 592 | glacis_plat_profondeur_min | dfci_guide_var_complet p.27 | Le glacis doit avoir une profondeur minimale de 2 mètres. |  | 1 |
| 593 | glacis_zone_appui_interdiction_tunnels | dfci_guide_var_complet p.27 | Il est interdit d'avoir des branches ou du feuillage au-dessus de la bande de roulement, des aires de croisement et des aires de retournement dans les zones d'a |  | 0 |
| 594 | pastoral_fencing_requirements | dfci_guide_var_complet p.29 | Les équipements pastoraux doivent inclure des clôtures, aires d'abreuvement, parcs de contention, soins, bergeries et cabanes. |  | 1 |
| 595 | pastoral_fuel_reduction | dfci_guide_var_complet p.29 | Le pastoralisme diminue le nombre de repasses mécaniques nécessaires. |  | 0 |
| 596 | eau_diametre_conduite | dfci_guide_var_complet p.31 | Les conduites d'alimentation des poteaux d'incendie doivent avoir un diamètre minimal de 100 millimètres. |  | 0 |
| 597 | eau_debroussaillement_peripherique | dfci_guide_var_complet p.32 | L'installation d'un poteau d'incendie sur une route ou piste en massif boisé doit inclure un débroussaillement périphérique d'au moins 25 mètres. |  | 0 |
| 598 | eau_point_d_appui_2km | dfci_guide_var_complet p.32 | Les points d'eau sur zones d'appui doivent être espacés d'environ 2 km. |  | 0 |
| 599 | eau_point_d_appui_30m3 | dfci_guide_var_complet p.32 | Un point d'eau sur zone d'appui doit contenir au moins 30 m³ ou permettre de mobiliser 30 m³ en 30 minutes. |  | 0 |
| 600 | eau_point_d_etude_vol | dfci_guide_var_complet p.32 | L'implantation d'un point d'eau utilisable par les HBE nécessite une étude spécifique des conditions d'approche, de pose et du vol en stationnaire par fort vent |  | 0 |
| 601 | eau_point_d_sector_20km | dfci_guide_var_complet p.32 | Dans les secteurs dépourvus de points d'eau naturels accessibles aux HBE, les citernes doivent être implantées toutes les 20 km en distance aérienne. |  | 0 |
| 602 | eau_zone_manoeuvre | dfci_guide_var_complet p.32 | L'installation d'un poteau d'incendie sur une route ou piste en massif boisé doit être accompagnée d'une zone de manœuvre de 200 mètres carrés capable d'accueil |  | 0 |
| 603 | dfci_placement_tangential_axis | dfci_guide_var_complet p.33 | Les ouvrages doivent être tangentiels à l'axe de propagation du feu. |  | 0 |
| 604 | dfci_placement_wind_shelter | dfci_guide_var_complet p.33 | Les ouvrages de DFCI destinés à arrêter le front doivent être installés à l'abri du vent et dans des versants ne recevant pas le vent dominant. |  | 0 |
| 605 | implantation_plat_pente_mise_distance_houppiers | dfci_guide_var_complet p.35 | La mise à distance des houppiers doit être portée à 5 mètres. |  | 0 |
| 606 | implantation_plat_pente_vent_angle_15_45 | dfci_guide_var_complet p.35 | L'angle d'incidence du vent par rapport à la piste ou la route doit être compris entre 15 et 45 degrés. |  | 0 |
| 607 | implantation_plat_pente_vent_angle_45_90 | dfci_guide_var_complet p.35 | L'angle d'incidence du vent par rapport à la piste ou la route doit être compris entre 45 et 90 degrés. |  | 0 |
| 608 | implantation_plat_pente_vent_angle_inf_15 | dfci_guide_var_complet p.35 | L'angle d'incidence du vent par rapport à la piste ou la route doit être inférieur à 15 degrés. |  | 0 |
| 609 | croute_denelevel_45_90 | dfci_guide_var_complet p.36 | Le dénivelé entre la piste et la crête doit être compris entre 10 et 20 mètres. |  | 0 |
| 610 | croute_houppiers | dfci_guide_var_complet p.36 | Les houppiers doivent être espacés pour empêcher un feu de cime d'atteindre la piste. |  | 0 |
| 611 | croute_incidence_45_90 | dfci_guide_var_complet p.36 | L'angle d'incidence du vent sur la crête doit être compris entre 45 et 90 degrés. |  | 0 |
| 612 | croute_largeur_45_90 | dfci_guide_var_complet p.36 | La largeur du débroussaillement doit être d'au moins 50 mètres. |  | 0 |
| 613 | croute_pente_sup_50 | dfci_guide_var_complet p.36 | Pour les pentes supérieures à 50 %, la propagation du feu est ralentie par l'apport d'air frais. |  | 0 |
| 614 | croute_denelevel_5_10 | dfci_guide_var_complet p.37 | Le dénivelé entre la piste et la crête doit être compris entre 5 et 10 mètres. |  | 0 |
| 615 | croute_incidence_15_45 | dfci_guide_var_complet p.37 | L'angle d'incidence du vent sur la crête doit être compris entre 15 et 45 degrés. |  | 0 |
| 616 | croute_incidence_inf_15 | dfci_guide_var_complet p.37 | L'angle d'incidence du vent sur la crête doit être inférieur à 15 degrés. |  | 0 |
| 617 | croute_largeur_15_45 | dfci_guide_var_complet p.37 | La largeur du débroussaillement doit être d'au moins 50 mètres. |  | 0 |
| 618 | croute_largeur_inf_15 | dfci_guide_var_complet p.37 | La largeur du débroussaillement doit être d'au moins 50 mètres. |  | 0 |
| 619 | panneau_fermeture_massif | dfci_guide_var_complet p.39 | La signalisation principale doit comporter un B0 et un panneau indiquant la fermeture des massifs selon l'arrêté préfectoral. |  | 0 |
| 620 | piste_dfc_i_closed_risk_days | dfci_guide_var_complet p.39 | Les pistes publiques à usage de DFCI doivent être fermées uniquement les jours à risque. |  | 1 |
| 621 | eg_conditions_favorables_2 | dfci_guide_var_complet p.42 | Les espèces animales possèdent généralement un réflexe de fuite. |  | 0 |
| 622 | eg_conditions_favorables_3 | dfci_guide_var_complet p.42 | L'atteinte portée aux espèces est mineure si le débroussaillement ne porte que sur la partie aérienne des végétaux. |  | 0 |
| 623 | eg_conditions_favorables_4 | dfci_guide_var_complet p.42 | Les travaux doivent ne pas impacter la partie superficielle du sol. |  | 0 |
| 624 | eg_conditions_favorables_5 | dfci_guide_var_complet p.42 | Les opérations de débroussaillement suivies d'un dessouchage ou d'un labour nécessitent une évaluation préalable sérieuse. |  | 1 |
| 625 | eg_conditions_favorables_6 | dfci_guide_var_complet p.42 | L'évaluation préalable est une règle systématique pour les zones à fort enjeu. |  | 0 |
| 626 | eg_conditions_favorables_7 | dfci_guide_var_complet p.42 | L'impact des travaux doit être mis en balance avec le risque de destruction lié à l'incendie. |  | 0 |
| 627 | tortue_entretien_mechanique_periode | dfci_guide_var_complet p.43 | Les travaux d'entretien mécaniques doivent être réalisés dans la période comprise entre le 15 octobre et le 15 mars. |  | 0 |
| 628 | tortue_eviter_ouvrages_nouveaux | dfci_guide_var_complet p.43 | Éviter la création d'ouvrages nouveaux. |  | 0 |
| 629 | principle_global_approach_2 | guide_strategie_genera p.4 | L'approche globale interdit toute séparation arbitraire entre prévention et lutte. |  | 0 |
| 630 | principle_anticipation_absolute | guide_strategie_genera p.5 | Le principe d'anticipation est une règle absolue. |  | 0 |
| 631 | sensibilisation_objectifs | guide_strategie_genera p.7 | La campagne d'information doit couvrir le comportement du feu, ses dangers, les règlements et la conduite à tenir. |  | 0 |
| 632 | surveillance_dissuasive_deploiement | guide_strategie_genera p.8 | Le dispositif de surveillance dissuasive doit être déployé dès que les conditions de danger sont remplies. |  | 1 |
| 633 | surveillance_dissuasive_eclosion | guide_strategie_genera p.8 | L'éclosion d'un incendie indique que le dispositif de surveillance dissuasive a échoué. |  | 1 |
| 634 | surveillance_dissuasive_priorite | guide_strategie_genera p.8 | La surveillance dissuasive est une composante prioritaire du dispositif de mobilisation préventive. |  | 0 |
| 635 | eg_rapidite_force | guide_strategie_genera p.9 | La réussite de l'attaque des feux naissants repose sur la rapidité et la force de la frappe. |  | 0 |
| 636 | eg_intervention_minutes | guide_strategie_genera p.11 | L'intervention doit être effectuée dans les premières minutes pour avoir les meilleures chances de succès. |  | 2 |
| 637 | eg_intervention_prioritaire | guide_strategie_genera p.11 | En toutes circonstances l'attaque des feux naissants reste prioritaire sur toutes les autres formes d'intervention. |  | 0 |
| 638 | eg_melange_additifs_eau | guide_strategie_genera p.11 | Le résultat de l'attaque des feux naissants s'obtient plus facilement lorsque les moyens engagés utilisent un mélange de produits additifs et d'eau. |  | 0 |
| 639 | eg_prepositionnement | guide_strategie_genera p.11 | L'efficacité du dispositif de mobilisation préventive repose principalement sur le choix de prépositionnement des moyens dans l'espace et dans le temps. |  | 0 |
| 640 | eg_reponse_surdimensionnee | guide_strategie_genera p.11 | La capacité de réponse doit être significative et en tout état de cause surdimensionnée lorsque les risques d'éclosion et de propagation sont les plus grands. |  | 0 |
| 641 | eg_produits_retardants | guide_strategie_genera p.12 | Seuls les produits retardants sont susceptibles d'apporter la garantie la plus significative. |  | 1 |
| 642 | ege_equipment_safety_principle | guide_strategie_genera p.13 | L'amélioration des équipements ne doit pas rapprocher excessivement les combattants des foyers. |  | 0 |
| 643 | ege_population_surprise_factor | guide_strategie_genera p.13 | La majorité des victimes sont des personnes surprises par le feu lors de déplacements. |  | 0 |
| 644 | strategie_agressive_mobile | guide_strategie_genera p.13 | Le commandant des opérations de secours et le CODIS doivent privilégier une stratégie plus agressive et plus mobile. |  | 0 |
| 645 | crise_gere_pc_activable_prefecture | guide_strategie_genera p.14 | Un PC de crise peut être activé au niveau de la préfecture. |  | 0 |
| 646 | crise_gere_priorite_directeur_services | guide_strategie_genera p.14 | Les aspects opérationnels de la crise concernent en priorité le directeur des services d'incendie et de secours. |  | 0 |
| 647 | crise_gere_proposition_mesures | guide_strategie_genera p.14 | Le directeur des services d'incendie et de secours doit proposer au représentant de l'État les mesures appropriées. |  | 0 |
| 648 | crise_gere_transparence_info_population | guide_strategie_genera p.14 | La gestion de la crise passe par la transparence de l'information donnée à la population. |  | 0 |
| 649 | crise_preparation_aggravation_risque | guide_strategie_genera p.14 | La préparation de la crise doit être affinée dès que l'aggravation du risque exige la mise en œuvre des mesures arrêtées. |  | 0 |
| 650 | crise_preparation_avant_campagne | guide_strategie_genera p.14 | La préparation de la crise doit être prévue avant la campagne. |  | 0 |
| 651 | license_validity | ip07_fdf_2026 p.8 | Le renouvellement du permis doit être demandé tous les 5 ans. |  | 0 |
| 652 | security_aggravating_factors | ip07_fdf_2026 p.8 | Les dangers liés aux fumées, au relief accidenté, aux sinistres bénins trompeurs, aux impasses, aux vallons profonds/boisés et aux vents changeants sont des élé |  | 0 |
| 653 | security_individual_protection | ip07_fdf_2026 p.8 | La sécurité doit demeurer le souci constant et permanent de tout sapeur-pompier en mission, pour lui-même et les autres. |  | 0 |
| 654 | security_search_optimal_conditions | ip07_fdf_2026 p.8 | Toute action dans le cadre des feux de forêts doit s'accompagner d'une recherche permanente des conditions optimales de sécurité. |  | 0 |
| 655 | vehicle_speed_limit_general | ip07_fdf_2026 p.8 | La vitesse maximale est de 20 km/h pour les véhicules légers et 10 km/h pour les poids lourds. |  | 0 |
| 656 | vehicle_speed_limit_urgent | ip07_fdf_2026 p.8 | Le conducteur peut déroger aux règles d'usage des voies uniquement lors de situations urgentes. |  | 0 |
| 657 | warning_light_usage_non_urgent | ip07_fdf_2026 p.8 | Seuls les feux de croisement doivent être actionnés hors urgence. |  | 0 |
| 658 | warning_light_usage_urgent | ip07_fdf_2026 p.8 | Les avertisseurs spéciaux doivent être actionnés de façon non discontinue. |  | 0 |
| 659 | autoprotection_timing_single_maneuver | ip07_fdf_2026 p.11 | Le temps d'exécution ne doit pas dépasser le délai des plus brefs délais. |  | 1 |
| 660 | group_leader_actions_4_queues_pigeon | ip07_fdf_2026 p.11 | Le chef de groupe doit faire mettre en œuvre les 4 queues de paon. |  | 0 |
| 661 | group_leader_actions_alerting | ip07_fdf_2026 p.11 | Le chef de groupe doit alerter son chef de secteur ou le COS sur sa situation. |  | 0 |
| 662 | group_leader_actions_calm_attitude | ip07_fdf_2026 p.11 | Le chef de groupe doit prévenir la panique par une attitude calme. |  | 0 |
| 663 | group_leader_actions_crew_assembly | ip07_fdf_2026 p.11 | Le chef de groupe doit rassembler les équipages sur les points de défense offrant le meilleur abri. |  | 0 |
| 664 | group_leader_actions_radio_contact | ip07_fdf_2026 p.11 | Le chef de groupe doit maintenir le contact radio avec sa hiérarchie. |  | 0 |
| 665 | group_leader_actions_vehicle_autoprotection | ip07_fdf_2026 p.11 | Le chef de groupe doit faire mettre en œuvre l'autoprotection des véhicules. |  | 0 |
| 666 | group_leader_actions_water_system_activation | ip07_fdf_2026 p.11 | Le chef de groupe doit commander la mise en eau du dispositif au dernier moment. |  | 0 |
| 667 | group_leader_actions_zone_selection | ip07_fdf_2026 p.11 | Le chef de groupe doit choisir la zone la moins défavorable. |  | 0 |
| 668 | p11_equipment_f1_tsi | ip07_fdf_2026 p.11 | Le porteur de la tenue F1 ou TSI doit fermer le col et baisser les manches. |  | 0 |
| 669 | vehicle_positioning_thermal_protection | ip07_fdf_2026 p.11 | La position des véhicules doit assurer la protection des cabines contre le flux thermique. |  | 0 |
| 670 | refroidissement_blessures_duree | ip07_fdf_2026 p.12 | Tout blessé présentant des brûlures, quelle que soit leur gravité, doit recevoir un refroidissement par arrosage d'au moins 5 minutes. |  | 0 |
| 671 | antares_emergency_hold_time | ip07_fdf_2026 p.14 | Un appel de détresse doit être déclenché par une pression prolongée supérieure à 5 secondes. |  | 0 |
| 672 | antares_air_support_channel | ip07_fdf_2026 p.15 | Si des moyens aériens sont présents sur la zone de l'incident, le gestionnaire de la détresse doit basculer vers le canal 08. |  | 0 |
| 673 | antares_dir_response_protocol | ip07_fdf_2026 p.15 | Le gestionnaire désigné doit répondre au déclencheur avec son indicatif et confirmer la prise en compte de la détresse. |  | 1 |
| 674 | antares_location_precision | ip07_fdf_2026 p.15 | Les afficheurs VLTT, CCFM ou CCFS permettent la lecture directe des coordonnées GPS (latitude/longitude Nord et Est) exprimées en degrés, minutes et millièmes d |  | 0 |
| 675 | air_drop_safety_distance | ip07_fdf_2026 p.16 | Les personnels doivent être placés à une distance d'au moins 60 mètres (soit 3 tuyaux) des zones d'impact des largages. |  | 0 |
| 676 | forbidden_drinks | ip07_fdf_2026 p.16 | Les boissons ne doivent jamais être alcoolisées ni gazeuses. |  | 0 |
| 677 | forbidden_water_sources | ip07_fdf_2026 p.16 | Il est interdit de boire de l'eau provenant des citernes ou des ruisseaux. |  | 0 |
| 678 | max_preventive_hydration | ip07_fdf_2026 p.16 | L'hyperhydratation préventive en saison estivale doit être pratiquée à hauteur de 3 litres par jour. |  | 0 |
| 679 | min_drinkage_daily | ip07_fdf_2026 p.16 | Tout personnel engagé dans un feu de forêt doit absorber au moins 5 litres de liquide par jour. |  | 0 |
| 680 | radio_channel_exclusivity | ip07_fdf_2026 p.16 | Les fréquences radio doivent être utilisées exclusivement pour les relations qui leur sont affectées. |  | 0 |
| 681 | ab_e_priority_contact | ip07_fdf_2026 p.17 | La prise en compte radio rapide des avions bombardiers d'eau (ABE) doit rester une priorité pour le COS. |  | 0 |
| 682 | air_ground_frequency_list | ip07_fdf_2026 p.17 | Les seules fréquences autorisées pour les communications air/sol sont les canaux analogiques 18, 23 et 35. |  | 0 |
| 683 | aircraft_power_off_threshold | ip07_fdf_2026 p.17 | La mise hors tension d'une ligne à 400 000 V peut nécessiter plusieurs heures. |  | 0 |
| 684 | ground_wire_tension_assumption | ip07_fdf_2026 p.17 | Tout câble au sol doit être considéré comme étant sous tension tant que la coupure n'est pas obtenue ou confirmée. |  | 0 |
| 685 | isolator_count_threshold | ip07_fdf_2026 p.17 | Une ligne électrique est classée comme ligne d'exploitation si elle supporte 3 isolateurs ou moins, et comme ligne de transport si elle en supporte plus de 3. |  | 0 |
| 686 | safety_distance_power_off | ip07_fdf_2026 p.17 | Une distance de sécurité de 5 mètres à 10 mètres doit être conservée par rapport aux lignes électriques. |  | 0 |
| 687 | voltage_threshold_rte_enedis | ip07_fdf_2026 p.17 | Les lignes électriques sont gérées par RTE si la tension est supérieure ou égale à 42 000 V, et par Enedis si elle est inférieure à 42 000 V. |  | 2 |
| 688 | route_high_speed_circulation_cut | ip07_fdf_2026 p.18 | Le COS doit demander la coupure de circulation sur une voie autoroutière ou routière à grande vitesse. |  | 0 |
| 689 | sncf_interface_creation | ip07_fdf_2026 p.18 | Le chef des opérations de secours (COS) doit obtenir la confirmation du CODIS 26 et de la SNCF avant d'autoriser toute intervention sur une voie ferrée. |  | 0 |
| 690 | sncf_rail_crossing_procedure | ip07_fdf_2026 p.18 | Les véhicules doivent être placés entièrement sous les rails dans le ballast pour permettre le passage. |  | 0 |
| 691 | sncf_water_mist_warning | ip07_fdf_2026 p.18 | Les risques de brouillard d'eau et d'amorçage d'arc persistent même lorsque le courant de traction est coupé. |  | 0 |
| 692 | waste_collection_principle | ip07_fdf_2026 p.19 | La gestion des déchets est une préoccupation obligatoire pour tous les personnels lors de toutes les interventions. |  | 0 |
| 693 | water_reserve_recovery | ip07_fdf_2026 p.19 | Récupérer toutes les réserves d'eau inutilisées à la fin de l'intervention. |  | 0 |
| 694 | water_source_priority | ip07_fdf_2026 p.19 | Privilégier la prélevation dans le milieu naturel sur les réseaux d'eau potable. |  | 0 |
| 695 | codis_preventif_emplacement | ip07_fdf_2026 p.22 | Les positionnements des GIFF/UIFF/MIL doivent être effectués sur le terrain plutôt que dans les CIS. |  | 0 |
| 696 | codis_26_initial_engagement | ip07_fdf_2026 p.27 | L'engagement initial d'une intervention feux de forêts en Drome doit inclure 2 CCFM du secteur concerné. |  | 0 |
| 697 | codis_26_reinforcement_threshold | ip07_fdf_2026 p.27 | Lorsque l'intervention nécessite l'engagement de plus de 3 GIFF. |  | 0 |
| 698 | protection_populations_priorite | ip07_fdf_2026 p.27 | La protection des personnes est la priorité. |  | 0 |
| 699 | disff_composition_ce_disff | ip07_fdf_2026 p.29 | Un détachement de 1 VTDISFF comprend 4 spécialistes dont au moins 1 CE DISFF. |  | 0 |
| 700 | disff_composition_ce_disff_plus | ip07_fdf_2026 p.29 | Un détachement de 2ème VT DISFF comprend 4 spécialistes dont au moins 1 CE DISFF et 1 cadre DISFF. |  | 0 |
| 701 | disff_declenchement_condition | ip07_fdf_2026 p.29 | Le détachement du DISFF est déclenché dès la confirmation d'un feu de forêt important caractérisé par la constitution de plusieurs GIFF. |  | 1 |
| 702 | disff_role_great_length | ip07_fdf_2026 p.29 | Le DISFF parifie l'extinction à la suite du travail des moyens aériens. |  | 0 |
| 703 | disff_role_surveillance_accident | ip07_fdf_2026 p.29 | Le DISFF surveille le bon déroulement de la manœuvre commando. |  | 0 |
| 704 | disff_role_hbel_dragon | ip07_fdf_2026 p.30 | Le DISFF organise la zone de travail avec un HBEL ou Dragon. |  | 0 |
| 705 | pelicandrome_min_effectif | ip07_fdf_2026 p.30 | L'activation du pélicandrome nécessite un effectif minimum de 3 SP. |  | 0 |
| 706 | pelicandrome_access_badge | ip07_fdf_2026 p.31 | Les spécialistes PEL doivent disposer d'un badge d'accès individuel pour l'aéroport de Valence Chabeuil. |  | 0 |
| 707 | pelicandrome_personnel_aptitude | ip07_fdf_2026 p.31 | Uniquement les personnels recyclés avec une liste d'aptitude opérationnelle valide peuvent armer le pélicandrome. |  | 0 |
| 708 | pelicandrome_presence_avitaillement | ip07_fdf_2026 p.31 | Les équipiers PELICANDROME doivent rester physiquement présents sur l'aéroport pendant toute la durée de l'activation. |  | 0 |
| 709 | pelicandrome_water_supply_issue | ip07_fdf_2026 p.31 | En cas de problème de réalimentation en eau de la citerne, il faut informer le syndicat intercommunal des eaux de la plaine de Valence. |  | 0 |
| 710 | gincff_availability_duration | ip07_fdf_2026 p.36 | Le personnel d'un groupe incendie feux de forêts (GINCFF) engagé doit garantir une disponibilité continue. |  | 1 |
| 711 | gincff_depart_priority | ip07_fdf_2026 p.36 | Le groupe incendie feux de forêts (GINCFF) le plus proche doit être mis en mouvement. |  | 0 |
| 712 | gincff_engagement_criteria | ip07_fdf_2026 p.36 | Un groupe incendie feux de forêts (GINCFF) doit être engagé par le CODIS 26 sur demande du COZ. |  | 0 |
| 713 | gincff_equipment_handover | ip07_fdf_2026 p.36 | Le chef de salle opérationnelle doit remettre au chef GINCFF EXTRA la sacoche colonne extra et le matériel prévu à cet effet. |  | 0 |
| 714 | fpt_contact_protocol | ip07_fdf_2026 p.37 | Les modalités de contact avec le département bénéficiaire doivent être indiquées par le COZ. |  | 0 |
| 715 | fpt_equipment_compliance | ip07_fdf_2026 p.37 | Le chef GINCFF et son adjoint doivent être équipés d'un portatif analogique avec chargeur. |  | 0 |
| 716 | fpt_positioning_safety | ip07_fdf_2026 p.37 | Le positionnement des véhicules polyvalents de surveillance et d'intervention (VPSI) doit éviter les zones à végétation haute. |  | 0 |
| 717 | vpsi_agress_qualifications | ip07_fdf_2026 p.37 | Le chef d'agrès d'un véhicule polyvalent de surveillance et d'intervention (VPSI) doit être titulaire du FDF2. |  | 0 |
| 718 | vpsi_driver_qualifications | ip07_fdf_2026 p.37 | Le conducteur d'un véhicule polyvalent de surveillance et d'intervention (VPSI) doit être titulaire du permis B et du FDF1. |  | 0 |
| 719 | preservation_traces_indices | ip07_fdf_2026 p.38 | Il est impératif de préserver le maximum d'éléments indicateurs sur le départ de feu initial et sa zone de développement primaire. |  | 0 |
| 720 | gpcc_composition_formation | ip07_fdf_2026 p.40 | Un groupe poste de commandement de colonne (GPCC) doit comporter au minimum un officier de commandement et de planification tactique (OCOPCTAC) et un conducteur |  | 1 |
| 721 | gpcc_composition_renseignement | ip07_fdf_2026 p.40 | La fonction renseignement au sein d'un GPCC doit être assurée par un chef de groupe FDF3 ou un chef de colonne FDF4. |  | 0 |
| 722 | gpcc_engagement_condition | ip07_fdf_2026 p.40 | La fonction PC de site est assurée par le PCS26/07 basé au CIS Etoile sauf si ce dernier est déjà mobilisé sur une autre intervention. |  | 0 |
| 723 | aero_authorisation_largage | ip07_fdf_2026 p.41 | L'officier Aéro doit transmettre les obstacles, les objectifs du COS et autoriser les largages. |  | 0 |
| 724 | aero_communication_abe_analogique | ip07_fdf_2026 p.41 | L'officier Aéro doit impérativement disposer d'un moyen analogique pour communiquer avec les ABE. |  | 0 |
| 725 | aero_contact_prioritaire_drone | ip07_fdf_2026 p.41 | L'officier Aéro est le contact prioritaire du télépilote drone. |  | 0 |
| 726 | aero_designation_cos | ip07_fdf_2026 p.41 | Le COS désigne l'officier Aéro. |  | 0 |
| 727 | aero_uv_aer_3_requirement | ip07_fdf_2026 p.41 | Un aéronef embarquant un officier Aéro doit posséder l'UV AER 3. |  | 0 |
| 728 | gpcc_composition_moyens | ip07_fdf_2026 p.41 | La fonction moyens au sein d'un GPCC doit être assurée par un chef de groupe FDF3. |  | 0 |
| 729 | gpcc_composition_pt | ip07_fdf_2026 p.41 | Un GPCC doit inclure un chef de groupe FDF3 pour la fonction point de transit (PT). |  | 0 |
| 730 | gpcc_composition_sig | ip07_fdf_2026 p.41 | L'astreinte du système d'information géographique (SIG) doit être présente dans tout GPCC. |  | 0 |
| 731 | gpcc_upgrade_codis | ip07_fdf_2026 p.41 | Le CODIS 26 doit engager les cadres nécessaires pour un armement optimal d'un GPCS selon l'instruction permanente GSO 01. |  | 0 |
| 732 | gpcc_upgrade_condition | ip07_fdf_2026 p.41 | Le passage d'un GPCC à un GPCS est déclenché sur demande du COS lorsque l'opération monte en puissance. |  | 0 |
| 733 | gpcc_upgrade_onf | ip07_fdf_2026 p.41 | Il est possible de solliciter l'astreinte ONF pour renforcer la fonction anticipation dans un PCS. |  | 0 |
| 734 | alerte_rouge_transmission | ip07_fdf_2026 p.43 | Le CODIS doit transmettre un message d'ALERTE ROUGE au COZ Sud sur demande du commandant des opérations de secours. |  | 0 |
| 735 | gaa_approach_contact | ip07_fdf_2026 p.43 | À l'approche du feu, les avions doivent prendre contact avec le COS. |  | 0 |
| 736 | gaa_contact_protocol | ip07_fdf_2026 p.43 | Un avion ayant détecté un feu naissant doit prendre contact avec le CODIS. |  | 0 |
| 737 | gaa_decision_authority | ip07_fdf_2026 p.43 | Le pilote conserve l'autorité de décision pour le largage si aucune équipe au sol n'est présente. |  | 0 |
| 738 | annulation_demande_inutile | ip07_fdf_2026 p.44 | Lorsqu'une demande de renforts aériens s'avère inutile, son annulation doit être immédiate. |  | 0 |
| 739 | autorisation_largage_2 | ip07_fdf_2026 p.44 | Aucun largage ne peut être effectué sans autorisation de largage. |  | 0 |
| 740 | confiance_aero_fdf4 | ip07_fdf_2026 p.44 | Un contact radio clair doit s'établir entre l'officier AERO et les avions bombardiers d'eau pour attester que le personnel est à l'abri. |  | 0 |
| 741 | frequence_air_sol_veille | ip07_fdf_2026 p.44 | Les fréquences radio Air/Sol analogiques 18, 23 et 35 doivent impérativement être veillées dès qu'elles sont attribuées par le COZ. |  | 0 |
| 742 | largage_sans_assurance | ip07_fdf_2026 p.44 | Les avions ne procéderont pas au largage si les pilotes n'ont pas l'assurance que les troupes au sol se sont protégées. |  | 1 |
| 743 | message_alerte_rouge_contenu | ip07_fdf_2026 p.44 | Le message d'ALERTE ROUGE doit contenir la localisation exacte, l'importance (superficie, relief, végétation, violence, cinétique), les potentialités et enjeux  |  | 1 |
| 744 | bdiff_eu_compliance | ip07_fdf_2026 p.72 | Les données incendies doivent être renseignées pour être compatibles avec les besoins de l'Union Européenne. |  | 0 |
| 745 | bdiff_foiret_surface | ip07_fdf_2026 p.72 | Pour un feu de forêt, la surface d'intervention ne doit inclure que les zones situées en forêt. |  | 0 |
| 746 | bdiff_forest_entry | ip07_fdf_2026 p.72 | La saisie BDIFF pour les feux de forêt doit être effectuée au fil de l'eau. |  | 0 |
| 747 | bdiff_general_scope | ip07_fdf_2026 p.72 | Toute intervention d'un Service d'Incendie et de Secours dans un incendie doit être intégrée à la BDIFF. |  | 0 |
| 748 | bdiff_other_entry | ip07_fdf_2026 p.72 | La saisie BDIFF pour les autres feux d'espaces naturels doit être effectuée en masse. |  | 0 |
| 749 | bdiff_prevention_data | ip07_fdf_2026 p.72 | Il doit être disposé de données pour le suivi des politiques publiques de prévention et de lutte contre les incendies. |  | 0 |
| 750 | bdiff_public_access | ip07_fdf_2026 p.72 | L'ensemble des données incendies doit être mis à disposition du public et des services de l'Etat. |  | 0 |
| 751 | bdiff_other_spaces | ip07_fdf_2026 p.73 | Les feux d'autres espaces naturels concernent les surfaces naturelles hors forêt. |  | 0 |
| 752 | access_level_weather_correlation | ip07_fdf_2026 p.86 | Il existe une correspondance entre le niveau météorologique et le niveau d'accès. |  | 0 |
| 753 | codis_morane_grp_260_exception | ip07_fdf_2026 p.88 | La liaison CODIS 26 – MORANE 26 sur la GRP 260 est autorisée uniquement pour un vol à basse altitude inférieur à 300 pieds et hors transit à pleine vitesse. |  | 0 |
| 754 | mir_11_21_field_presence | ip07_fdf_2026 p.88 | Les MIR 11 et 21 doivent rester sur le terrain avec le chef du GIFF. |  | 0 |
| 755 | mir_12_22_cis_retention | ip07_fdf_2026 p.88 | Si les centres sont fortement sollicités durant la saison, les CCF des MIR 12 ou 22 peuvent rester en CIS. |  | 0 |
| 756 | mission_report_deadline | ip07_fdf_2026 p.88 | Le compte-rendu de mission doit être transmis dans un délai maximal de deux semaines après le retour du détachement. |  | 1 |
| 757 | vpsi_conductor_qualification | ip07_fdf_2026 p.88 | Le conducteur du VPSI doit posséder un COD2 VL. |  | 0 |
| 758 | fpt_positioning_risk | ip07_fdf_2026 p.89 | Les GINCFF doivent faire preuve de vigilance concernant le positionnement des FPT car leurs échappements peuvent générer un départ d'incendie si les engins sont |  | 0 |
| 759 | giff_3_units_preventive | ip07_fdf_2026 p.89 | L'UIFF est utilisé comme moyen préventif en complément des GIFF et du GIL. |  | 0 |
| 760 | giff_threshold_3_units | ip07_fdf_2026 p.89 | Le dispositif préventif est activé par le GIL lorsque l'évaluation des dangers conduit à mobiliser 3 GIFF ou plus. |  | 0 |
| 761 | mir_distance_principle | ip07_fdf_2026 p.89 | Il n'existe plus le principe interdisant l'éloignement des MIR au-delà de 15 km. |  | 0 |
| 762 | threshold_ocr_cellule_feu | ip07_fdf_2026 p.90 | Le seuil de déclenchement de l'OCR est défini dans la cellule feu. |  | 1 |
| 763 | cf_faisabilite_sante | les-feux-tactiques p.2 | Le cadre feux tactiques doit renoncer à proposer une opération de contre-feu si les conditions ne sont pas favorables. |  | 0 |
| 764 | niveau_1_vitesse_inf | GDO-Feux-Forets-Espace p.60 | Le niveau de puissance est classé très faible lorsque la vitesse de propagation du feu est inférieure à 400 mètres par heure. |  | 3 |
| 765 | niveau_2_vitesse_inf | GDO-Feux-Forets-Espace p.60 | Le niveau de puissance est classé faible lorsque la vitesse de propagation du feu se situe entre 400 et 800 mètres par heure. |  | 2 |
| 766 | niveau_3_vitesse_inf | GDO-Feux-Forets-Espace p.60 | Le niveau de puissance est classé moyen lorsque la vitesse de propagation du feu se situe entre 800 et 1200 mètres par heure. |  | 1 |
| 767 | niveau_4_vitesse_inf | GDO-Feux-Forets-Espace p.60 | Le niveau de puissance est classé élevé lorsque la vitesse de propagation du feu se situe entre 1200 et 1800 mètres par heure. |  | 1 |
| 768 | surface_fire_crop_state_factor | GDO-Feux-Forets-Espace p.66 | L'état de la récolte, sèche ou verte, influence le développement du sinistre. |  | 1 |
| 769 | surface_fire_obstacle_factor | GDO-Feux-Forets-Espace p.66 | La présence d'obstacles au vent influence le développement du sinistre. |  | 1 |
| 770 | duree_repas_personnel | GDO-Feux-Forets-Espace p.88 | Le personnel doit prendre au calme au moins un repas chaud toutes les 24 heures lors des opérations de longue durée. |  | 1 |
| 771 | distance_sapeurs_pompiers_enedis | GDO-Feux-Forets-Espace p.89 | Les sapeurs-pompiers ne doivent pas s'approcher de moins de 3 mètres des ouvrages ENEDIS lors d'une mise hors tension. |  | 1 |
| 772 | duree_consignation_ouvrage | GDO-Feux-Forets-Espace p.89 | La consignation de l'ouvrage doit durer plusieurs heures pour assurer la protection des personnes et des ouvrages. |  | 2 |
| 773 | renforts_medical | GDO-Feux-Forets-Espace p.137 | Les demandes de renforts extérieurs peuvent inclure des éléments d'assistance médicale. |  | 1 |
| 774 | escape_route_to_engine | GTO-Lutte-Feux-Forets- p.42 | Définir un itinéraire de repli vers l'engin. |  | 1 |
| 775 | giff_passive_defense_square | GTO-Lutte-Feux-Forets- p.55 | Le chef de groupe doit vérifier si l'emplacement est suffisant et suffisamment pyrorésistant. |  | 1 |
| 776 | eg_pipe_division_interval | GTO-Lutte-Feux-Forets- p.85 | Une division doit être intercalée tous les 80 mètres. |  | 1 |
| 777 | tactique_methode_brulage | GTO-Lutte-Feux-Forets- p.103 | Le brûlage tactique consiste à allumer un feu secondaire ancré sur une zone servant d'appui face à un front de feu en développement. |  | 1 |
| 778 | tactique_methode_contra_feu | GTO-Lutte-Feux-Forets- p.103 | Le contre-feu consiste à allumer un feu secondaire face au front de feu en développement. |  | 1 |
| 779 | flight_time_limit_2days | Guide-emploi-moyens-ae p.20 | La durée totale de vol ne doit pas dépasser 16 heures sur deux jours. |  | 1 |
| 780 | flight_time_limit_3days | Guide-emploi-moyens-ae p.20 | La durée totale de vol ne doit pas dépasser 20 heures sur trois jours. |  | 1 |
| 781 | canadair_fuel_type | Guide-emploi-moyens-ae p.21 | Le carburant doit être du type JET A1 ou TRØ. |  | 1 |
| 782 | heures_vol_limite_2_jours | Guide-emploi-moyens-ae p.24 | La durée totale de vol ne doit pas dépasser 16 heures sur deux jours. |  | 1 |
| 783 | heures_vol_limite_3_jours | Guide-emploi-moyens-ae p.24 | La durée totale de vol ne doit pas dépasser 20 heures sur trois jours. |  | 1 |
| 784 | altitude_vol_min | Guide-emploi-moyens-ae p.29 | L'altitude de vol est fixée à 100 pieds. |  | 1 |
| 785 | rendement_eau_surface | Guide-emploi-moyens-ae p.29 | Le rendement en surface pour l'eau est de 12 %. |  | 1 |
| 786 | rendement_eau_volume | Guide-emploi-moyens-ae p.29 | Le rendement en volume pour l'eau est de 30,3 %. |  | 1 |
| 787 | rendement_retardant_surface | Guide-emploi-moyens-ae p.29 | Le rendement en surface pour le retardant est de 30,4 %. |  | 1 |
| 788 | rendement_retardant_volume | Guide-emploi-moyens-ae p.29 | Le rendement en volume pour le retardant est de 51,3 %. |  | 1 |
| 789 | vitesse_vol_max | Guide-emploi-moyens-ae p.29 | La vitesse de vol est fixée à 120 nœuds. |  | 1 |
| 790 | altitude_operatoire_min | Guide-emploi-moyens-ae p.33 | L'altitude de vol opérationnelle est fixée à 150 pieds. |  | 1 |
| 791 | vitesse_operatoire_max | Guide-emploi-moyens-ae p.33 | La vitesse de vol opérationnelle est fixée à 125 nœuds. |  | 1 |
| 792 | altitude_vol_min_2 | Guide-emploi-moyens-ae p.37 | L'altitude de vol est fixée à 150 pieds. |  | 1 |
| 793 | vitesse_vol_max_2 | Guide-emploi-moyens-ae p.37 | La vitesse de vol est fixée à 125 nœuds. |  | 1 |
| 794 | volume_largue_total | Guide-emploi-moyens-ae p.37 | Le volume total de charge larguée est de 6 300 litres. |  | 1 |
| 795 | autonomie_maximale | Guide-emploi-moyens-ae p.38 | L'autonomie maximale est de 2 heures. |  | 1 |
| 796 | autonomie_operationnelle | Guide-emploi-moyens-ae p.38 | L'autonomie opérationnelle est de 1 heure 30. |  | 1 |
| 797 | capacite_emport_material | Guide-emploi-moyens-ae p.38 | La capacité d'emport interne en matériel est de 500 kg. |  | 1 |
| 798 | vitesse_moyens_aeriens | Guide-emploi-moyens-ae p.38 | La vitesse des moyens aériens est de 180 km/h. |  | 2 |
| 799 | distance_elevation_accompagne | Guide-emploi-moyens-ae p.41 | Lors d'une intervention accompagnée, la distance d'éloignement doit être supérieure à 70 nautiques. |  | 1 |
| 800 | distance_elevation_cote | Guide-emploi-moyens-ae p.41 | La distance d'éloignement de la côte est de 70 nautiques. |  | 1 |
| 801 | distance_elevation_objectif | Guide-emploi-moyens-ae p.41 | La distance d'éloignement sur objectif est de 70 nautiques. |  | 1 |
| 802 | maintenance_periodique | Guide-emploi-moyens-ae p.41 | La visite périodique de maintenance doit être effectuée toutes les 25 heures de vol. |  | 1 |
| 803 | plafond_min_vol_jour | Guide-emploi-moyens-ae p.41 | Le vol de jour doit se faire hors nuages. |  | 2 |
| 804 | plafond_min_vol_nuit | Guide-emploi-moyens-ae p.41 | Le plafond minimal pour le vol de nuit est de 4 000 mètres en visibilité et de 450 mètres en hauteur. |  | 2 |
| 805 | visibilite_min_vol_jour | Guide-emploi-moyens-ae p.41 | La visibilité minimale pour le vol de jour est de 800 mètres. |  | 2 |
| 806 | capacite_emport_material_2 | Guide-emploi-moyens-ae p.42 | La capacité d'emport interne en matériel est de 250 kilogrammes. |  | 1 |
| 807 | capacite_treuil | Guide-emploi-moyens-ae p.42 | La capacité du treuil est de 272 kilogrammes. |  | 1 |
| 808 | charge_emlingue_max | Guide-emploi-moyens-ae p.42 | La charge maximum à l'élingue est de 900 kilogrammes. |  | 1 |
| 809 | carburant_type | Guide-emploi-moyens-ae p.43 | Le carburant doit être du type Jet A1 ou TRØ. |  | 1 |
| 810 | visibilite_min_vol_jour_2 | Guide-emploi-moyens-ae p.43 | La visibilité minimale pour le vol de jour n'est pas spécifiée numériquement dans ce document. |  | 2 |
| 811 | vol_nuit_plafond_min | Guide-emploi-moyens-ae p.43 | Le vol de nuit est limité à un plafond minimum de 4 000 mètres et une visibilité minimale de 450 mètres. |  | 1 |
| 812 | autonomie_maximale_2 | Guide-emploi-moyens-ae p.44 | L'autonomie maximale est de jusqu'à 6 heures. |  | 1 |
| 813 | autonomie_operationnelle_2 | Guide-emploi-moyens-ae p.44 | L'autonomie opérationnelle est de 2 heures et 15 minutes. |  | 1 |
| 814 | capacite_emport_matiere | Guide-emploi-moyens-ae p.44 | La capacité d'emport interne en matériel est de 1 500 kg. |  | 1 |
| 815 | equipage_composition | Guide-emploi-moyens-ae p.44 | L'équipage doit être composé de 2 pilotes et 1 mécanicien navigant. |  | 1 |
| 816 | eau_largeur_minimale | Guide-emploi-moyens-ae p.46 | La largeur minimale requise pour la zone à contrôler sur un plan d'eau est de 100 mètres. |  | 1 |
| 817 | puma_tow_front_distance | Guide-emploi-moyens-ae p.46 | Pour le remorquage en mer, un remorqueur doit être positionné sur l'avant à une distance de 30 mètres. |  | 2 |
| 818 | landing_area_dimensions | Guide-emploi-moyens-ae p.49 | Les aires de poser doivent avoir des dimensions minimales de 30 mètres sur 30 mètres. |  | 1 |
| 819 | wind_cross_21kmh | Guide-emploi-moyens-ae p.57 | Le vent traversier ne doit pas dépasser 12 nœuds. |  | 2 |
| 820 | altitude_threshold | Guide-emploi-moyens-ae p.74 | La hauteur est de 40 mètres. |  | 1 |
| 821 | geometry_d_1000m | Guide-emploi-moyens-ae p.74 | Lorsque d vaut 1 000 mètres, a doit valoir 400 mètres et b doit valoir 900 mètres. |  | 3 |
| 822 | geometry_d_800m | Guide-emploi-moyens-ae p.74 | Lorsque d vaut 800 mètres, a doit valoir 300 mètres et b doit valoir 700 mètres. |  | 2 |
| 823 | geometry_d_900m | Guide-emploi-moyens-ae p.74 | Lorsque d vaut 900 mètres, a doit valoir 350 mètres et b doit valoir 800 mètres. |  | 1 |
| 824 | gaar_relay_potential_c130 | Guide-emploi-moyens-ae p.75 | Le potentiel de l'avion C130 Hercules (du décollage à l'atterrissage) est de 3 heures et 30 minutes. |  | 1 |
| 825 | gaar_relay_potential_canadair | Guide-emploi-moyens-ae p.75 | Le potentiel de l'avion CL 415 Canadair (du décollage à l'atterrissage) est de 2 heures et 30 minutes. |  | 1 |
| 826 | gaar_relay_potential_fokker | Guide-emploi-moyens-ae p.75 | Le potentiel de l'avion F27 Fokker (du décollage à l'atterrissage) est de 3 heures. |  | 2 |
| 827 | gaar_relay_potential_tracker | Guide-emploi-moyens-ae p.75 | Le potentiel de l'avion S2F Tracker (du décollage à l'atterrissage) est de 2 heures et 30 minutes. |  | 1 |
| 828 | aero_officer_authorization | Guide-emploi-moyens-ae p.110 | L'officier aéro doit donner l'autorisation de largage. |  | 1 |
| 829 | aero_officer_safety_weather | Guide-emploi-moyens-ae p.110 | L'officier aéro doit renseigner sur la météo locale, notamment le vent au sol. |  | 3 |
| 830 | eau_debit_minimale | dfci_guide_var_complet p.31 | Le réseau de distribution d'eau doit garantir un débit minimum de 17 litres par seconde. |  | 1 |
| 831 | eau_pression_minimale | dfci_guide_var_complet p.31 | La pression d'alimentation des poteaux d'incendie doit être d'au moins 1 bar. |  | 1 |
| 832 | group_leader_actions_anticipation | ip07_fdf_2026 p.11 | Le chef de groupe doit anticiper les actions à réaliser. |  | 1 |
| 833 | group_leader_actions_vehicle_clustering | ip07_fdf_2026 p.11 | Le chef de groupe doit regrouper ses engins au plus serré. |  | 1 |
| 834 | disff_role_lisiere_difficile | ip07_fdf_2026 p.29 | Le DISFF traite les lisières difficiles d'accès. |  | 1 |
| 835 | disff_role_soutien_hydraulique | ip07_fdf_2026 p.29 | Le DISFF assure un soutien hydraulique. |  | 1 |
| 836 | vpsi_assignment_rochegude | ip07_fdf_2026 p.88 | Un VPSI doit être affecté au CIS Rochegude. |  | 1 |
