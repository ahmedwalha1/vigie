# Partie 9 : dépannage

**Objectif :** savoir quoi faire quand quelque chose ne marche pas. La plupart des pannes se résolvent avec le même petit nombre de gestes, toujours dans le même ordre.

## La méthode, en 5 étapes

**1. Qui est en panne ?**

```powershell
docker compose ps -a
```

`-a` inclut les services arrêtés. Regardez la colonne **STATUS** : `Up` (marche), `Up (healthy)` (marche et répond), `Up (unhealthy)` (démarre mais ne répond pas), `Exited (1)` (s'est arrêté avec une erreur).

**2. Que dit-il ?** C'est le geste le plus utile :

```powershell
docker compose logs --tail 100 backend
```

`logs` affiche ce que le service a écrit ; `--tail 100` ne garde que les 100 dernières lignes ; remplacez `backend` par le service qui vous intéresse. **La vraie cause est presque toujours ici**, pas dans le message de Compose (« unhealthy », « exited », qui ne disent que le symptôme). Lisez de bas en haut : la dernière erreur est la plus utile. Ajoutez `-f` pour suivre en direct.

**3. Que voit-il de l'intérieur ?**

```powershell
docker compose exec backend sh
```

Ouvre un terminal dans le conteneur. Une fois dedans :

| Commande | Pour voir |
|---|---|
| `env` | les variables d'environnement reçues (l'URL de la base est-elle la bonne ?) |
| `ls -la /app` | si les fichiers sont là où le code les attend |
| `ls -la /data` | le contenu et les droits du dossier de données |
| `python -c "import socket; print(socket.gethostbyname('rag'))"` | si le nom `rag` est résolu (l'adresse du service s'affiche) |
| `exit` | quitter |

Si le conteneur ne démarre pas du tout, on ne peut pas faire `exec`. Ouvrez alors un terminal **dans l'image** : `docker run --rm -it vigie-backend:dev sh`.

**4. Que lui a-t-on demandé ?**

```powershell
docker inspect vigie-backend-1
```

Affiche tout (variables, volumes, réseau, commande). Pour un seul champ : `docker inspect vigie-backend-1 --format "{{.State.ExitCode}}"` donne le code de sortie.

**5. Est-ce un cache périmé ?** Reconstruisez sans cache :

```powershell
docker compose build --no-cache backend
docker compose up -d backend
```

Cela ignore toutes les couches en cache (donc 3 à 4 minutes pour le backend). À utiliser en dernier recours : en général, la cause est ailleurs.

## Les codes de sortie

`docker compose ps -a` montre `Exited (N)`. Le nombre N dit pourquoi :

| N | Sens |
|---|---|
| 0 | arrêt normal |
| 1 | erreur du programme : lisez les logs |
| 125, 126, 127 | problème Docker, commande non exécutable, commande introuvable (un `CMD` mal écrit) |
| 137 | tué de force : manque de mémoire (OOM) ou `docker kill` |

## Les pannes de ce projet

Les trois premières, je les ai **rencontrées en testant** ce TP.

| Symptôme | Cause | Remède |
|---|---|---|
| le conteneur du backend plante : `ImportError: libexpat.so.1: cannot open shared object file` | une bibliothèque **système** manque (rasterio en a besoin) | `apt-get install libexpat1` dans le Dockerfile (partie 2). Règle : un `.so` manquant = un paquet `apt` manquant. |
| le backend plante : `RuntimeError: Form data requires "python-multipart"` | dépendance absente de la liste | `python-multipart` dans `backend.requirements.txt`. |
| le service RAG s'arrête sur `ModuleNotFoundError: pymupdf` | idem pour le RAG | l'ajouter à `rag.requirements.txt`. |
| `Connection refused` entre deux conteneurs | `127.0.0.1` ou `localhost` utilisé comme adresse d'un autre conteneur | utiliser le nom du service (`rag`, `db`, `ollama`). |
| le service tourne mais `localhost:8001` ne répond pas | le service écoute `127.0.0.1` **dans** le conteneur, ou le port n'est pas publié | `--host 0.0.0.0` dans le `CMD`, et `-p`/`ports:` |
| `Name or service not known` | mauvais nom, ou conteneurs sur deux réseaux différents | `docker network inspect vigie_default` liste les conteneurs connectés. |
| la connexion et l'affichage marchent, mais « générer la note » ou le chat renvoient `403 bad_origin` | nginx a transmis `Host` sans le port | `proxy_set_header Host $http_host;` (partie 4) |
| la note reste vide puis apparaît d'un coup | nginx met le flux en tampon | `proxy_buffering off;` |
| `413 Request Entity Too Large` en créant un incident | limite de taille nginx (1 Mo par défaut) | `client_max_body_size 200m;` |
| `ollama_reachable: false` | Ollama arrêté, mauvaise `OLLAMA_URL`, ou conteneur hors du réseau | `docker compose ps ollama`, `docker compose logs ollama` |
| la recherche répond `503` | Ollama injoignable ou modèle absent | `docker compose exec ollama ollama list` |
| très lent, ou `Killed` / code 137 | VRAM ou RAM insuffisante pour deux modèles | `docker compose exec ollama ollama ps` : le modèle est-il à `100% GPU` ? Quittez l'Ollama de Windows. |
| `FileNotFoundError: config.yaml` | `WORKDIR` ou `COPY` incorrect | `docker run --rm vigie-backend:dev ls -la` |
| rapport Word sans logos | `frontend/public/brand` non copié au bon chemin | `docker run --rm vigie-backend:dev ls frontend/public/brand` |
| `permission denied` sur `/data` | l'utilisateur `vigie` ne peut pas écrire dans le dossier monté | essayer un volume nommé à la place de `./data:/data` |
| `port is already allocated` | un autre programme (ou une pile précédente) utilise ce port | `docker ps` ; changer le premier nombre de `ports:` |
| `exec ... no such file or directory` en lançant un conteneur construit sous Windows | fins de ligne Windows (CRLF) dans un script | utilisez la forme `CMD [...]` en liste, et évitez les scripts shell non essentiels |
| accents cassés dans le terminal | c'est l'encodage de la console Windows, pas Docker | `chcp 65001` |

## Piège Windows : Git Bash et les chemins

Dans **Git Bash**, une commande comme `docker run --rm vigie-rag:dev du -sh /app/rag_cards` échoue avec `C:/Program Files/Git/app/rag_cards: No such file`. Git Bash « traduit » les chemins qui commencent par `/`. Je l'ai constaté pendant les tests. Remèdes : utiliser PowerShell (recommandé), ou préfixer la commande par `MSYS_NO_PATHCONV=1`.

## Nettoyer sans casser

```powershell
docker system df          # ce qui occupe le disque
docker volume ls          # À REGARDER avant tout nettoyage de volumes
docker image prune        # supprime les images sans nom (<none>) : sans danger
docker builder prune      # vide le cache de build : sans danger, builds suivants plus longs
```

**Ne lancez jamais `docker system prune -a --volumes`** : il supprime tout ce qui n'est pas utilisé *à cet instant*, y compris des volumes d'autres projets (vous en avez : `save_costs_app`, `openrag`) et les modèles Ollama. Pour supprimer ce qui appartient à Vigie : `docker compose down` pour la pile, puis `docker rmi vigie-backend:dev ...` image par image.

## Pour aller plus loin

Vous avez maintenant une application en 5 conteneurs. Voici ce qu'un vrai déploiement ajouterait, pour savoir où chercher plus tard :

- **Secrets** : des fichiers montés plutôt que des variables d'environnement.
- **Sauvegardes automatiques** : `pg_dump` planifié, sauvegarde du dossier `data/`.
- **Versions figées** : `pip freeze` pour les dépendances, tags de version numérotés pour les images.
- **HTTPS** : nginx avec un certificat, si l'application est accessible par d'autres.
- **Surveillance** : lire les `healthcheck`, centraliser les logs.
- **Mises à jour** : reconstruire une image, changer le tag, `docker compose up -d` ne redémarre que ce qui a changé.

## Ce que vous savez maintenant

- La méthode : `ps -a` → `logs` → `exec` → `inspect` → `build --no-cache`.
- La majorité des pannes sont : un nom au lieu de `127.0.0.1`, un paquet ou une dépendance manquante, un port non publié, une variable mal passée.
- On nettoie image par image, jamais avec un `prune` global.
