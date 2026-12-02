# Chatbot & Agent IA RAG — SC26

Projet d'apprentissage pas à pas pour concevoir, évaluer et optimiser un chatbot et agent IA RAG sur les PDF SC26 (suivi dans `second-cerveau`, projet **Chatbot RAG SC26**).

## Structure du dépôt

```text
├── data/
│   ├── pdfs/                    # Copie tes PDF SC26 ici (ignorés par git)
│   ├── golden_dataset.example.json
│   └── golden_dataset.json      # Copie ton Golden Dataset ici
├── src/rag_sc26/                # Version Python + uv (mode guidé pas à pas)
│   ├── config.py                # Paramètres centralisés (modèles, chunking, top_k)
│   ├── models.py                # Modèles Pydantic (DocumentPage, Chunk, GenerationTrace)
│   ├── ingest.py                # Étape 1 : extraction PDF (PyMuPDF)
│   ├── chunking.py              # Étape 2 : découpage fixe + overlap 15 %
│   ├── index.py                 # Étape 3 : embeddings Gemini + ChromaDB
│   ├── retrieve.py              # Étape 4 : recherche vectorielle top-k
│   ├── generate.py              # Étape 5 : prompt ancré [fichier, p. X] + trace JSON
│   └── cli.py                   # Étape 6 : CLI `ingest` et `ask`
├── tests/
│   └── test_baseline.py         # Tests unitaires pour valider chaque étape
├── colab/
│   └── CHALLENGES.md            # Version Google Colab (mode challenge GPU)
├── .env.example                 # Modèle pour ta clé GEMINI_API_KEY
└── pyproject.toml
```

## Démarrage rapide (local avec `uv`)

1. **Copier tes données** :
   - Place tes PDF dans `data/pdfs/`
   - Place ton Golden Dataset dans `data/golden_dataset.json` (voir `data/golden_dataset.example.json` pour le format)
2. **Configurer la clé API** :
   ```bash
   cp .env.example .env
   # Ajoute ta GEMINI_API_KEY dans .env
   ```
3. **Installer les dépendances** :
   ```bash
   uv sync --extra dev
   ```
4. **Coder et tester étape par étape** :
   - Implémente les `TODO` dans l'ordre : `ingest.py` → `chunking.py` → `index.py` → `retrieve.py` → `generate.py`
   - Vérifie les briques avec :
     ```bash
     uv run pytest
     ```
   - Puis teste de bout en bout :
     ```bash
     uv run python -m rag_sc26.cli ingest
     uv run python -m rag_sc26.cli ask "Ta question sur SC26 ?"
     ```

## Feuille de route (Second cerveau)

- **#130** — Pipeline PDF et chatbot RAG baseline (`v0`) *(en cours)*
- **#131** — Suite d'évaluation automatisée (`Recall@k`, `Precision@k`, `MRR`, `Hit Rate`, `Faithfulness`, abstention)
- **#132** — Optimisation axe par axe A/B (`v0` → `v5` : Docling, Contextual Retrieval, BM25+RRF, Reranking)
- **#133** — Couche Agent IA outillé + tests de robustesse
