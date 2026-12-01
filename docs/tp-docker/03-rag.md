# Partie 3 : le service RAG

**Objectif :** mettre le moteur de doctrine dans sa propre image, avec son index dedans, puis brancher le backend dessus.

## Ce qu'est ce service

Le « moteur RAG » est le code de `rag_cards/` : il cherche dans 4 614 passages de doctrine (la recherche hybride + le rerank) et calcule quelles cartes de doctrine s'appliquent à une situation. Pour en faire un service, j'ai écrit `rag_service/app.py`, une petite API FastAPI avec trois routes :

| Route | Rôle |
|---|---|
| `GET /health` | « suis-je prêt ? » : nombre de passages chargés, Ollama joignable ou non |
| `POST /search` | cherche des passages de doctrine pour une question (appelle Ollama pour l'embedding et le rerank) |
| `POST /cards` | calcule les cartes applicables à une situation (calcul pur, sans modèle) |

Le backend appelle ce service avec `RAG_URL`. C'est la raison pour laquelle l'image du backend ne contient ni l'index, ni numpy.

## Ce qu'on met dans l'image, et pourquoi

Le service lit l'index de recherche, qui se trouve dans `rag_cards/work/`. Ce dossier est dans le `.gitignore` (il n'est pas dans Git), mais il est bien sur votre disque, et `docker build` lit **votre disque**, pas Git. J'ai mesuré ce qui est utile à l'exécution :

| Il lit | Dossier | Taille | Dans l'image ? |
|---|---|---|---|
| l'index de recherche | `rag_cards/work/index/` | ~105 Mo | oui |
| les pages (pour les acronymes) | `rag_cards/work/pages/` | ~10 Mo | oui |
| les sections | `rag_cards/work/sections/` | ~5 Mo | oui |
| les cartes | `rag_cards/cards/*.yaml` | ~3 Mo | oui |
| le vocabulaire | `rag_cards/vocabulary.yaml` | petit | oui |
| `candidates`, `chunks`, `index_ctx`, `context.jsonl`, `eval/`, `tests/` | | | **non** : outils de fabrication, pas utiles pour répondre |

**Choix fait : l'index est embarqué dans l'image.**
- Avantage : l'image est autonome. La version du code et la version de l'index sont liées, et un `docker load` sur une autre machine suffit pour tout avoir.
- Inconvénient : l'image pèse plus (≈ 860 Mo) et il faut la reconstruire si l'index change.
- L'alternative serait de le mettre dans un volume : image plus légère, mais dépendante d'un dossier externe à gérer. Pour une application qu'on veut livrer, embarquer est plus sûr.

Conséquence à connaître : comme `work/` n'est pas dans Git, **quelqu'un qui clone le dépôt ne peut pas construire cette image** tant qu'il n'a pas régénéré l'index (`python -m rag_cards.cli index`). C'est pourquoi on livre l'image elle-même (partie 8).

## Fichier 1 : `docker/rag.requirements.txt`

```
fastapi>=0.110.0
uvicorn>=0.28.0
numpy>=1.24.0
httpx>=0.27.0
pyyaml>=6.0
pydantic>=2.0
pymupdf
```

`pymupdf` peut surprendre : le service ne lit aucun PDF. Mais `rag_cards/search.py` importe `pdf_pages.py`, qui commence par `import pymupdf`. Sans lui, le service plante à l'import. (Ce n'est pas élégant, mais retirer cette dépendance demanderait de modifier le code ; on la garde.)

## Fichier 2 : `docker/rag.Dockerfile.dockerignore`

```
.git
.venv
data
docs
tests
fixtures
cell
frontend
node_modules
**/__pycache__
*.egg-info
rag_cards/eval
rag_cards/tests
rag_cards/work/candidates
rag_cards/work/chunks
rag_cards/work/index_ctx
rag_cards/work/context.jsonl
```

C'est l'inverse du fichier du backend : ici on **exclut `cell` et `frontend`** (inutiles) et on **garde `rag_cards`** (sauf les parties de fabrication).

## Fichier 3 : `docker/rag.Dockerfile`

```dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OLLAMA_URL=http://ollama:11434

WORKDIR /app

COPY docker/rag.requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY rag_cards ./rag_cards
COPY rag_service ./rag_service

RUN useradd --create-home vigie
USER vigie

EXPOSE 8002
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8002/health')"
CMD ["python", "-m", "uvicorn", "rag_service.app:app", "--host", "0.0.0.0", "--port", "8002"]
```

La structure est celle du backend. Ce qui change :

| Ligne | Explication |
|---|---|
| `ENV OLLAMA_URL=http://ollama:11434` | valeur **par défaut** de l'adresse d'Ollama. On pourra la surcharger au lancement avec `-e`. Elle est lue par `rag_cards/search.py`. |
| `COPY rag_cards ./rag_cards` et `COPY rag_service ./rag_service` | deux dossiers frères ; l'application est démarrée depuis `/app`, donc `rag_cards` et `rag_service` sont importables. |
| pas de `libexpat1` | ce service n'utilise pas rasterio. N'installez que ce dont chaque image a besoin. |
| `HEALTHCHECK` | voir ci-dessous. |
| port **8002** | le port du RAG (le backend, lui, est sur 8001). |

### Le HEALTHCHECK

Un conteneur « démarré » n'est pas forcément « prêt ». Le RAG, par exemple, met plusieurs secondes à charger son index. `HEALTHCHECK` dit à Docker comment tester si le service **répond vraiment** :

| Option | Sens |
|---|---|
| `--interval=15s` | tester toutes les 15 secondes |
| `--timeout=5s` | si la réponse met plus de 5 secondes, c'est un échec |
| `--start-period=60s` | pendant 60 secondes après le démarrage, les échecs ne comptent pas (le temps de charger l'index) |
| `--retries=3` | 3 échecs de suite → le conteneur passe `unhealthy` |

La commande testée est `python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8002/health')"`. Pourquoi Python et pas `curl` ? Parce que l'image `python:3.11-slim` **n'a pas curl**, mais elle a Python. Ici on utilise bien `127.0.0.1` : c'est le conteneur qui se teste **lui-même**, donc c'est correct. Docker affiche ensuite `(healthy)` à côté du statut dans `docker ps`. Compose s'en servira (partie 6) pour attendre le RAG avant de lancer le backend.

## Construire et vérifier le contenu de l'image

```powershell
docker build -f docker/rag.Dockerfile -t vigie-rag:dev .
```

Durée : 1 à 3 minutes (pymupdf et numpy sont assez gros). Ensuite, **vérifiez que l'index est bien dedans** en lançant une commande Python jetable dans l'image :

```powershell
docker run --rm vigie-rag:dev python -c "from rag_cards import search; print(len(search.load()[0]), 'passages')"
```

Ici on ne lance pas le service : on remplace le `CMD` par notre propre commande (tout ce qui suit le nom de l'image). Résultat attendu : `4614 passages`. Si vous obtenez `FileNotFoundError`, votre `.dockerignore` a exclu `rag_cards/work/index` ou le `COPY` manque.

**Astuce :** `docker run --rm IMAGE commande` est la façon la plus rapide de poser une question à une image sans la démarrer en service. Vous pouvez aussi explorer : `docker run --rm -it vigie-rag:dev sh` ouvre un terminal dans l'image.

Taille attendue : `docker images vigie-rag` → environ 860 Mo.

## Lancer le service

```powershell
docker run -d --name vigie-rag `
  --network vigie-net --network-alias rag `
  vigie-rag:dev
```

On **ne publie pas** de port : seul le backend a besoin de l'appeler, par le réseau (`http://rag:8002`).

Attendez une minute, puis :

```powershell
docker ps
```

Le statut doit passer de `Up ... (health: starting)` à `Up ... (healthy)`. Pour interroger `/health` sans publier de port, utilisez un conteneur jetable branché au même réseau :

```powershell
docker run --rm --network vigie-net python:3.11-slim python -c "import urllib.request; print(urllib.request.urlopen('http://rag:8002/health').read().decode())"
```

Résultat : `{"status":"ok","chunks":4614,"ollama_reachable":false}`. `ollama_reachable: false` est normal (partie 5).

## Brancher le backend sur le RAG

Le backend de la partie 2 n'a pas `RAG_URL`. Supprimez-le et recréez-le avec les deux nouvelles variables. Le compte est dans la base, les données dans le volume : **rien n'est perdu**.

```powershell
docker rm -f vigie-backend

docker run -d --name vigie-backend `
  --network vigie-net --network-alias backend `
  -p 8001:8001 `
  -e DATABASE_URL="postgresql://vigie:${PG}@db:5432/vigie" `
  -e RAG_URL=http://rag:8002 `
  -e OLLAMA_URL=http://ollama:11434 `
  -v vigie-data:/data `
  vigie-backend:dev
```

Les deux nouvelles lignes : `RAG_URL` active le client HTTP vers le RAG ; `OLLAMA_URL` dit au backend où trouver Ollama (partie 5).

## Voir la doctrine arriver dans l'application

Le volume `vigie-data` est vide : il n'y a aucun incident. Copiez l'incident Ribaute depuis votre dossier `data/` dans le conteneur :

```powershell
docker cp data\incidents\5318b63e6f0449ef95c278127df1b8eb vigie-backend:/data/incidents/
```

`docker cp` copie des fichiers entre votre PC et un conteneur (dans les deux sens). Puis connectez-vous et demandez les cartes de doctrine :

```powershell
$id = "5318b63e6f0449ef95c278127df1b8eb"
$login = @{ username = "demo@example.org"; password = "MotDePasse123" } | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://localhost:8001/auth/login -ContentType "application/json" -Body $login -SessionVariable web | Out-Null

$r = Invoke-RestMethod -Uri "http://localhost:8001/incidents/$id/cards" -WebSession $web
$r.cards.Count
$r.cards | Select-Object citation_id, applies, statement | Format-Table -Wrap
```

- `-SessionVariable web` **garde le cookie de session** dans la variable `$web` ; `-WebSession $web` le renvoie à l'appel suivant. C'est ce qu'un navigateur fait automatiquement.
- Vous devez obtenir **8** cartes, dont 5 qui s'appliquent (humidité inférieure à 30 %, température supérieure à 30 °C…). Les mêmes que dans l'onglet Doctrine de l'application.

Le chemin parcouru par cette requête : PowerShell → backend (`/incidents/.../cards`) → RAG (`POST /cards`) → le résultat remonte. Vous venez de vérifier que **deux conteneurs coopèrent par le réseau**.

## Pour voir l'erreur classique (à faire une fois)

Recréez le backend avec `-e RAG_URL=http://127.0.0.1:8002` à la place, puis relancez la requête `/cards` : elle échoue (erreur `503`, « Doctrine indisponible »), et `docker logs vigie-backend` ou `Invoke-RestMethod` montre `Connection refused`. Dans le conteneur du backend, `127.0.0.1` est le backend lui-même. Remettez ensuite `http://rag:8002`. C'est l'erreur la plus fréquente de Docker ; la reconnaître vous fera gagner des heures.

## Si ça ne marche pas

| Symptôme | Cause |
|---|---|
| `ModuleNotFoundError: pymupdf` | absent de `rag.requirements.txt` |
| `FileNotFoundError` sur un fichier de `work/` | exclu à tort par le `.dockerignore` |
| le service reste `(health: starting)` plus de 2 minutes | `docker logs vigie-rag` : l'erreur est presque sûrement là |
| `cards` renvoie une erreur 503 | le RAG n'est pas sur le réseau, ou n'a pas l'alias `rag` |
| `/cards` renvoie une liste vide | l'incident n'a pas été copié dans `/data/incidents` |

## Ce que vous savez maintenant

- Choisir ce qu'on embarque dans une image (et ce qu'on exclut) est une décision, pas un réflexe.
- `HEALTHCHECK` distingue « démarré » de « prêt ».
- `docker run --rm IMAGE commande` interroge une image sans la lancer en service.
- Un service qu'on ne publie pas reste privé au réseau Docker.

Suite : [Partie 4, le frontend](04-frontend.md).
