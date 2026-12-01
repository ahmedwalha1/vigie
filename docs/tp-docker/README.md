# TP Docker guidé : conteneuriser Vigie

Ce TP part de zéro. Il n'y a **ni quiz ni trous à remplir** : chaque partie vous donne le fichier complet à créer, explique chaque ligne et chaque commande, dit à quoi s'attendre et quoi faire quand ça ne marche pas. À la fin, une seule commande (`docker compose up`) lance toute l'application.

## Ce qui a été vérifié, et ce qui ne l'a pas été

J'ai construit et lancé moi-même ces fichiers sur votre machine pour que le TP soit exact :

| Vérifié (exécuté) | Non vérifié |
|---|---|
| construction des 3 images (backend, RAG, frontend) | téléchargement des modèles `qwen2.5:7b-instruct` et `qwen3.5:4b` (seul `qwen3-embedding:0.6b` a été téléchargé) |
| PostgreSQL + backend : inscription, compte visible dans la base | génération complète d'une note SAOIECL dans le conteneur |
| frontend nginx → backend → RAG : l'incident Ribaute apparaît, 8 cartes de doctrine reviennent | le montage du NAS (`//nas70b642/...`) dans Docker |
| Ollama dans Docker avec le GPU : `healthy`, 1,9 Go de VRAM utilisés pendant une recherche | un `docker compose up` unique de toute la pile d'un coup |
| `docker compose config` sur le fichier final | |

Deux vrais défauts ont été trouvés **en testant** et sont déjà corrigés dans les fichiers du TP : une bibliothèque système manquante (`libexpat1`, partie 2) et une dépendance absente de `pyproject.toml` (`python-multipart`, que j'ai ajoutée). Vous verrez où et pourquoi.

> Les fichiers testés se trouvent dans `docs/tp-docker/reference/`. **Tapez-les vous-même** en suivant le TP (c'est ainsi qu'on apprend). Si quelque chose ne marche pas, comparez votre fichier au fichier de référence avec : `fc docs\tp-docker\reference\backend.Dockerfile docker\backend.Dockerfile`.

## Avant de commencer

- **Utilisez PowerShell** (pas Git Bash) pour tout le TP. Git Bash transforme les chemins qui commencent par `/` (`/app` devient `C:/Program Files/Git/app`) et casse les commandes Docker.
- Le caractère `` ` `` (accent grave) en fin de ligne PowerShell signifie « la commande continue sur la ligne suivante ».
- Vous avez déjà d'autres projets Docker (`save_costs_app`, `openrag`). Ce TP les laisse tranquilles : tout ce que vous créez commence par `vigie`. **N'exécutez jamais `docker system prune`** : il supprimerait aussi des ressources de vos autres projets.
- Espace disque : prévoyez environ 25 Go (images, modèles). L'image `ollama/ollama` seule pèse 8,5 Go.

## L'architecture que vous allez construire

```
navigateur ──► frontend (nginx)  ──► backend (FastAPI :8001) ──► db (PostgreSQL)  comptes
   :8080          │ /auth /incidents        │
                  │ /config /health         ├──► rag (FastAPI :8002) ──► ollama (GPU)   embedding, rerank
                  │                         └──────────────────────────► ollama         rédaction de la note
                  └─ fichiers de l'interface
```

| Conteneur | Image | Rôle | Port interne | Où vivent ses données |
|---|---|---|---|---|
| `db` | `postgres:16-alpine` (officielle) | comptes utilisateurs | 5432 | volume `pgdata` |
| `ollama` | `ollama/ollama` (officielle) | modèles de langage, GPU | 11434 | volume `ollama-models` |
| `rag` | **la vôtre** | recherche de doctrine, cartes | 8002 | dans l'image (index en lecture seule) |
| `backend` | **la vôtre** | API, calculs, notes | 8001 | dossier `data/` (incidents, caches) |
| `frontend` | **la vôtre** | interface + proxy vers le backend | 80 (publié sur **8080**) | rien |

## Le code est déjà prêt pour les conteneurs

Ces variables d'environnement pilotent l'application (déjà codées, rien à modifier) :

| Variable | Rôle | Valeur dans le TP |
|---|---|---|
| `DATABASE_URL` | si elle est définie, les comptes vont dans PostgreSQL au lieu de `data/users.json` | `postgresql://vigie:<mot de passe>@db:5432/vigie` |
| `RAG_URL` | le backend appelle le service RAG au lieu de l'importer | `http://rag:8002` |
| `OLLAMA_URL` | adresse d'Ollama (backend et RAG) | `http://ollama:11434` |
| `CELL_DATA_DIR` | dossier des données du backend | `/data` |
| `CELL_PATH_PREFIX_MAP` | traduit les chemins Windows de `config.yaml` (optionnel, pour le NAS) | `//nas70b642/data=/nas;D:/osm=/osm` |

## Le parcours

| # | Partie | Vous obtenez |
|---|---|---|
| 0 | [Les concepts et l'installation](00-concepts.md) | le vocabulaire, Docker et le GPU vérifiés |
| 1 | [La base de données](01-postgres.md) | PostgreSQL qui garde ses données |
| 2 | [Le backend](02-backend.md) | votre première image, construite et lancée |
| 3 | [Le service RAG](03-rag.md) | le moteur de doctrine dans son conteneur |
| 4 | [Le frontend](04-frontend.md) | l'interface dans nginx, accessible sur le port 8080 |
| 5 | [Ollama et le GPU](05-ollama.md) | les modèles dans un conteneur |
| 6 | [Docker Compose](06-compose.md) | tout dans un seul fichier |
| 7 | [Configuration et secrets](07-secrets.md) | savoir ce qui va où |
| 8 | [Sauvegarder et livrer](08-livrer.md) | une image exportable, une base sauvegardée |
| 9 | [Dépannage](09-depannage.md) | quoi faire quand ça casse |

Comptez une séance pour les parties 0 à 3, une pour 4 à 6, une pour 7 à 9. Les téléchargements (images, modèles) sont la partie la plus longue.

## Critère de réussite

```powershell
docker compose down
docker compose up -d --build
```

puis dans le navigateur, http://localhost:8080 : créer un compte, ouvrir l'incident Ribaute, voir l'onglet **Doctrine** rempli, générer la note SAOIECL.

## Aide-mémoire

| Je veux… | Commande |
|---|---|
| voir les conteneurs (même arrêtés) | `docker ps -a` |
| lire les logs d'un conteneur | `docker logs -f NOM` |
| entrer dans un conteneur | `docker exec -it NOM sh` |
| construire une image | `docker build -f docker/X.Dockerfile -t NOM:dev .` |
| supprimer un conteneur | `docker rm -f NOM` |
| voir les volumes / images | `docker volume ls` / `docker images` |
| tout avec Compose | `docker compose up -d --build` / `logs -f SERVICE` / `ps` / `down` |
