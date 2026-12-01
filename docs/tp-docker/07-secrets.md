# Partie 7 : configuration et secrets

**Objectif :** comprendre où va chaque information (dans l'image, dans une variable, dans un volume, ou nulle part dans Git) et vérifier qu'aucun secret ne s'est glissé dans vos images.

## Le principe

Une image est un fichier qu'on partage (`.tar`, registre). **Tout ce qu'elle contient est lisible par celui qui la reçoit** : `docker history` montre chaque ligne du Dockerfile, et on peut ouvrir chaque couche. Donc on décide pour chaque information :

| Information | Où la mettre | Pourquoi |
|---|---|---|
| code, bibliothèques, `config.yaml` (seuils, doctrine) | **dans l'image** | identiques partout ; versionnés avec le code |
| adresses (`OLLAMA_URL`, `RAG_URL`) | **variable d'environnement** | changent selon l'environnement ; pas secrètes |
| mot de passe de la base (`POSTGRES_PASSWORD`) | **variable d'environnement**, valeur dans **`.env`** | c'est un secret : jamais écrit dans un Dockerfile ni dans Git |
| `auth_secret` (la clé qui signe les cookies de session) | **dans le volume/dossier `data/`** | généré au premier lancement et conservé ; dans l'image, toutes les copies auraient la même clé |
| comptes, incidents, caches | **volume ou dossier monté / base** | ce sont des données, pas du code |
| modèles Ollama | **volume** | énormes et indépendants du code |

## Étape 1 : le fichier `.env`

Vous l'avez déjà créé en partie 6. Rappel de son rôle : Compose lit ce fichier et remplace `${POSTGRES_PASSWORD}` dans `docker-compose.yml`. Il contient les secrets de **votre** installation.

Vérifiez que Git l'ignore :

```powershell
git check-ignore -v .env
```

Il doit afficher une ligne qui cite `.gitignore` et la règle `.env*`. Si la commande n'affiche rien, **n'ajoutez surtout pas** `.env` à Git.

## Étape 2 : un modèle `.env.example` pour les autres

Quelqu'un qui clone le dépôt doit savoir quelles variables définir, sans connaître vos secrets. Créez `.env.example` à la racine :

```
# Copiez ce fichier en .env et choisissez un vrai mot de passe. Ne commitez jamais .env.
POSTGRES_PASSWORD=change-me-please
```

**Piège vérifié :** la règle `.env*` du `.gitignore` ignore **aussi** `.env.example` (`git check-ignore -v .env.example` le confirme). Il faut une **exception**. Ajoutez cette ligne **après** la règle `.env*` (l'ordre compte : la dernière règle gagne) :

```
!.env.example
```

Le `!` signifie « sauf ». Puis vérifiez : `git status` doit montrer `.env.example` comme nouveau fichier, et pas `.env`.

## Étape 3 : chercher une fuite dans une image

Après un build, regardez ce que l'image contient réellement :

```powershell
docker run --rm vigie-backend:dev ls -la /app /data
```

Vous devez voir le code, `config.yaml`, `rules.yaml`, `config/`, `frontend/`… et **rien** qui s'appelle `.env`, `data`, `users.json` ou `auth_secret`. `/data` doit être vide. Si ce n'est pas le cas, votre `.dockerignore` est incomplet.

Maintenant, voyez **pourquoi** on ne met pas de secret dans un Dockerfile. Expérience (puis on l'annule) :

1. Dans `docker/backend.Dockerfile`, ajoutez temporairement une ligne `ENV MOT_DE_PASSE=secret123` après `WORKDIR /app`.
2. Reconstruisez : `docker build -f docker/backend.Dockerfile -t vigie-backend:essai .`
3. Lisez l'historique : `docker history --no-trunc vigie-backend:essai`. Vous trouvez `ENV MOT_DE_PASSE=secret123` **en clair**. Quiconque reçoit l'image peut le lire.
4. Supprimez la ligne, et l'image d'essai : `docker rmi vigie-backend:essai`.

## Étape 4 : les variables d'un conteneur sont visibles

Une variable d'environnement n'est **pas** parfaitement secrète non plus. Avec la pile lancée :

```powershell
docker inspect vigie-backend-1 --format "{{.Config.Env}}"
```

Vous voyez `DATABASE_URL=postgresql://vigie:...` avec le mot de passe. Qui a accès à Docker sur la machine peut le lire. Cela suffit pour un poste local, pas pour un serveur partagé.

La suite logique est le mécanisme de **secrets** de Compose (le secret est un fichier monté dans `/run/secrets/`, absent de `docker inspect`). Hors du périmètre du TP : retenez que cela existe, et que cela demanderait d'adapter l'application pour lire un fichier au lieu d'une variable.

## Étape 5 : le secret de session

Le backend crée un fichier `data/auth_secret` au premier lancement (code : `cell/auth.py`, fonction `_secret()`). Il sert à **signer** les cookies de connexion : sans lui, personne ne peut fabriquer un cookie valide.

Avec `./data:/data` (partie 6), ce fichier est **le même** que celui de votre application locale : un cookie émis par l'une est accepté par l'autre. Pour un poste personnel, c'est sans importance. Pour une livraison à un tiers, ce n'est pas souhaitable : il utiliserait votre secret. D'où l'intérêt d'un volume nommé pour les données dans ce cas.

Autre conséquence : si le fichier est supprimé, un nouveau secret est généré et **tous les utilisateurs sont déconnectés** (les anciens cookies ne sont plus valides).

## Ce que vous savez maintenant

- Une image se lit : rien de secret dedans.
- `.env` pour les secrets de l'installation, `.env.example` (sans secret) pour documenter.
- `.gitignore` peut ignorer trop : `git check-ignore -v` dit quelle règle s'applique.
- Les variables d'environnement se voient avec `docker inspect` : suffisant en local, insuffisant en production.
- Le secret de session vit dans le dossier de données, pas dans l'image.

Suite : [Partie 8, sauvegarder et livrer](08-livrer.md).
