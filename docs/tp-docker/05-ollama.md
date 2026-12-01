# Partie 5 : Ollama et le GPU

**Objectif :** faire tourner les modèles de langage dans un conteneur qui utilise votre carte graphique, et brancher le RAG et le backend dessus.

## Pourquoi Ollama a son propre conteneur

Ollama charge les modèles (plusieurs Go) en mémoire du GPU et répond aux demandes : « calcule l'embedding de cette phrase », « classe ces passages », « écris la note ». Trois composants de Vigie l'utilisent :

| Modèle | Rôle | Utilisé par |
|---|---|---|
| `qwen3-embedding:0.6b` | transformer une question en vecteur pour la recherche | RAG |
| `qwen3.5:4b` | reclasser les passages trouvés (rerank) | RAG |
| `qwen2.5:7b-instruct` | rédiger la note SAOIECL et répondre au chat | backend |

Vérifié dans le code : `rag_cards/search.py` (les deux premiers) et `config.yaml` → `llm.model` (le troisième).

## Trois notions nouvelles

- **Image toute faite :** `ollama/ollama` est utilisée telle quelle, sans Dockerfile. Elle est **grosse : 8,5 Go** sur disque (elle embarque les bibliothèques CUDA). Le premier téléchargement prend quelques minutes.
- **`--gpus all` :** donne l'accès au GPU. Vous l'avez déjà utilisé en partie 0.
- **Les modèles sont des données, pas du code :** ils vont dans un **volume** (`/root/.ollama` dans le conteneur), jamais dans une image. Sinon chaque rebuild les retélécharge, et l'image ferait 10 Go de plus.

## Étape 1 : lancer Ollama

```powershell
docker run -d --name vigie-ollama `
  --network vigie-net --network-alias ollama `
  --gpus all `
  -v vigie-ollama:/root/.ollama `
  ollama/ollama
```

| Morceau | Signification |
|---|---|
| `--network-alias ollama` | le nom que le RAG et le backend utilisent (`http://ollama:11434`), déjà configuré dans leurs variables. |
| `--gpus all` | accès au GPU. |
| `-v vigie-ollama:/root/.ollama` | le volume qui garde les modèles. |
| pas de `-p` | **on ne publie pas** le port : seuls les autres conteneurs en ont besoin. (Votre Ollama de Windows écoute déjà sur 11434 ; ne pas publier évite tout conflit.) |

Le RAG et le backend ont **déjà** l'adresse `http://ollama:11434` : ils vont trouver Ollama tout seuls dès qu'il existe. Inutile de les recréer.

Vérifiez avec `docker logs vigie-ollama` : le serveur indique qu'il écoute sur le port 11434 et mentionne votre carte NVIDIA (la formulation exacte varie selon la version). Si le journal parle seulement de `cpu`, le GPU n'est pas utilisé : revoyez `--gpus all`.

## Étape 2 : télécharger les modèles dans le conteneur

```powershell
docker exec -it vigie-ollama ollama pull qwen3-embedding:0.6b
docker exec -it vigie-ollama ollama pull qwen3.5:4b
docker exec -it vigie-ollama ollama pull qwen2.5:7b-instruct
```

`docker exec -it vigie-ollama ollama pull X` exécute la commande `ollama pull X` **dans** le conteneur ; elle télécharge le modèle dans `/root/.ollama`, donc dans le volume.

**Tailles :** `qwen3-embedding:0.6b` fait 639 Mo (mesuré). Les deux autres font environ 3 à 5 Go chacun (non mesuré par moi) : prévoyez 8 à 10 Go et du temps. Vous pouvez faire une pause entre deux.

Vérifiez :

```powershell
docker exec vigie-ollama ollama list
```

La liste doit contenir les trois modèles.

**Astuce — éviter de retélécharger :** les modèles sont dans un volume. Tant que vous ne supprimez pas `vigie-ollama`, ils restent, même si vous supprimez et recréez le conteneur. Attention plus tard à `docker compose down -v`, qui supprimerait les volumes (partie 6).

## Étape 3 : vérifier que le GPU est utilisé

```powershell
docker exec vigie-ollama nvidia-smi
```

Au repos, peu de mémoire est utilisée. Maintenant, faites travailler le RAG. Ouvrez un deuxième terminal PowerShell et lancez une recherche réelle (la requête passe par le réseau Docker, depuis un conteneur jetable) :

```powershell
docker run --rm --network vigie-net python:3.11-slim python -c "
import urllib.request, json, time
t = time.time()
req = urllib.request.Request('http://rag:8002/search', data=json.dumps({'query': 'confinement ou évacuation des campings', 'k': 3, 'rerank': False}).encode(), headers={'Content-Type': 'application/json'})
hits = json.load(urllib.request.urlopen(req, timeout=300))['hits']
print(round(time.time() - t, 1), 's')
for h in hits: print('-', h['header'][-70:])
"
```

Pendant ce temps, dans le premier terminal : `docker exec vigie-ollama nvidia-smi` montre la mémoire du GPU qui monte (sur votre machine j'ai mesuré 0,9 Go au repos, dont l'affichage Windows, puis 1,9 Go avec le modèle d'embedding chargé).

Résultats attendus :
- la **première** requête est lente : j'ai mesuré **35 secondes**, car il faut charger le modèle dans la VRAM et l'index dans la mémoire du service ; les suivantes sont bien plus rapides ;
- trois lignes de passages de doctrine s'affichent.

Contrôlez aussi que les deux services voient Ollama : le champ `ollama_reachable` doit passer à `true` dans `Invoke-RestMethod http://localhost:8001/health`, et dans la réponse de `http://rag:8002/health` (même technique que partie 3).

## Étape 4 : tester la note dans l'application

Quand les trois modèles sont téléchargés : ouvrez http://localhost:8080, l'incident Ribaute, l'onglet **Note SAOIECL**, puis **Générer la note**. Le texte doit s'écrire progressivement (c'est `proxy_buffering off` de la partie 4 qui le permet). Puis l'onglet **Doctrine** affiche aussi les extraits cités.

Je n'ai pas exécuté cette étape avec les modèles de 4 et 7 milliards de paramètres : c'est elle qui valide l'ensemble. Si elle échoue, notez le message et dites-le-moi.

## Les limites à connaître sur 6 Go de VRAM

Votre RTX 4050 a **6 Go**. Le modèle de 7 milliards (environ 4,7 Go) et celui de 4 milliards (environ 3,4 Go) ne tiennent **pas ensemble** (tailles approximatives, non mesurées). Ollama les décharge et recharge à tour de rôle : chaque changement de modèle ajoute quelques secondes. C'est déjà le cas en local, ce n'est pas un effet de Docker.

`docker exec vigie-ollama ollama ps` indique quels modèles sont chargés et s'ils tournent sur le GPU (`100% GPU`) ou ont débordé sur le processeur (très lent).

**Astuce :** quittez l'application Ollama de Windows (clic droit sur l'icône de la barre des tâches → Quit) pendant vos tests. Si elle a un modèle chargé, elle occupe de la VRAM et le conteneur en manquera.

## Si ça ne marche pas

| Symptôme | Cause et remède |
|---|---|
| `could not select device driver "" with capabilities: [[gpu]]` | le GPU n'est pas exposé à Docker. Refaites le test de la partie 0. |
| `ollama pull` très lent ou bloqué | c'est un gros téléchargement. Réessayez : il reprend là où il s'est arrêté. |
| `ollama_reachable: false` dans `/health` | `vigie-ollama` n'est pas sur le réseau `vigie-net` avec l'alias `ollama`, ou n'est pas démarré. |
| la recherche répond `503` | Ollama injoignable, ou le modèle d'embedding n'est pas téléchargé (`ollama list`). |
| génération de note très lente | le modèle a débordé sur le processeur (`ollama ps`). Fermez les autres programmes qui utilisent le GPU. |

## Ce que vous savez maintenant

- Les modèles sont des données : volume, jamais image.
- `docker exec -it CONTENEUR commande` exécute une commande à l'intérieur ; ici, pour télécharger des modèles.
- Un service interne n'est pas publié : les autres conteneurs le joignent par son nom.
- La limite de 6 Go de VRAM vient de la machine, pas de Docker.

Suite : [Partie 6, Docker Compose](06-compose.md).
