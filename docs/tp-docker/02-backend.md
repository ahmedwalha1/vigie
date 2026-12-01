# Partie 2 : le backend

**Objectif :** écrire votre premier Dockerfile, construire l'image du backend, la lancer, et voir un compte créé dans PostgreSQL.

Vous allez créer **3 fichiers** dans un nouveau dossier `docker/` à la racine du projet (`D:\DATA\stage_dete\docker\`) :

```
docker/backend.requirements.txt
docker/backend.Dockerfile.dockerignore
docker/backend.Dockerfile
```

Travaillez toujours depuis la racine du projet :

```powershell
cd D:\DATA\stage_dete
mkdir docker
```

## Ce que le backend a besoin dans son image

J'ai vérifié dans le code ce que le backend lit au démarrage et à l'exécution :

| Il lit | Où | Dans l'image ? |
|---|---|---|
| le code Python | `cell/` | oui |
| `config.yaml`, `rules.yaml` | à la racine, par un chemin **relatif** | oui |
| `config/fuel_mapping.yaml` | dossier `config/` | oui |
| les logos du rapport Word | `frontend/public/brand/` (le code calcule le chemin depuis `cell/export/report.py`) | oui, **au même emplacement relatif** |
| les incidents, caches, comptes | `CELL_DATA_DIR` | **non** : ils vivent dans un volume |
| `rag_cards/` (l'index de doctrine) | seulement si le RAG tourne dans le processus | **non** : le backend appellera le service RAG par le réseau |

## Fichier 1 : `docker/backend.requirements.txt`

La liste des bibliothèques Python à installer. Créez le fichier avec exactement ce contenu :

```
pydantic>=2.0
pyyaml>=6.0
click>=8.0
geopandas>=0.14.0
shapely>=2.0.0
rasterio>=1.3.0
pyproj>=3.6.0
numpy>=1.24.0
scipy>=1.11.0
igraph>=0.11.0
httpx>=0.27.0
fastapi>=0.110.0
uvicorn>=0.28.0
python-docx>=1.1.0
matplotlib>=3.8.0
pillow>=10.0.0
psycopg[binary]>=3.1
python-multipart>=0.0.9
```

C'est la section `dependencies` de `pyproject.toml`, plus deux ajouts : `psycopg` (pilote PostgreSQL) et `python-multipart` (nécessaire pour recevoir des fichiers envoyés depuis un formulaire ; sans lui FastAPI refuse de démarrer, et je l'ai ajouté aussi à `pyproject.toml` car il y manquait).

**Pourquoi un fichier séparé au lieu de `pip install .` ?** À cause du cache de Docker : ce fichier ne change que quand vous changez de bibliothèque. Avec `pip install .`, pip aurait besoin de tout le code source, et chaque modification d'une ligne de code réinstallerait tout (3 minutes).

**Astuce :** `>=` accepte toute version plus récente. Pour une application livrée, on « fige » les versions exactes avec `pip freeze` afin que deux builds à six mois d'écart donnent la même image. Ici, on garde `>=` pour la simplicité.

## Fichier 2 : `docker/backend.Dockerfile.dockerignore`

La liste de ce qu'on **n'envoie pas** à Docker au moment du build :

```
.git
.venv
data
docs
tests
fixtures
node_modules
frontend/node_modules
frontend/dist
rag_cards
rag_service
**/__pycache__
*.egg-info
```

Pourquoi : `data/` pèse 1,8 Go, `.venv` et `node_modules` aussi sont énormes, et rien de tout cela n'a sa place dans l'image. Sans ce fichier, Docker afficherait `transferring context: 1.8GB` et le build mettrait des minutes avant même de commencer.

**Le nom est important :** quand on construit avec `-f docker/backend.Dockerfile`, Docker (BuildKit) cherche d'abord `docker/backend.Dockerfile.dockerignore`. Cela permet d'avoir un ignore **différent par image** (le service RAG, lui, a besoin de `rag_cards` que le backend exclut). Si ce fichier n'existe pas, Docker utilise un `.dockerignore` à la racine, qu'on n'a pas ici.

## Fichier 3 : `docker/backend.Dockerfile`

```dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*

COPY docker/backend.requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY cell ./cell
COPY config.yaml rules.yaml ./
COPY config ./config
COPY frontend/public/brand ./frontend/public/brand

RUN useradd --create-home vigie \
    && mkdir /data \
    && chown vigie /data
USER vigie
ENV CELL_DATA_DIR=/data
VOLUME /data

EXPOSE 8001
CMD ["python", "-m", "uvicorn", "cell.api.app:app", "--host", "0.0.0.0", "--port", "8001"]
```

### Explication, ligne par ligne

| Ligne | Ce qu'elle fait, et pourquoi |
|---|---|
| `FROM python:3.11-slim` | image de départ : Linux (Debian) + Python 3.11. `slim` = version allégée (~120 Mo au lieu de ~1 Go). Le projet exige Python 3.11 ou plus. Toute image part d'une autre ; c'est une chaîne. |
| `ENV PYTHONDONTWRITEBYTECODE=1` | Python n'écrit pas de fichiers `.pyc` (inutiles dans une image). |
| `ENV PYTHONUNBUFFERED=1` | Python écrit ses messages tout de suite. Sans cela, `docker logs` n'afficherait rien avant que le tampon ne se remplisse : vous croiriez à une panne. |
| `WORKDIR /app` | crée le dossier `/app` et s'y place. Toutes les lignes suivantes (`COPY`, `RUN`, `CMD`) partent de ce dossier. **Important :** le backend lit `config.yaml` par chemin relatif ; il faut donc le lancer depuis le dossier qui le contient. |
| `RUN apt-get update && apt-get install ... libexpat1` | installe une bibliothèque **système** Linux. Voir l'encadré ci-dessous. |
| `COPY docker/backend.requirements.txt ./requirements.txt` | copie un fichier de votre machine vers `/app/requirements.txt` dans l'image. Chemin source : relatif à la racine du projet (le « contexte »). |
| `RUN pip install --no-cache-dir -r requirements.txt` | installe les bibliothèques. `--no-cache-dir` évite de garder les fichiers téléchargés (l'image reste plus petite). |
| `COPY cell ./cell` | copie le **code**. Placé **après** les dépendances : voir « le cache » plus bas. |
| `COPY config.yaml rules.yaml ./` | copie les deux fichiers de configuration à la racine de `/app`. |
| `COPY config ./config` | copie le dossier `config/`. |
| `COPY frontend/public/brand ./frontend/public/brand` | copie les logos Word au chemin attendu par le code. |
| `RUN useradd --create-home vigie && mkdir /data && chown vigie /data` | crée un utilisateur **sans privilèges** `vigie`, crée le dossier des données et lui en donne la propriété. Par défaut un conteneur tourne en `root` ; si quelqu'un exploite une faille, il aurait tous les droits dans le conteneur. |
| `USER vigie` | toutes les lignes suivantes, et le programme final, s'exécutent sous cet utilisateur. |
| `ENV CELL_DATA_DIR=/data` | dit à l'application où écrire ses données (c'est la variable que lit `cell/config.py`). |
| `VOLUME /data` | déclare que `/data` est destiné à un volume. Docker en crée un anonyme par défaut si vous n'en montez pas ; en pratique on monte le sien avec `-v`. |
| `EXPOSE 8001` | **documentation** : « ce programme écoute sur 8001 ». Cela **ne publie pas** le port. C'est `-p` au lancement qui le fait. |
| `CMD [...]` | la commande qui démarre le conteneur. Forme en liste (« exec ») : Docker lance directement Python, ce qui permet un arrêt propre avec `docker stop`. `--host 0.0.0.0` : écouter toutes les interfaces. Avec `127.0.0.1`, personne hors du conteneur ne pourrait joindre le service. |

> **Encadré : pourquoi `libexpat1` ?**
> En testant ce TP, la première image construite **sans erreur** mais le conteneur plantait au démarrage avec :
> `ImportError: libexpat.so.1: cannot open shared object file: No such file or directory`.
> La bibliothèque géospatiale `rasterio` a besoin d'une bibliothèque système (`libexpat`) que l'image `slim` n'a pas. **Règle à retenir :** une erreur `ImportError ... .so` qui parle d'un fichier `.so` manquant veut dire « il manque un paquet système » ; on l'ajoute avec `apt-get install`.
> `--no-install-recommends` évite d'installer des paquets facultatifs ; `rm -rf /var/lib/apt/lists/*` supprime les listes de paquets téléchargées, qui ne servent plus et alourdissent l'image. On enchaîne le tout avec `&&` **dans un seul `RUN`** : une seule couche, et le nettoyage supprime vraiment les fichiers de cette couche.

> **Encadré : le cache des couches, en pratique**
> L'ordre est volontaire : image → système → dépendances → code. Quand vous modifierez un fichier dans `cell/`, Docker réutilisera tout jusqu'au `COPY cell`, et ne refera que cette étape et les suivantes (une seconde). Si vous aviez copié le code avant `pip install`, chaque modification déclencherait 3 minutes de réinstallation.

## Construire l'image

Depuis la racine du projet, dans PowerShell :

```powershell
docker build -f docker/backend.Dockerfile -t vigie-backend:dev .
```

| Morceau | Signification |
|---|---|
| `docker build` | construit une image |
| `-f docker/backend.Dockerfile` | quel Dockerfile utiliser (il n'est pas à la racine) |
| `-t vigie-backend:dev` | donne le nom `vigie-backend` et le tag `dev` à l'image |
| `.` | le **contexte** : le dossier envoyé à Docker (la racine du projet). Les chemins des `COPY` sont relatifs à lui. **Ne l'oubliez pas :** sans ce point, c'est une erreur. |

**Durée :** environ **3 à 4 minutes** la première fois (téléchargement de l'image Python et de toutes les bibliothèques). C'est normal. Les builds suivants, sans changement, durent quelques secondes.

Docker affiche chaque étape numérotée (`#5 [4/9] RUN pip install...`). Les étapes réutilisées indiquent `CACHED`. Quand c'est fini :

```powershell
docker images vigie-backend
```

Vous devez voir une image d'environ **1,18 Go**. C'est gros, et c'est normal : GeoPandas, rasterio, scipy et matplotlib pèsent lourd.

**Voir le cache à l'œuvre :** relancez la même commande `docker build`. Toutes les étapes affichent `CACHED` et cela prend 2 secondes. Puis ajoutez un espace dans un fichier de `cell/`, relancez : seules les lignes à partir de `COPY cell` sont refaites.

**Pour voir ce qui pèse dans l'image :** `docker history vigie-backend:dev` liste les couches et leur taille.

## Lancer le backend

Assurez-vous que `vigie-db` tourne (`docker ps`) et que la variable `$PG` existe dans cette fenêtre PowerShell (partie 1, étape 2).

```powershell
docker run -d --name vigie-backend `
  --network vigie-net --network-alias backend `
  -p 8001:8001 `
  -e DATABASE_URL="postgresql://vigie:${PG}@db:5432/vigie" `
  -v vigie-data:/data `
  vigie-backend:dev
```

| Morceau | Signification |
|---|---|
| `-p 8001:8001` | **publie** un port : `port de votre PC : port du conteneur`. Le premier nombre est celui que vous tapez dans le navigateur. |
| `-e DATABASE_URL=...` | l'URL de la base, au format `postgresql://utilisateur:motdepasse@hôte:port/nomdelabase`. L'hôte est **`db`**, le nom du réseau de la partie 1. Elle active le stockage des comptes dans PostgreSQL. |
| `-v vigie-data:/data` | un volume pour les données du backend (incidents, secret de session…). |
| `--network-alias backend` | le nom sous lequel le frontend le joindra (partie 4). |

## Vérifier

```powershell
docker logs vigie-backend
```

Vous devez lire `Uvicorn running on http://0.0.0.0:8001`. Puis :

```powershell
Invoke-RestMethod http://localhost:8001/health
```

`Invoke-RestMethod` est la commande PowerShell pour appeler une API et afficher le JSON. Résultat attendu : `status: ok`. Les champs `ollama_reachable : False` et `rag_loaded` ne sont **pas encore significatifs** : on n'a branché ni Ollama ni le RAG. Ignorez-les.

Créez un compte, **dans la base** :

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8001/auth/register `
  -ContentType "application/json" `
  -Body (@{ username = "demo@example.org"; password = "MotDePasse123" } | ConvertTo-Json)
```

- `-Method Post` : une requête qui envoie des données ;
- `-ContentType` : dit au serveur que le corps est du JSON ;
- `-Body (@{...} | ConvertTo-Json)` : construit le JSON proprement, sans les ennuis de guillemets que PowerShell pose avec `curl`.

Réponse attendue : `username : demo@example.org`. Maintenant, regardez dans la base :

```powershell
docker exec vigie-db psql -U vigie -d vigie -c "SELECT username, left(hash, 14) AS debut_du_hash FROM users;"
```

Vous voyez votre compte, et le mot de passe stocké sous forme de **hash** (`scrypt$...`, impossible à relire). C'est la preuve que le backend, dans son conteneur, parle à PostgreSQL, dans le sien, par le nom `db`.

## Si ça ne marche pas

| Message | Cause |
|---|---|
| `docker: ... port is already allocated` | un autre programme utilise déjà 8001. Changez le premier nombre : `-p 8011:8001`, et utilisez 8011. |
| `Conflict. The container name "/vigie-backend" is already in use` | un conteneur du même nom existe déjà : `docker rm -f vigie-backend`, puis relancez. |
| `ImportError: libexpat.so.1` | la ligne `apt-get install ... libexpat1` manque. |
| `Form data requires "python-multipart"` | cette ligne manque dans `backend.requirements.txt`. |
| `docker logs` est vide, `docker ps` ne montre plus le conteneur | il s'est arrêté : `docker ps -a` montre son état, `docker logs vigie-backend` l'erreur. |
| `could not translate host name "db"` | `vigie-db` n'est pas sur le réseau `vigie-net` avec l'alias `db` (revoyez la partie 1). |

## Ce que vous savez maintenant

- Un Dockerfile se lit de haut en bas ; chaque ligne est une couche mise en cache.
- On met d'abord les dépendances, puis le code.
- `-p` publie un port, `EXPOSE` ne fait que documenter.
- Entre conteneurs, l'hôte est un **nom** (`db`), jamais `127.0.0.1`.
- Le `.dockerignore` n'est pas un détail : il évite d'envoyer 1,8 Go à chaque build.

Laissez `vigie-backend` et `vigie-db` tourner. Suite : [Partie 3, le service RAG](03-rag.md).
