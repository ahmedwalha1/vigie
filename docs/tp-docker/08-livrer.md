# Partie 8 : sauvegarder et livrer

**Objectif :** conserver une version exacte de l'application, la transmettre à une autre machine, et sauvegarder ses données.

## Trois idées à séparer

| | Contient | Se sauvegarde avec |
|---|---|---|
| les **images** | le code, les bibliothèques, l'index du RAG | `docker save` / un registre |
| les **volumes et dossiers** | comptes, incidents, modèles | `pg_dump`, copie de dossier, archive |
| le **fichier Compose et `.env`** | la description de l'installation | Git (sauf `.env`) / copie à la main |

Une image sauvegardée **ne contient aucune donnée**. Un collègue qui reçoit vos images arrive sur une application vide : sans comptes, sans incidents, sans modèles. C'est voulu.

## Étape 1 : figer une version avec un tag

Jusqu'ici vos images s'appellent `vigie-backend:dev`. `dev` n'est qu'une étiquette (un **tag**), pas une version. Pour une livraison, on donne un numéro :

```powershell
docker tag vigie-backend:dev vigie-backend:1.0
docker tag vigie-rag:dev vigie-rag:1.0
docker tag vigie-frontend:dev vigie-frontend:1.0
docker images
```

`docker tag SOURCE CIBLE` **ne copie rien** : elle ajoute un second nom à la même image (même identifiant `IMAGE ID` dans `docker images`). Vous avez maintenant `1.0` et `dev` côte à côte.

**À savoir :** `latest` n'est pas « la dernière version », c'est le tag par défaut quand on n'en précise pas. Ne déployez jamais `latest` : vous ne savez pas ce que vous obtenez. Un numéro fixe, si.

Pour que Compose utilise la version figée, changez la ligne `image:` de chaque service (`vigie-backend:1.0`…) dans le fichier que vous livrez.

## Étape 2 : exporter les images dans un fichier

```powershell
docker save -o vigie-1.0.tar vigie-backend:1.0 vigie-rag:1.0 vigie-frontend:1.0
```

| Morceau | Signification |
|---|---|
| `docker save` | écrit des images dans un fichier d'archive |
| `-o vigie-1.0.tar` | le fichier de sortie |
| les trois noms | les images à inclure. **Toujours `nom:tag`**, sinon vous sauvegardez des images sans nom (`<none>`). |

Regardez la taille : `(Get-Item vigie-1.0.tar).Length / 1MB`. Attendez-vous à environ 2 Go : c'est à peu près la somme des trois images (1,18 Go + 0,86 Go + 76 Mo). Je n'ai pas mesuré le fichier lui-même.

On n'y met **pas** `postgres` et `ollama/ollama` : ce sont des images publiques que l'autre machine téléchargera elle-même. Et on n'y met pas les modèles.

## Étape 3 : les importer ailleurs

Sur l'autre machine (ou chez vous, après avoir supprimé les images avec `docker rmi vigie-backend:1.0 vigie-rag:1.0 vigie-frontend:1.0` pour simuler) :

```powershell
docker load -i vigie-1.0.tar
docker images
```

`docker load -i` recrée les images avec leurs noms et tags. Puis, avec `docker-compose.yml` et un `.env` créé depuis `.env.example` :

```powershell
docker compose up -d
```

**Sans `--build`** : les images existent, et le projet n'est même pas présent sur cette machine (le dossier `docker/` et le code n'ont pas à y être : tout est dans les images). Dans ce cas le fichier Compose ne doit pas contenir de section `build:`. C'est la différence entre un fichier de développement et un fichier de livraison : pour livrer, retirez les blocs `build:` et gardez `image:`.

Ce que l'autre machine doit encore faire : télécharger `postgres` et `ollama/ollama`, télécharger les modèles dans le volume `vigie-ollama` (`docker volume create vigie-ollama`, puis `docker compose up -d ollama`, puis les trois `ollama pull`), et créer son dossier `data/` s'il veut des incidents.

## Étape 4 : sauvegarder la base de données

Les comptes sont dans PostgreSQL. `pg_dump` en produit une copie sous forme de **fichier SQL lisible** :

```powershell
docker compose exec db pg_dump -U vigie -d vigie -f /tmp/backup.sql
docker compose cp db:/tmp/backup.sql .\backup-vigie.sql
```

- la première commande écrit la sauvegarde **dans** le conteneur (`-f`) ;
- la deuxième la **copie** vers votre dossier courant.

**Pourquoi ne pas écrire `pg_dump ... > fichier.sql` ?** Parce que sous PowerShell, l'opérateur `>` peut écrire le fichier en UTF-16, que PostgreSQL ne sait pas relire. Passer par `-f` puis `cp` évite complètement le problème. (C'est un piège classique de Windows.)

Ouvrez `backup-vigie.sql` : c'est du SQL texte (`CREATE TABLE users...`, `COPY users ...`). Les mots de passe y sont sous forme de hash, jamais en clair. Traitez-le malgré tout comme sensible.

**Restaurer** dans une base (vide ou non) :

```powershell
docker compose cp .\backup-vigie.sql db:/tmp/restore.sql
docker compose exec db psql -U vigie -d vigie -f /tmp/restore.sql
```

J'ai testé exactement cette séquence (création d'une table, sauvegarde, suppression de la table, restauration, lecture) : la ligne est revenue. **Faites-la une fois vous-même** (supprimez la table `users`, restaurez, reconnectez-vous) : une sauvegarde qu'on n'a jamais restaurée est une sauvegarde dont on ignore si elle marche.

## Étape 5 : sauvegarder un volume

Pour les volumes sans outil dédié (par exemple celui des données), on lance un conteneur jetable qui archive son contenu :

```powershell
docker run --rm -v vigie-ollama:/source:ro -v "${PWD}:/backup" alpine tar czf /backup/vigie-ollama.tgz -C /source .
```

| Morceau | Signification |
|---|---|
| `-v vigie-ollama:/source:ro` | monte le volume à sauvegarder, en **lecture seule** (`:ro`) |
| `-v "${PWD}:/backup"` | monte votre dossier courant comme destination |
| `alpine` | une image minuscule qui a `tar` |
| `tar czf /backup/... -C /source .` | crée une archive compressée du contenu de `/source` |

Pour les modèles Ollama (8 Go), ça n'a pas d'intérêt : on les retélécharge. Gardez cette technique pour des données qu'on ne peut pas recréer. Pour la base de données, **utilisez `pg_dump`**, pas une copie du volume : copier les fichiers d'une base en marche peut donner une copie inutilisable.

## Étape 6 : un registre (à lire, ne pas exécuter sans réfléchir)

Un **registre** est un entrepôt d'images : on y fait `docker push` et les autres `docker pull`. Votre dépôt Git est sur GitHub ; GitHub propose un registre d'images (`ghcr.io`).

```text
docker login ghcr.io
docker tag vigie-backend:1.0 ghcr.io/ahmedwalha1/vigie-backend:1.0
docker push ghcr.io/ahmedwalha1/vigie-backend:1.0
```

**Ne le faites pas sans avoir vérifié trois choses**, car pousser est une action qui rend l'image téléchargeable :
1. l'image ne contient aucun secret ni donnée (partie 7, étape 3) ;
2. le paquet est en visibilité **privée** ;
3. le jeton d'accès utilisé a les droits minimaux.

Notez aussi que l'image du RAG contient la doctrine indexée (des documents des SDIS et de l'État) : vérifiez que leur diffusion est autorisée avant de la partager hors de votre équipe.

## Ce que vous savez maintenant

- Image et données se sauvegardent séparément.
- Un tag est une étiquette ; `latest` n'est pas une version.
- `docker save` / `docker load` déplacent des images sans registre.
- `pg_dump` + `docker compose cp` sauvegardent la base, sans le piège d'encodage de PowerShell.
- Une sauvegarde n'est fiable que si on l'a restaurée une fois.

Suite : [Partie 9, dépannage](09-depannage.md).
