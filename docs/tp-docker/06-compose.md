# Partie 6 : Docker Compose

**Objectif :** remplacer les cinq longues commandes `docker run` par **un fichier** qui décrit toute l'application, et la lancer d'un coup.

## Pourquoi Compose

Aux parties 1 à 5, vous avez tapé cinq `docker run` avec leurs options (réseau, alias, variables, volumes, ports). Ce n'est pas reproductible : une option oubliée et ça ne marche plus ; personne d'autre ne peut relancer la pile sans vos notes. **Docker Compose** décrit tout dans `docker-compose.yml`, et `docker compose up` fait le travail : il construit les images, crée le réseau, démarre les conteneurs dans le bon ordre.

Trois différences avec ce que vous faisiez :
- plus besoin de `docker network create` ni de `--network-alias` : Compose crée un réseau, et le **nom du service** devient automatiquement le nom réseau (`db`, `rag`, `backend`, `ollama`). C'est pourquoi les URL du TP (`http://rag:8002`) n'ont pas changé ;
- un service peut **attendre** qu'un autre soit « sain » (`healthy`) avant de démarrer ;
- une seule commande lance, arrête ou reconstruit l'ensemble.

## Étape 0 : arrêter la pile manuelle

Les conteneurs du TP manuel occupent les ports et les noms. Supprimez-les (les volumes **restent**) :

```powershell
docker rm -f vigie-frontend vigie-backend vigie-rag vigie-ollama vigie-db
```

Vérifiez que le volume des modèles est toujours là : `docker volume ls` doit lister `vigie-ollama`. On va s'en servir.

## Étape 1 : le fichier `.env`

Compose lit automatiquement un fichier `.env` placé à côté de `docker-compose.yml`. Créez `D:\DATA\stage_dete\.env` avec une seule ligne :

```
POSTGRES_PASSWORD=VigieTest2026Pass
```

(C'est un mot de passe de test, lettres et chiffres seulement.) Ce fichier ne doit **jamais** être commité : le `.gitignore` du projet l'ignore déjà (règle `.env*`). Vérifiez : `git check-ignore -v .env` doit afficher cette règle.

## Étape 2 : le fichier `docker-compose.yml`

À la racine du projet, créez `docker-compose.yml` :

```yaml
name: vigie

services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: vigie
      POSTGRES_DB: vigie
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U vigie -d vigie"]
      interval: 5s
      timeout: 3s
      retries: 10

  ollama:
    image: ollama/ollama
    restart: unless-stopped
    volumes:
      - ollama-models:/root/.ollama
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
    healthcheck:
      test: ["CMD", "ollama", "list"]
      interval: 10s
      timeout: 5s
      retries: 10

  rag:
    build:
      context: .
      dockerfile: docker/rag.Dockerfile
    image: vigie-rag:dev
    restart: unless-stopped
    environment:
      OLLAMA_URL: http://ollama:11434
    depends_on:
      ollama:
        condition: service_healthy

  backend:
    build:
      context: .
      dockerfile: docker/backend.Dockerfile
    image: vigie-backend:dev
    restart: unless-stopped
    environment:
      DATABASE_URL: postgresql://vigie:${POSTGRES_PASSWORD}@db:5432/vigie
      RAG_URL: http://rag:8002
      OLLAMA_URL: http://ollama:11434
      CELL_DATA_DIR: /data
    volumes:
      - ./data:/data
    depends_on:
      db:
        condition: service_healthy
      rag:
        condition: service_healthy

  frontend:
    build:
      context: .
      dockerfile: docker/frontend.Dockerfile
    image: vigie-frontend:dev
    restart: unless-stopped
    ports:
      - "8080:80"
    depends_on:
      - backend

volumes:
  pgdata:
  ollama-models:
    external: true
    name: vigie-ollama
```

**YAML :** l'indentation (deux espaces, jamais de tabulation) fait la structure. Une erreur de décalage est l'erreur n°1. `docker compose config` (plus bas) vous dit la ligne fautive.

### Lecture du fichier

**En-tête**

| Clé | Explication |
|---|---|
| `name: vigie` | nom du « projet ». Compose préfixe tout ce qu'il crée : réseau `vigie_default`, volume `vigie_pgdata`. Sans cette ligne, le nom serait celui du dossier (`stage_dete`). |
| `services:` | la liste des conteneurs. Chaque clé (`db`, `ollama`, `rag`, `backend`, `frontend`) est à la fois le nom du service **et son nom sur le réseau**. |

**Clés qu'on retrouve dans plusieurs services**

| Clé | Équivalent `docker run` | Explication |
|---|---|---|
| `image:` | l'argument image | l'image à utiliser. Avec `build:` en plus, c'est le **nom donné** à l'image construite. |
| `build:` `context: .` `dockerfile: docker/X.Dockerfile` | `docker build -f docker/X.Dockerfile .` | comment construire l'image : le dossier de contexte (`.` = racine du projet) et le Dockerfile. |
| `restart: unless-stopped` | `--restart unless-stopped` | Docker relance le conteneur s'il plante ou si l'ordinateur redémarre, sauf si vous l'avez arrêté vous-même. |
| `environment:` | les `-e` | les variables d'environnement. |
| `volumes:` | les `-v` | les volumes ou dossiers montés. |
| `ports:` | `-p` | les ports publiés. |
| `${POSTGRES_PASSWORD}` | | Compose remplace par la valeur lue dans `.env`. |

**`db`** : l'image officielle ; le mot de passe vient de `.env` ; `pgdata` est le volume. `healthcheck` utilise `pg_isready`, un outil fourni avec PostgreSQL qui répond « la base accepte les connexions ». `CMD-SHELL` exécute la commande dans un shell ; `interval`, `timeout`, `retries` : tester toutes les 5 s, échec si plus de 3 s, au plus 10 essais.

**`ollama`**

| Clé | Explication |
|---|---|
| `deploy.resources.reservations.devices` | l'équivalent de `--gpus all` : réserver tous les GPU NVIDIA. |
| `healthcheck: test: ["CMD", "ollama", "list"]` | Ollama est « sain » quand `ollama list` répond. Sans healthcheck, un autre service ne pourrait pas attendre Ollama. Forme `CMD` (liste) : la commande est lancée directement, sans shell. |
| `ollama-models` | le volume des modèles. Voir plus bas : il est déclaré « externe ». |

**`rag`** : `depends_on` avec `condition: service_healthy` signifie « ne démarre pas avant qu'Ollama soit sain ». Le `HEALTHCHECK` de l'image du RAG (partie 3) servira à son tour au backend.

**`backend`**

| Clé | Explication |
|---|---|
| `DATABASE_URL` | URL de la base ; le mot de passe est le même que celui de `db`, car les deux lisent `${POSTGRES_PASSWORD}`. |
| `RAG_URL`, `OLLAMA_URL` | les adresses des deux services, **par leurs noms**. |
| `./data:/data` | **montage de dossier** : le dossier `data/` de votre PC (avec vos vrais incidents et vos caches Aude/Var) est vu comme `/data` dans le conteneur. Différent d'un volume nommé : ici vous partagez un dossier réel. |
| `depends_on` (deux conditions) | démarre quand `db` **et** `rag` sont sains. |

À propos du `./data:/data` : c'est pratique pour le TP (vous voyez Ribaute tout de suite, sans copie), mais c'est un **choix** avec des coûts : le backend écrit dans votre dossier de travail (il y met par exemple `auth_secret`) ; sur Windows, l'accès à des fichiers partagés via WSL2 est plus lent qu'à un volume nommé. Pour une livraison à un tiers, on préférerait un volume nommé.

**`frontend`** : le seul service avec `ports`. `"8080:80"` : PC:conteneur. `depends_on: - backend` (forme courte) attend seulement que le backend soit **démarré**, pas sain (le backend n'a pas de healthcheck ; nginx tolère l'attente).

**`volumes:` (en bas)**

| Clé | Explication |
|---|---|
| `pgdata:` | un volume **géré par Compose** : créé automatiquement, nommé `vigie_pgdata`. |
| `ollama-models:` avec `external: true` et `name: vigie-ollama` | un volume **qui existe déjà**, que Compose n'a pas créé et **ne supprimera jamais**. C'est celui de la partie 5 : vous ne retéléchargez pas 8 Go de modèles. **Astuce de sécurité :** même `docker compose down -v` ne le supprime pas. Si le volume n'existait pas, `docker compose up` s'arrêterait avec une erreur ; vous le créeriez avec `docker volume create vigie-ollama`. |

## Étape 3 : valider avant de lancer

```powershell
docker compose config -q
```

`config` lit le fichier, remplace les variables et affiche le résultat final ; `-q` (quiet) n'affiche rien s'il n'y a pas d'erreur. Si le fichier est invalide (indentation, clé inconnue), c'est ici que vous le saurez, avec la ligne. Sans `-q`, vous voyez la version complète avec le mot de passe déjà remplacé : pratique pour vérifier, mais ne la collez jamais dans un message public.

## Étape 4 : lancer

```powershell
docker compose up -d --build
```

| Option | Sens |
|---|---|
| `up` | crée et démarre tout ce que décrit le fichier |
| `-d` | en arrière-plan |
| `--build` | reconstruit les images avant de démarrer (sans cela, Compose réutilise une image déjà construite, même si vous avez changé le code) |

Les images ont déjà été construites aux parties 2 à 4 : grâce au cache, `--build` prend quelques secondes. Ensuite Compose démarre dans l'ordre : `db` et `ollama` d'abord, puis `rag` (attend Ollama sain), puis `backend` (attend `db` et `rag` sains), puis `frontend`. Comptez **1 à 2 minutes** (chargement de l'index du RAG, qui est la part la plus longue). Suivez avec :

```powershell
docker compose ps
```

Vous attendez : `db` `healthy`, `ollama` `healthy`, `rag` `healthy`, `backend` et `frontend` `Up`. Tant que `rag` affiche `starting`, c'est que son index charge ; patientez.

**Vérification complète** : http://localhost:8080 → connexion (la base `vigie_pgdata` est neuve : **recréez un compte**) → incident Ribaute et incident Rebaute (tous deux viennent de votre dossier `data/`) → onglet Doctrine → générer la note.

## Les commandes de tous les jours

```powershell
docker compose ps                        # état de chaque service
docker compose logs -f backend           # suivre les logs d'un service (Ctrl+C pour quitter)
docker compose logs --tail 50 rag        # les 50 dernières lignes
docker compose exec backend sh           # un terminal dans le backend
docker compose restart backend           # redémarrer un service
docker compose up -d --build backend     # reconstruire et relancer UN service après une modification du code
docker compose stop                      # arrêter sans rien supprimer
docker compose start                     # redémarrer
docker compose down                      # arrêter ET supprimer les conteneurs et le réseau (volumes conservés)
```

> **Attention à `down -v`.** `docker compose down -v` supprime aussi les **volumes gérés par Compose**, donc `vigie_pgdata` : tous les comptes. (Le volume des modèles est externe : il est protégé.) Utilisez `down` sans `-v` au quotidien ; `down -v` seulement pour repartir de zéro volontairement.

## Deux expériences à faire

1. **La persistance.** `docker compose down`, puis `docker compose up -d`. Votre compte existe encore : le volume `vigie_pgdata` a survécu. Puis, **si vous voulez repartir de zéro**, `docker compose down -v` et `up -d` : le compte a disparu.
2. **Une panne contrôlée.** `docker compose stop db`, puis tentez de vous connecter à l'application : la connexion échoue (le backend n'a plus de base). `docker compose start db` : tout revient, sans rien relancer d'autre. Vous venez de voir à quoi sert un service isolé.

## Le NAS : à ne pas attendre de cette partie

`config.yaml` référence des fichiers sur le NAS (`//nas70b642/data/...`) et `D:/osm/...`. Dans le conteneur, ces chemins n'existent pas. Pour **consulter** des incidents déjà construits, vous n'en avez pas besoin : leurs caches sont dans `data/cache`. Pour **construire un nouveau département**, il faudrait monter ces dossiers (en lecture seule) et définir `CELL_PATH_PREFIX_MAP`. Docker Desktop monte mal les chemins réseau Windows ; je ne l'ai pas testé. Considérez-le comme un point ouvert.

## Si ça ne marche pas

| Symptôme | Cause et remède |
|---|---|
| `service "rag" didn't complete successfully` / `dependency failed to start: container ... is unhealthy` | lisez `docker compose logs rag`, pas le message de Compose : l'erreur y est. |
| `external volume "vigie-ollama" not found` | `docker volume create vigie-ollama`, puis relancez (et retéléchargez les modèles, partie 5). |
| `variable is not set. Defaulting to a blank string` | `.env` absent ou mal placé : il doit être à côté de `docker-compose.yml`. |
| `port is already allocated` sur 8080 | un conteneur de la partie 4 tourne encore : `docker ps`. |
| `yaml: line N: ...` | indentation ou tabulation : corrigez la ligne N. |
| `no such file or directory` pendant le build | un chemin `dockerfile:` incorrect. Vérifiez que les fichiers sont dans `docker/`. |
| `permission denied` dans `/data` | le dossier monté n'est pas inscriptible par l'utilisateur `vigie` du conteneur ; testez avec un volume nommé à la place de `./data:/data`. |

## Ce que vous savez maintenant

- Compose = les `docker run` + le réseau + l'ordre de démarrage, dans un fichier.
- Le nom d'un service est son nom réseau.
- `healthcheck` + `depends_on: condition: service_healthy` ordonnent le démarrage.
- Un volume `external` est protégé ; `down -v` détruit les autres.
- `docker compose up -d --build SERVICE` est la boucle de travail quotidienne.

Suite : [Partie 7, configuration et secrets](07-secrets.md).
