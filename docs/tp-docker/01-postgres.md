# Partie 1 : la base de données (PostgreSQL)

**Objectif :** lancer PostgreSQL dans un conteneur, y garder des données qui survivent, et comprendre les volumes. C'est le plus simple des conteneurs : il n'a **pas besoin de Dockerfile**, on utilise une image toute faite.

## Pourquoi commencer par là

Le volume est la notion la plus importante de Docker. Avec une base de données, on voit tout de suite pourquoi : si les données disparaissent quand le conteneur disparaît, la base est inutile.

Dans Vigie, la base ne stocke que les **comptes utilisateurs** (table `users`). Les incidents et les caches restent des fichiers. Le code qui parle à la base est dans `cell/auth.py` : si la variable `DATABASE_URL` existe, il l'utilise ; sinon il lit `data/users.json`.

## Étape 1 : créer un réseau

```powershell
docker network create vigie-net
```

Un réseau Docker est un annuaire privé : les conteneurs qui y sont branchés se trouvent par leur nom. Sans réseau créé par vous, deux conteneurs lancés avec `docker run` ne se voient pas par leur nom. Tous les conteneurs du TP seront branchés à `vigie-net`.

Vérifiez : `docker network ls` doit lister `vigie-net`.

## Étape 2 : choisir un mot de passe de test

Dans PowerShell, créez une **variable** pour ne pas retaper le mot de passe :

```powershell
$PG = "VigieTest2026Pass"
```

Utilisez uniquement des lettres et des chiffres (pas de `@`, `:` ou `/`, car le mot de passe ira dans une URL). C'est un mot de passe de **test** pour une base locale, pas un mot de passe réel.

Attention : une variable PowerShell n'existe que dans la fenêtre où vous l'avez créée. Si vous ouvrez un autre terminal, retapez la ligne.

## Étape 3 : lancer la base

```powershell
docker run -d --name vigie-db `
  --network vigie-net --network-alias db `
  -e POSTGRES_USER=vigie `
  -e POSTGRES_DB=vigie `
  -e POSTGRES_PASSWORD=$PG `
  -v vigie-pgdata:/var/lib/postgresql/data `
  postgres:16-alpine
```

Explication ligne par ligne :

| Morceau | Signification |
|---|---|
| `docker run` | crée un conteneur à partir d'une image et le démarre |
| `-d` | « detached » : il tourne en arrière-plan, on récupère la main dans le terminal |
| `--name vigie-db` | le nom du conteneur (sinon Docker en invente un, comme `pedantic_liskov`) |
| `--network vigie-net` | le branche au réseau créé à l'étape 1 |
| `--network-alias db` | un **second nom** sur le réseau : les autres conteneurs pourront l'appeler `db`. C'est le nom que le code et Compose utiliseront |
| `-e VARIABLE=valeur` | définit une variable d'environnement dans le conteneur. L'image PostgreSQL les lit au premier démarrage pour créer l'utilisateur, la base et le mot de passe |
| `-v vigie-pgdata:/var/lib/postgresql/data` | monte le **volume** `vigie-pgdata` dans le dossier où PostgreSQL écrit ses données. Docker crée le volume s'il n'existe pas |
| `postgres:16-alpine` | l'image : `postgres` est le nom, `16-alpine` est le **tag**. 16 = version majeure fixée ; `alpine` = base Linux très légère |

À savoir sur le tag : n'écrivez jamais `postgres` tout seul (il signifie `postgres:latest`, une version qui change avec le temps). Une version fixée garantit que votre base ne se mettra pas à jour sans prévenir.

La première fois, Docker télécharge l'image (quelques dizaines de secondes).

## Étape 4 : vérifier que ça marche

```powershell
docker ps
```

Vous devez voir `vigie-db` avec le statut `Up`. Puis :

```powershell
docker logs vigie-db
```

Cherchez, vers la fin, `database system is ready to accept connections`. (Il y a souvent deux fois cette ligne : PostgreSQL démarre une première fois pour s'initialiser, puis redémarre.)

Entrez dans la base avec `psql`, le client en ligne de commande de PostgreSQL, qui est déjà dans l'image :

```powershell
docker exec -it vigie-db psql -U vigie -d vigie
```

- `docker exec` exécute une commande **dans** un conteneur qui tourne ;
- `-it` rend la session interactive ;
- `psql -U vigie -d vigie` = « connecte-moi à la base `vigie` avec l'utilisateur `vigie` ».

Vous arrivez sur une invite `vigie=#`. Tapez `\dt` : « Did not find any relations ». C'est normal, la table `users` n'existe pas encore : l'application la crée toute seule à sa première connexion (instruction `CREATE TABLE IF NOT EXISTS`, dans `cell/auth.py`). Quittez avec `\q`.

## Étape 5 : prouver que le volume garde les données

On va créer une table, **détruire le conteneur**, en recréer un, et voir que la table est toujours là.

```powershell
docker exec vigie-db psql -U vigie -d vigie -c "CREATE TABLE essai(x int); INSERT INTO essai VALUES (42);"
docker rm -f vigie-db
```

`-c "..."` exécute une instruction SQL puis quitte, sans session interactive (on n'a donc pas mis `-it`). La deuxième commande supprime le conteneur.

Relancez **exactement la même commande qu'à l'étape 3** (flèche haut pour la retrouver, ou recopiez-la), puis :

```powershell
docker exec vigie-db psql -U vigie -d vigie -c "SELECT * FROM essai;"
```

La valeur `42` est toujours là : le conteneur est mort, le volume est resté. C'est tout l'intérêt.

Nettoyez la table d'essai :

```powershell
docker exec vigie-db psql -U vigie -d vigie -c "DROP TABLE essai;"
```

Pour voir l'inverse (facultatif) : supprimez le conteneur, puis le volume avec `docker volume rm vigie-pgdata`, relancez : plus rien.

## Astuces à retenir

- **Changer `POSTGRES_PASSWORD` après le premier démarrage ne change rien.** Le mot de passe est enregistré dans le volume. Pour repartir de zéro, il faut supprimer le volume.
- **`docker rm` supprime le conteneur, jamais ses volumes nommés.** Pour supprimer un volume, il faut le demander : `docker volume rm NOM`. `docker compose down -v` aussi supprime les volumes (partie 6).
- **On ne publie pas le port 5432** (pas de `-p 5432:5432`) : la base n'est joignable que par les autres conteneurs. Un autre projet à vous (`save_costs_app-db-1`) utilise déjà ce port sur votre machine, et rien ne justifie d'exposer les comptes sur le réseau.

## Facultatif : un Dockerfile pour la base

Vous n'en avez pas besoin, mais voici à quoi cela ressemblerait si l'on voulait **créer la table `users` au premier démarrage** plutôt que de laisser l'application le faire. Le fichier `docker/db.Dockerfile` :

```dockerfile
FROM postgres:16-alpine
COPY docker/init-users.sql /docker-entrypoint-initdb.d/
```

avec `docker/init-users.sql` :

```sql
CREATE TABLE IF NOT EXISTS users (username text PRIMARY KEY, hash text NOT NULL, created_at text NOT NULL);
```

- `FROM` dit « pars de cette image » ;
- `COPY` copie un fichier de votre machine dans l'image ;
- l'image PostgreSQL exécute tout ce qu'elle trouve dans `/docker-entrypoint-initdb.d/` **une seule fois**, quand la base est créée vide.

Construction : `docker build -f docker/db.Dockerfile -t vigie-db:dev .`. On ne le fera pas dans le TP : le code crée déjà la table, donc ce Dockerfile n'ajoute rien. Il sert à voir la forme d'un Dockerfile simple avant la partie 2.

## Ce que vous savez maintenant

- `docker run` avec `-d`, `--name`, `-e`, `-v`, `--network`.
- Un volume garde les données au-delà de la vie du conteneur.
- `docker exec` permet d'entrer dans un conteneur, `docker logs` de lire ce qu'il dit.

Laissez `vigie-db` tourner. Suite : [Partie 2, le backend](02-backend.md).
