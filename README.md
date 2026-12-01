# Assistant Cellule de Planification — Feux de Forêts (Wildfire Planning Cell Assistant)

Outil d'aide à la décision tactique pour officier analyste en cellule de planification (PC de colonne / feux tactiques) des sapeurs-pompiers de France.

---

## 1. Description du système

L'application transforme une série temporelle de polygones de propagation d'incendie (ex. simulation Prométhée, FARSITE ou cellules de crise) en un **Objet de Situation Opérationnelle** déterministe (`situation.json`) comprenant :
1. **Cinétique et propagation** : vitesses de tête (ROS), direction de propagation, accélérations et ralentissements.
2. **Surfaces ToA (Time-of-Arrival)** : calcul continu des délais d'atteinte (ETA) en tout point.
3. **Analyses des enjeux (Exposition)** : interfaces habitat-forêt (WUI), établissements recevant du public (ERP, écoles, hôpitaux) et calcul des fenêtres d'évacuation préventives.
4. **Analyses d'accès et voies de circulation** : routes coupées par le feu, voies sans issue / culs-de-sac menacés, zones habitées à accès unique.
5. **Topographie et combustibles** : passages de thalwegs (effet de cheminée avec alignement au vent), passages de crêtes, ruptures de continuité du combustible.
6. **Météorologie dynamique** : intégration Open-Meteo, calcul d'indices de sécheresse, bascules soudaines de vent, pics de rafales, heure de coucher du soleil.
7. **Ressources hydrauliques** : points d'eau proches des flancs (< 500 m), détection des zones en déficit d'alimentation (> 1 000 m).
8. **Dangers particuliers** : lignes électriques haute tension, postes de transformation, conduites et dépôts d'hydrocarbures.
9. **Doctrine et RAG (GDO / GTO)** : moteur de déclenchement (*trigger engine*) interrogeant la base vectorielle des guides de doctrine opérationnelle et rattachant des citations vérifiées `[D#]`.
10. **Note opérationnelle SAOIECL et Chat tactique** : génération de briefs en français militaire/sécurité civile et module de questions-réponses avec focalisation spatiale.

---

## 2. Démarrage rapide (Quickstart)

### Prérequis
- Python 3.11 (`.venv`), Node.js ≥ 20, Ollama (`ollama serve`) avec `qwen2.5:7b-instruct`
- Accès au NAS `//nas70b642` pour la construction des caches (une seule fois par département)

### 1. Construire les caches d'un département (une fois)
```bash
.\.venv\Scripts\python.exe -m cell.cli build-cache --dept 11      # Aude ; --step dem|fuel|osm|graph|wui pour une seule étape
```

### 2. Construire l'interface et lancer l'application
```bash
cd frontend && npm install && npm run build && cd ..
set HF_HUB_OFFLINE=1
.\.venv\Scripts\python.exe -m uvicorn cell.api.app:app --host 127.0.0.1 --port 8001
```
Ouvrir `http://127.0.0.1:8001` : l'API et l'interface sont servies par le même processus
(documentation OpenAPI : `/docs`). Un seul processus peut ouvrir la base Qdrant de la doctrine.

### Développement de l'interface
```bash
cd frontend && npm run dev     # http://localhost:5173, proxy vers l'API sur :8001
```

### Utilisation
1. **Sinistres** (en-tête) → *Nouveau sinistre* : fichier de polygones, département, **date et heure t0** (pour la météo réelle) et durée simulée.
2. La carte affiche l'imagerie satellite IGN, les périmètres du feu par tranche de 30 min et les couches
   (bâtiments et routes colorés selon l'heure d'arrivée du feu, sites sensibles, eau, lignes électriques, combustible, pente…).
   Le curseur de temps anime la propagation. Cliquer sur la carte donne l'heure d'arrivée et permet de poser une question ciblée.
3. Onglets : **Constats** (priorisés), **Note SAOIECL** (génération, édition, export), **Questions** (chat doctrinal).

---

## 3. Outils CLI

```bash
# Afficher la configuration effective et son hash déterministe
python -m cell.cli show-config

# Calculer l'ETA en un point pour un fichier de polygones
python -m cell.cli demo-eta fixtures/real/rebaute_real_inHeight_MNH_mean.geojson --lon 2.67 --lat 43.10

# Construire la situation complète pour un incident
python -m cell.cli build <incident_id>
```

---

## 4. Mesures et métriques de validation (M-1 à M-4)

| Métrique | Spécification | Résultat mesuré | Statut |
|---|---|---|---|
| **M-1** | Précision de l'ETA sur feu circulaire analytique à vitesse constante | Erreur ≤ 1 cellule de grille (25 m) | **0.2 cell** (Conforme) |
| **M-2** | Chargement, validation et construction sur les 235 polygones réels de Rebaute (Aude) | Durée ≤ 60 s | **21.78 s** (Conforme) |
| **M-3** | Génération de la note SAOIECL avec citations doctrinales `[D#]` | Durée ≤ 90 s, toutes citations valides | **Conforme** (Vérifié) |
| **M-4** | Chiffres inventés dans les notes ou le chat (hallucinations numériques) | 0 chiffre hors contexte | **0 hallucination** (Conforme) |

---

## 5. Résolution des questions ouvertes (Q-1 à Q-5)

- **Q-1 (Gabarit de note)** : Format réglementaire français SAOIECL implémenté (Situation, Anticipation, Objectifs, Idée de manœuvre, Exécution, Commandement, Logistique).
- **Q-2 (Formats des polygones)** : Détection automatique des formats GeoJSON, GPKG, Shapefile zippé ; sémantiques cumulatives ou front détectées et réparées automatiquement.
- **Q-3 (Seuils de configuration)** : Tous les seuils centralisés dans `config.yaml` sans aucun nombre magique dans le code.
- **Q-4 (RAG)** : Index `rag_cards` du dépôt (in-process ou service `rag_service`) ; `rag.enabled: false` signale la doctrine comme indisponible ; `FakeRetriever` réservé aux tests.
- **Q-5 (Incendie de Rebaute)** : 235 étapes sur 12 heures intégrées dans `fixtures/real/rebaute_real_inHeight_MNH_mean.geojson`.

---

## 6. Tests automatisés

Pour lancer l'ensemble de la suite de tests unitaires et d'intégration :
```bash
.\.venv\Scripts\python.exe -m pytest -v
```
Tous les tests s'exécutent en local sans nécessiter de GPU ni de connexion réseau.
