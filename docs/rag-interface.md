# Interface avec le RAG Doctrinal (Firefighter-RAG)

Ce document détaille l'architecture et l'interface d'intégration entre le système **Wildfire Planning Cell Assistant** (`cell`) et le sous-système doctrinal préexistant **Firefighter-RAG** situé dans `D:\DATA\firefighter-rag`.

---

## 1. Description du moteur RAG existant (`FirefighterRAGEngine`)

Le composant doctrinal est implémenté dans `D:\DATA\firefighter-rag\rag_engine.py` et configuré par `D:\DATA\firefighter-rag\config.py`.

### 1.1 Composants clés
- **Base vectorielle** : Qdrant embarqué (`qdrant_client`), stocké localement dans `D:\DATA\firefighter-rag\qdrant_db`.
- **Collection** : `french_firefighter_gdo` (dimension 1024).
- **Modèle d'embedding** : `BAAI/bge-m3` (exécution via `SentenceTransformer`, normalisation L2).
- **Reranker** : `Alibaba-NLP/gte-multilingual-reranker-base` (CrossEncoder max_length 512).
- **Corpus documentaire** : 17 guides de doctrine opérationnelle et tactique des sapeurs-pompiers de France (GDO / GTO / Annexes Feux de Forêt et d'Espaces Naturels).

### 1.2 Structure des chunks (`RetrievedChunk`)
Chaque passage retourné possède la structure suivante :
- `text`: Texte intégral du paragraphe ou de la sous-section.
- `source_file`: Fichier source PDF d'origine (ex: `GDO_FDF_2020.pdf`).
- `title`: Titre du document ou de la section parente.
- `section`: Intitulé de la sous-section ou chapitre.
- `cosine_score`: Score de similarité cosinus de la recherche vectorielle dense.
- `rerank_score`: Score de pertinence sémantique du CrossEncoder (si `rerank=True`).

---

## 2. Contraintes d'exécution et verrouillage (R-1, R-2)

1. **Verrouillage exclusif Qdrant (R-1)** :
   La base Qdrant locale sur disque utilise un verrou exclusif via `portalocker`. Deux processus ne peuvent pas ouvrir la base simultanément en écriture/lecture directe. Un seul composant `DoctrineRetriever` doit posséder l'accès dans l'application, et les requêtes sont sérialisées.
2. **Environnement d'exécution Python (R-2)** :
   Le moteur RAG requiert CUDA, `sentence_transformers` et `qdrant_client`. Il dispose de son propre environnement virtuel à `D:\DATA\firefighter-rag\.venv`. `DoctrineRetriever` supporte aussi bien l'appel via sous-processus JSON IPC que l'import in-process direct.
3. **Mode déconnecté / Test (`FakeRetriever`)** :
   Pour garantir des tests unitaires ultra-rapides (< 1s), indépendants du GPU et utilisables sans charger les modèles de deep learning en mémoire, `FakeRetriever` fournit des réponses déterministes et simule fidèlement les passages doctrinaux.

---

## 3. Schéma de passage doctrinal (`DoctrinePassage`)

L'assistant normalise chaque résultat sous la forme d'un objet `DoctrinePassage` enrichi d'un identifiant de citation unique `citation_id` (`D1`, `D2`, etc.) :

```json
{
  "citation_id": "D1",
  "text": "L'effet de cheminée se produit dans les talwegs étroits orientés dans le lit du vent...",
  "source_file": "GDO_Feux_de_Forets_2020.pdf",
  "title": "Comportement du feu en topographie accidentée",
  "section": "Talwegs et couloirs aérologiques",
  "cosine_score": 0.84,
  "rerank_score": 0.92,
  "query": "effet de cheminée talweg vent",
  "rule_id": "chimney_thalweg",
  "finding_ids": ["terrain:thalweg:1"]
}
```

Les citations sont dédupliquées par contenu/source et plafonnées à 8 requêtes par note opérationnelle (A-16).
