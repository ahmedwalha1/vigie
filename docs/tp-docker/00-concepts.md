# Partie 0 : les concepts et l'installation

Cette partie est courte et sert de référence. Revenez-y quand un mot vous échappe.

## Le problème que Docker résout

Aujourd'hui, pour lancer Vigie, il faut : le bon Python, GeoPandas, rasterio, igraph, Node pour l'interface, une base… Sur une autre machine, un seul élément manquant et l'application ne démarre pas. Vous l'avez déjà vécu : lancer les tests avec le Python du système a donné `ModuleNotFoundError: igraph`, car les dépendances étaient dans le dossier `.venv`.

Docker met l'application **et tout son environnement** dans une « boîte » qui fonctionne de la même façon partout.

## Le vocabulaire

| Mot | Ce que c'est | Pensez à |
|---|---|---|
| **Image** | un modèle figé, en lecture seule : un mini-système Linux + les bibliothèques + votre code | une recette terminée et congelée |
| **Conteneur** | une image qui **tourne** : elle a ses processus, son réseau, ses fichiers | un plat décongelé et servi |
| **Dockerfile** | un fichier texte qui explique comment fabriquer une image, ligne par ligne | la recette |
| **Couche** (layer) | chaque ligne du Dockerfile produit une couche, que Docker met en cache | les étapes de la recette, gardées en mémoire |
| **Volume** | un dossier géré par Docker qui **survit** à la suppression du conteneur | le frigo, qu'on garde quand on jette l'assiette |
| **Réseau** | les conteneurs du même réseau se joignent **par leur nom** | un annuaire interne |
| **Port** | un numéro de « porte » où un programme écoute (8001, 5432…) | le numéro d'un guichet |
| **Registre** | un entrepôt d'images (Docker Hub, GitHub) | une bibliothèque de recettes |
| **Docker Compose** | un fichier qui décrit tous les conteneurs de l'application ensemble | le menu complet |

Une image est un conteneur qui n'a pas démarré. Un conteneur est **jetable** : ce qu'il écrit dans son propre système de fichiers disparaît quand on le supprime. Tout ce qui doit survivre (comptes, modèles, incidents) doit être dans un **volume**.

## Les trois idées qui expliquent presque toutes les pannes

**1. `127.0.0.1` dans un conteneur, c'est le conteneur lui-même.**
Sur votre PC, `127.0.0.1:8001` est « mon PC, port 8001 ». Dans le conteneur du backend, `127.0.0.1:8002` est « le backend lui-même, port 8002 » et non le RAG. Pour joindre un autre conteneur, on utilise son **nom** : `http://rag:8002`. Et pour qu'un service reçoive des appels des autres conteneurs, il doit écouter sur `0.0.0.0` (toutes les interfaces), pas sur `127.0.0.1`.

**2. L'ordre des lignes d'un Dockerfile décide de la vitesse.**
Docker rejoue le Dockerfile de haut en bas et réutilise une couche si elle n'a pas changé. Dès qu'une couche change, **toutes les suivantes** sont refaites. Donc on place d'abord ce qui change rarement (installer les bibliothèques), puis ce qui change souvent (votre code). Ainsi, modifier une ligne de code ne réinstalle pas 1 Go de bibliothèques.

**3. Docker envoie tout le dossier du projet au moteur à chaque build.**
Votre dossier `data/` pèse 1,8 Go. Sans fichier `.dockerignore` qui l'exclut, chaque build l'enverrait.

## Installation : tout est déjà là

Docker Desktop est installé et fonctionne sur votre machine. Vérifiez dans **PowerShell** :

```powershell
docker version
```

`docker version` affiche deux blocs : **Client** (la commande que vous tapez) et **Server** (le moteur qui fait le travail). Si le bloc Server manque ou affiche une erreur, lancez l'application Docker Desktop et attendez qu'elle soit « running ».

```powershell
docker run --rm hello-world
```

- `docker run` crée un conteneur à partir d'une image et le démarre.
- `--rm` supprime le conteneur dès qu'il s'arrête (sinon il resterait, arrêté, dans `docker ps -a`).
- `hello-world` est l'image : Docker la télécharge la première fois.

Vous devez lire `Hello from Docker!`.

### Vérifier le GPU (important)

```powershell
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

- `--gpus all` donne au conteneur l'accès à votre carte graphique.
- `nvidia/cuda:...` est une image officielle NVIDIA ; `nvidia-smi` est la commande qui affiche l'état du GPU.

Résultat attendu (c'est ce que j'ai obtenu sur votre machine) : un tableau qui contient `NVIDIA GeForce RTX 4050` et `6141MiB`. Si vous obtenez `could not select device driver`, arrêtez-vous et dites-le-moi : les modèles (Ollama) en dépendent.

## Les commandes de base à connaître avant de commencer

| Commande | Ce qu'elle fait |
|---|---|
| `docker ps` | liste les conteneurs **en cours** |
| `docker ps -a` | liste **tous** les conteneurs, même arrêtés |
| `docker images` | liste les images téléchargées ou construites |
| `docker logs NOM` | affiche ce que le conteneur a écrit (c'est le premier réflexe en cas de panne) |
| `docker exec -it NOM sh` | ouvre un terminal **dans** un conteneur qui tourne (`-i` interactif, `-t` terminal) |
| `docker stop NOM` / `docker start NOM` | arrête / redémarre un conteneur existant |
| `docker rm -f NOM` | supprime un conteneur (`-f` = même s'il tourne) |

Astuce : on peut abréger un identifiant de conteneur à ses 3 ou 4 premiers caractères.

## Ce que vous savez maintenant

- Une image se construit une fois, puis lance autant de conteneurs qu'on veut.
- Rien de ce qu'écrit un conteneur ne survit sans volume.
- Entre conteneurs, on utilise des **noms**, jamais `127.0.0.1`.

Suite : [Partie 1, la base de données](01-postgres.md).
