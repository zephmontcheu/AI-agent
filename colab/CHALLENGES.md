# Challenges Google Colab — RAG SC26

Mode **Challenge** : ici, pas de squelette guidé — tu as uniquement le cahier des charges et les critères d'acceptation. Implémente tes notebooks dans `colab/notebooks/`, puis demande-moi une **code review** et une analyse des métriques.

---

## Challenge 1 — Ingestion & Embeddings sur GPU (Colab)

**Objectif** : Reproduire la baseline `v0` dans un notebook Colab autonome connecté à tes PDFs (Google Drive ou clone de ce repo) et mesurer le temps d'ingestion.

**Cahier des charges** :
1. Installer `pymupdf` et `sentence-transformers` (ou `google-genai`).
2. Extraire tous les PDF de `data/pdfs/` en conservant `(source, page, text)`.
3. Comparer **en pratique** un modèle d'embedding local sur GPU T4 (ex. `BAAI/bge-m3` ou `intfloat/multilingual-e5-base`) vs `gemini-embedding-001`.
4. Sauvegarder les chunks + vecteurs et vérifier la recherche `top_k=5` sur 3 questions de ton `golden_dataset.json`.

**Critères de validation** :
- Chaque résultat retourné affiche `[fichier, p. X]` et son score cosinus.
- Tu peux expliquer la différence de latence et de qualité entre l'embedding local GPU et l'API Gemini.

---

## Challenge 2 — Parsing avancé (Docling) vs PyMuPDF (Tâche #132, Axe 1)

**Objectif** : Mesurer sur GPU Colab pourquoi un parseur structuré (Docling) bat ou non un extracteur brut (`PyMuPDF`) sur les tableaux et titres des PDF SC26.

**Cahier des charges** :
1. Exécuter `docling` sur un PDF SC26 contenant des tableaux ou schémas.
2. Exporter en Markdown en préservant la hiérarchie des titres et les tableaux.
3. Comparer côte à côte 2 pages complexes extraites par `PyMuPDF` vs `Docling`.
4. Brancher l'extraction `Docling` sur ton `Golden Dataset` et mesurer l'impact sur `Recall@5` et `MRR`.

---

## Challenge 3 — Reranking Cross-Encoder sur GPU (Tâche #132, Axe 4)

**Objectif** : Ajouter un modèle Cross-Encoder (`BAAI/bge-reranker-v2-m3`) sur GPU pour réordonner le `top-20` vers `top-5`.

**Cahier des charges** :
1. Récupérer les 20 meilleurs chunks (bi-encoder ou hybride BM25+dense).
2. Scorer les 20 paires `(question, chunk)` avec `FlagEmbedding` / `sentence-transformers` `CrossEncoder`.
3. Ne garder que le `top-5` après reranking.
4. Mesurer le gain sur `Recall@5`, `MRR` et le surcoût de latence (ms/requête).
