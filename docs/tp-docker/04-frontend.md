# Partie 4 : le frontend

**Objectif :** une image qui ne contient que l'interface compilée, servie par nginx, et qui transmet les appels d'API au backend. À la fin, l'application s'ouvre dans votre navigateur sur http://localhost:8080.

## Ce qu'est le frontend, et ce que fait nginx

L'interface (React, MapLibre) est écrite en TypeScript. Pour la servir, il faut d'abord la **compiler** en fichiers HTML/JS/CSS statiques (dossier `frontend/dist/`). Ensuite, n'importe quel serveur web peut les distribuer ; on utilise **nginx**, un serveur très léger.

nginx joue aussi le rôle de **proxy inverse** (*reverse proxy*) : il reçoit toutes les requêtes du navigateur, et :
- pour `/` et les fichiers de l'interface : il répond lui-même ;
- pour `/auth`, `/incidents`, `/config`, `/health` : il les **transmet** au backend.

Pour le navigateur, il n'existe qu'un seul serveur (`localhost:8080`). Avantages : pas de problème de sécurité entre origines différentes (CORS), et le cookie de session fonctionne naturellement. Cela marche parce que le code de l'interface appelle des URL **relatives** (`fetch('/incidents')`, pas `fetch('http://localhost:8001/incidents')`), ce que j'ai vérifié dans `frontend/src/api/client.ts`.

## L'idée du build en deux étapes

Pour compiler, il faut Node.js, `node_modules` (des centaines de Mo) et le code source. Pour servir, il faut seulement le dossier `dist/`. Un **build en deux étapes** (*multi-stage*) fait les deux dans un même Dockerfile :

1. **étape 1 « build »** : image Node, installe, compile → produit `dist/` ;
2. **étape 2 « finale »** : image nginx, **récupère seulement `dist/`** de l'étape 1.

Tout le reste (Node, `node_modules`, source) est jeté. Mesuré : l'image finale pèse **76 Mo** ; l'étape de build, elle, pèse **2,3 Go**.

## Fichier 1 : `docker/frontend.Dockerfile.dockerignore`

```
.git
.venv
data
docs
tests
cell
rag_cards
rag_service
frontend/node_modules
frontend/dist
```

On exclut tout ce qui n'est pas le frontend, et surtout `frontend/node_modules` : on ne veut pas envoyer vos modules locaux, l'image doit les réinstaller proprement avec `npm ci`.

## Fichier 2 : `docker/frontend.Dockerfile`

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
```

| Ligne | Explication |
|---|---|
| `FROM node:22-alpine AS build` | première étape, **nommée** `build`. Node 22 (LTS) sur Alpine (Linux léger). |
| `WORKDIR /app` | dossier de travail de cette étape. |
| `COPY frontend/package.json frontend/package-lock.json ./` | on copie **d'abord** seulement les deux fichiers qui décrivent les dépendances. C'est le même principe que `requirements.txt` : cette couche reste en cache tant que vous ne changez pas de bibliothèque. |
| `RUN npm ci` | installe exactement les versions de `package-lock.json`. `npm ci` (« clean install ») est fait pour les builds reproductibles : il échoue si le lockfile et `package.json` divergent, au lieu de modifier silencieusement les versions comme `npm install`. |
| `COPY frontend/ ./` | maintenant le code. |
| `RUN npm run build` | compile (`tsc -b && vite build`, voir `frontend/package.json`). Produit `/app/dist`. Un script `prebuild` copie aussi un fichier de MapLibre ; il a besoin de `node_modules`, qu'on vient d'installer. |
| `FROM nginx:1.27-alpine` | deuxième étape : une **nouvelle** image. Rien de l'étape 1 n'y est, sauf ce qu'on y copie explicitement. |
| `COPY docker/nginx.conf /etc/nginx/conf.d/default.conf` | met notre configuration à la place de celle par défaut de nginx. |
| `COPY --from=build /app/dist /usr/share/nginx/html` | **le geste clé :** copie le dossier compilé depuis l'étape `build` vers le dossier que nginx sert. |
| `EXPOSE 80` | documentation : nginx écoute sur le port 80 dans le conteneur. |

Il n'y a pas de `CMD` : l'image nginx en a déjà un (elle démarre nginx). On le laisse tel quel.

## Fichier 3 : `docker/nginx.conf`

```nginx
server {
    listen 80;
    root /usr/share/nginx/html;

    location / {
        try_files $uri /index.html;
    }

    location ~ ^/(auth|incidents|config|health) {
        proxy_pass http://backend:8001;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_buffering off;
        proxy_read_timeout 600s;
        client_max_body_size 200m;
    }
}
```

Chaque ligne, avec la raison :

| Ligne | Explication |
|---|---|
| `server { ... }` | un serveur virtuel. Le fichier est inclus par nginx dans sa configuration générale, donc il ne contient que ce bloc. |
| `listen 80;` | écoute sur le port 80 du conteneur. |
| `root /usr/share/nginx/html;` | le dossier des fichiers à servir (celui où l'on a copié `dist`). |
| `location / { try_files $uri /index.html; }` | pour toute URL : sers le fichier s'il existe, sinon sers `index.html`. L'interface est une **application monopage** : une adresse comme `/incidents/abc` n'est pas un fichier, c'est le code JavaScript qui la gère. |
| `location ~ ^/(auth\|incidents\|config\|health)` | le `~` indique une **expression régulière** : toute URL qui **commence** par `/auth`, `/incidents`, `/config` ou `/health`. Ce sont les routes de l'API (vérifié dans `cell/api/app.py`). Ce bloc est prioritaire sur `location /`. |
| `proxy_pass http://backend:8001;` | transmet la requête au backend. `backend` est le nom du réseau Docker (l'alias donné en partie 2). **Pas de chemin après le port** : ainsi l'URL est transmise telle quelle. |
| `proxy_set_header Host $http_host;` | **ligne critique, voir encadré.** |
| `proxy_set_header X-Forwarded-For $remote_addr;` | transmet l'adresse du vrai client. Sans cela, le backend verrait toujours l'adresse de nginx, et sa protection contre les essais de mots de passe (5 échecs en 5 minutes, par adresse) s'appliquerait à **tous** les utilisateurs en même temps. |
| `proxy_buffering off;` | la note SAOIECL et le chat s'écrivent **mot par mot** (flux SSE). Avec la mise en tampon par défaut, nginx garderait tout et l'afficherait d'un bloc à la fin. |
| `proxy_read_timeout 600s;` | nginx abandonne après 60 s sans réponse par défaut. La première génération charge des modèles et peut prendre bien plus. |
| `client_max_body_size 200m;` | taille maximale d'une requête envoyée. Défaut : **1 Mo**. La création d'un incident envoie des fichiers de polygones, plus gros. |

> **Encadré : pourquoi `$http_host` et pas `$host` ?**
> Le backend (`cell/auth.py`) vérifie que les requêtes qui **modifient** des choses (créer un incident, générer une note, poser une question au chat) viennent bien de notre propre site : il compare l'en-tête `Origin` du navigateur (par exemple `http://localhost:8080`) à l'en-tête `Host` reçu (`localhost:8080`). nginx a deux variables proches : `$http_host` garde le **port** (`localhost:8080`), `$host` le **retire** (`localhost`). Avec `$host`, la comparaison échoue, et le backend refuse avec `403 bad_origin`.
> J'ai testé exactement cela : avec `Host: localhost:8080` la requête passe, avec `Host: localhost` elle reçoit un `403`. Le symptôme est sournois : l'affichage fonctionne et la connexion aussi, mais **générer la note, le chat et la création d'incident échouent**. Retenez : un proxy doit transmettre `Host` tel quel.

## Construire l'image

```powershell
docker build -f docker/frontend.Dockerfile -t vigie-frontend:dev .
```

Durée : 1 à 2 minutes (npm télécharge les modules). Vérifiez la taille :

```powershell
docker images vigie-frontend
```

Environ **76 Mo**. Pour voir ce que l'étape 1 pèse (et mesurer le bénéfice du build en deux étapes) :

```powershell
docker build -f docker/frontend.Dockerfile --target build -t vigie-frontend-build:tmp .
docker images vigie-frontend-build
docker rmi vigie-frontend-build:tmp
```

`--target build` s'arrête à la première étape. Elle pèse environ **2,3 Go** : voilà ce qu'on évite d'envoyer et de stocker.

## Lancer et tester

Le backend et la base tournent déjà (parties 1 à 3). Lancez le frontend :

```powershell
docker run -d --name vigie-frontend `
  --network vigie-net `
  -p 8080:80 `
  vigie-frontend:dev
```

`-p 8080:80` : le port **8080 de votre PC** envoie vers le port **80 du conteneur**. On utilise 8080 plutôt que 80 pour ne pas gêner d'autres programmes.

Ouvrez **http://localhost:8080** dans le navigateur.

1. L'écran de connexion Vigie s'affiche.
2. Connectez-vous avec le compte créé en partie 2 (`demo@example.org` / `MotDePasse123`), ou créez-en un autre.
3. Ouvrez l'incident Ribaute (copié en partie 3).
4. Cliquez sur l'onglet **Doctrine** : des règles apparaissent (humidité, température, vent…).

Ce que vous voyez est le résultat de **quatre conteneurs** qui coopèrent : frontend → backend → base (le compte) et RAG (la doctrine).

**Pour constater qu'il n'y a qu'un seul serveur :** dans le navigateur, appuyez sur F12, onglet « Réseau » (Network), rechargez la page : toutes les requêtes vont vers `localhost:8080`, aucune vers `8001`.

Si l'onglet Doctrine affiche la liste mais que les extraits restent vides, c'est normal : ils apparaissent après la génération d'une note, qui demande Ollama (partie 5).

## Si ça ne marche pas

| Symptôme | Cause et remède |
|---|---|
| `502 Bad Gateway` | nginx ne trouve pas `backend`. Vérifiez que `vigie-backend` tourne et qu'il a `--network-alias backend` (`docker inspect vigie-backend`). |
| page blanche | `dist` n'a pas été copié au bon endroit. `docker run --rm vigie-frontend:dev ls /usr/share/nginx/html` doit montrer `index.html` et `assets`. |
| le conteneur s'arrête tout de suite | erreur de syntaxe dans `nginx.conf` : `docker logs vigie-frontend` donne la ligne. |
| `413 Request Entity Too Large` en créant un incident | `client_max_body_size` absent. |
| `npm ci` échoue au build | `package-lock.json` pas à jour : lancez `npm install` dans `frontend/` en local puis recommencez. |
| `403 bad_origin` à la génération | `proxy_set_header Host $http_host;` manque, ou vous avez écrit `$host`. |

**Astuce pour tester une modification de `nginx.conf` sans tout reconstruire :** `docker exec vigie-frontend nginx -t` vérifie la syntaxe ; mais le fichier est dans l'image, il faut donc reconstruire (quelques secondes, tout le reste est en cache).

## Ce que vous savez maintenant

- Un build en deux étapes sépare l'outil de fabrication du produit final (76 Mo au lieu de 2,3 Go).
- `npm ci` rend un build reproductible.
- Un proxy inverse unifie les services derrière une seule adresse ; il doit transmettre `Host` (avec le port) et ne pas mettre en tampon les flux.
- Seul le frontend est publié ; le reste n'est joignable que par le réseau Docker.

Suite : [Partie 5, Ollama et le GPU](05-ollama.md).
