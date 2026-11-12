# Rule cards: draft schema (proposal, not yet in doc 05)

Goal: turn doctrine passages into atomic, reviewable cards whose `when` clause is
matched against Situation Object fields, so retrieval is partly deterministic and
every recommendation can cite `card_id` + page.

## Schema

```yaml
id: ege_flashover_conditions        # stable slug; citation_id derives from it
status: draft | reviewed            # only `reviewed` cards reach the LLM
source: {file, page, section, quote}  # quote <= 2 sentences, verbatim
kind: principle | threshold | procedure | definition
applies_to: [thalweg, weather_event, ridge, exposure]   # Finding.kind values
when:                                # evaluated by code on the Situation Object; all must hold
  - {path: weather.hourly[*].temp_c, op: ">", value: 35}
  - {path: weather.hourly[*].rh_pct, op: "<", value: 30}
  - {path: fuel.head_path_classes,   op: "any_in", value: [shrub_garrigue, forest_conifer]}
  - {path: terrain.thalweg_crossings, op: "nonempty"}
statement: "…"                       # 1 sentence FR, paraphrase of the rule
action: "…"                          # what the rule asks the planner to do/consider
caveats: "…"                         # limits (e.g. "seuils indicatifs, pas des seuils de décision")
needs_local_data: []                 # e.g. [pei, dfci_tracks] when card cannot be applied from national data
```

`when` fields reuse existing Situation paths and existing `config.yaml` thresholds
(`rh_low_pct: 30`, `chimney_slope_deg: 25`). A card threshold that differs from
`config.yaml` must be a conscious decision, not a second magic number.

## Example cards (from `GDO-Feux-Forets-Espaces-Naturels`)

Pages are PDF page indexes (1-based), verified by text search with rag_cards.

### 1. Flash-over conditions (threshold, directly numeric)
```yaml
id: ege_flashover_conditions
status: draft
source:
  file: GDO-Feux-Forets-Espaces-Naturels.pdf
  page: 79            # verified
  section: "Embrasement généralisé éclair (EGE)"
  quote: "Conditions favorisant le risque d'EGE : fortes températures (> à 35°C à l'ombre) ; vent faible ou peu prononcé (20 à 50km/h) ; taux d'hygrométrie inférieur à 30%."
kind: threshold
applies_to: [thalweg, weather_event]
when:
  - {path: weather.hourly[*].temp_c, op: ">", value: 35}
  - {path: weather.hourly[*].rh_pct, op: "<", value: 30}
  - {path: fuel.head_path_classes, op: "any_in", value: [shrub_garrigue, forest_conifer]}
statement: "Chaleur > 35 °C, humidité < 30 %, vent de 20 à 50 km/h et végétation de type garrigue/pin d'Alep favorisent l'embrasement généralisé éclair, surtout en fond de talweg ou sur versant opposé."
action: "Signaler le risque d'EGE sur les tronçons du front concernés; ne pas engager de personnels dans les talwegs concernés sans enjeu majeur."
caveats: "Liste de conditions favorisantes, pas un seuil de décision. Les classes de combustible du projet sont plus grossières que les espèces citées (romarin, ciste, chêne kermès)."
needs_local_data: []
```

### 2. No first-action exposure without major stake (principle)
```yaml
id: ege_no_exposure_without_stake
status: draft
source:
  file: GDO-Feux-Forets-Espaces-Naturels.pdf
  page: 79            # verified
  section: "Embrasement généralisé éclair (EGE)"
  quote: "En l'absence d'enjeu majeur (vie humaine, habitations directement menacée…), il convient de ne pas exposer en première action les personnels au sol et de renforcer le port des EPI."
kind: principle
applies_to: [thalweg, exposure]
when:
  - {path: findings[kind=thalweg], op: "nonempty"}
  - {path: findings[kind=exposure].eta_min, op: "none_within_min", value: 60}   # no exposed site soon
statement: "Sans enjeu majeur menacé, ne pas exposer les personnels au sol en première action dans un contexte à risque d'EGE."
action: "Proposer un traitement par l'aval/les flancs ou par moyens aériens avant tout engagement dans le talweg."
caveats: "Le seuil de 60 min est un choix du projet à valider avec un praticien, pas dans le GDO."
needs_local_data: []
```

### 3. Escape route and refuge zone (procedure, no numbers)
```yaml
id: safety_escape_route_defined
status: draft
source:
  file: GDO-Feux-Forets-Espaces-Naturels.pdf
  page: 84            # verified
  section: "La sécurité individuelle"
  quote: "…de définir un chemin et une zone de repli en cas de difficulté ; d'observer l'évolution du feu pour éviter de se retrouver piégé."
kind: procedure
applies_to: [dead_end, single_access, road_cut]
when:
  - {path: access.dead_ends_affected, op: "nonempty"}
statement: "Tout engagement exige un itinéraire et une zone de repli définis à l'avance."
action: "Pour chaque secteur d'engagement en voie sans issue ou à accès unique, vérifier qu'un repli existe avant que le front coupe l'accès; sinon déconseiller l'engagement."
caveats: "Le GDO donne le principe, pas de distances ni de délais. Les délais viennent de l'ETA calculé."
needs_local_data: []
```

## What these examples show

- Card 1 contradicts one claim in the earlier audit: the GDO does contain numeric
  fire-behaviour conditions (temp, RH, wind, fuel, relief). They are conditions, not
  safety distances, and map directly onto `weather.hourly` and `fuel` fields.
- Card 3 is why national doctrine alone stays generic: the principle is sound,
  the specifics (where is the refuge, how long to retreat) must come from
  code or local data.
- Card 2 needed a project-chosen threshold (60 min). Cards will force these choices
  into the open instead of leaving them inside an LLM prompt.

## Next steps (when you agree with the schema)

1. Check pages in the PDF for these three cards and mark them `reviewed`.
2. Draft cards for the other 9 trigger rules in `rules.yaml`; mark the ones the GDO cannot support.
3. Build a small loader that evaluates `when` against `situation.json` and returns matched cards,
   with raw-chunk retrieval as fallback. This changes `DoctrinePassage` (doc 05), so decide first.
