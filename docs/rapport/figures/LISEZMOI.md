# Images du rapport

Déposez chaque image ici sous le nom indiqué, en `.png`, `.jpg` ou `.pdf`. Elle remplace automatiquement le cadre
« Image à insérer » au prochain compilage : aucune modification du `.tex` n'est nécessaire.

Les six schémas (`chaine-commandement`, `gantt`, `cas-utilisation`, `architecture`, `ingestion`, `docker`) sont
générés en PDF par `python docs/rapport/figures/src/diagrams.py` ; modifier le script puis le relancer pour les changer
(les semaines du Gantt sont en haut du script). Les 6 captures `ecran-*.png` viennent de l'application (incident de Ribaute, fenêtre 1280–1600 px). Restent à fournir : les 5 logos.

| Fichier | Contenu attendu | Où |
|---|---|---|
| `logo-ecole` | Logo de l'école | Page de garde |
| `logo-climate-innov` | Logo de Climate Innov Digital | Page de garde, chapitre 1 |
| `logo-secufire-action` | Logo SecuFire Action | Chapitre 1 |
| `logo-flood-action` | Logo Flood Action | Chapitre 1 |
| `logo-ensemble-pour-la-foret` | Logo Ensemble pour la Forêt | Chapitre 1 |
| `chaine-commandement` | Schéma : simulation → assistant → cellule de planification → COS | Chapitre 1 |
| `gantt` | Diagramme de Gantt du stage (4 phases) | Chapitre 1 |
| `cas-utilisation` | Diagramme de cas d'utilisation (UML) | Chapitre 2 |
| `architecture` | Architecture générale : incident → couches → analyses → situation → règles → doctrine → LLM → interface/exports | Chapitre 3 |
| `ingestion` | Chaîne d'ingestion : PDF → pages → filtrage → sections → passages → index | Chapitre 4 |
| `ecran-incidents` | Capture : liste des incidents / nouvel incident | Chapitre 5 |
| `ecran-carte` | Capture : carte de Ribaute, couches, curseur temporel | Chapitre 5 |
| `ecran-constats` | Capture : onglet Constats | Chapitre 5 |
| `ecran-note` | Capture : note SAOIECL générée | Chapitre 5 |
| `ecran-chat` | Capture : question ciblée sur une zone | Chapitre 5 |
| `ecran-doctrine` | Capture : onglet Doctrine (fiches évaluées) | Chapitre 5 |
| `docker` | Schéma des conteneurs (nginx, backend, RAG, PostgreSQL, Ollama) | Chapitre 5 |
