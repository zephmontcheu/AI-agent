# Chatbot & Agent IA RAG — SC26

Système **RAG (Retrieval-Augmented Generation)** et **Agent IA outillé (ReAct / Tool Calling)** sur la documentation technique de la compétition **SC26**, conçu et optimisé itérativement de `v0` (baseline) jusqu'à `v5` + couche Agent (`#133`).

## Résultats (`v5` & Agent `#133`)

Évaluation automatisée sur le Golden Dataset (`61` questions — `reports/eval_v5.json`) :

| Métrique | Score (`v5`) |
| --- | --- |
| **Hit Rate@5** | **98.2 %** |
| **Recall@5** | **90.5 %** |
| **MRR** | **98.2 %** |
| **Exactitude citations** | **98.2 %** |
| **Faithfulness (LLM-as-a-Judge)** | **100 %** |
| **Answer Relevance** | **97.8 %** |
| **Abstention hors-corpus** | **100 %** |

Suite de robustesse Agent IA (`rag_sc26.agent.robustness`) : **5/5 scénarios réussis** (question ambiguë, multi-tours avec coréférence + calcul, comparaison multi-PDF, résistance à l'injection de prompt, abstention hors-corpus).

## Structure du dépôt

```text
├── data/
│   ├── pdfs/                        # PDF SC26 locaux (ignorés par git)
│   ├── golden_dataset.example.json
│   └── golden_dataset.json          # Golden Dataset (61 questions)
├── dashboard/                       # Dashboard statique de suivi & inventaire
├── src/rag_sc26/
│   ├── config/                      # Configurations versionnées (BaseSettings, V0..V5Settings)
│   ├── models.py                    # Modèles Pydantic (Chunk, RetrievedChunk, GenerationTrace)
│   ├── v0/                          # Baseline : ingest PyMuPDF, chunking fixe, ChromaDB, retrieve, generate
│   ├── v1/                          # Axe 1 : parsing PDF enrichi (tableaux, titres, pages imprimées)
│   ├── v2/                          # Axe 2 : chunking structurel (sections, tableaux)
│   ├── v3/                          # Axe 3 : recherche hybride Dense + BM25 + RRF
│   ├── v4/                          # Axe 4 : reranking (FlashRank / Gemini listwise)
│   ├── v5/                          # Axe 5 : prompt système strict [fichier.pdf, p. X], temperature=0.0
│   ├── agent/                       # Couche Agent IA (#133)
│   │   ├── models.py                # ToolCallRecord, AgentTurnTrace
│   │   ├── tools.py                 # list_documents, search_docs, read_adjacent_pages, calculate (AST)
│   │   ├── loop.py                  # AgentSession (boucle ReAct bornée + mémoire multi-tours)
│   │   └── robustness.py            # Suite adversariale & rapport HTML (agent_robustness.html)
│   ├── evaluate.py & eval_judge.py  # Évaluation retrieval + LLM-as-a-Judge
│   ├── eval_dashboard.py            # Génération des dashboards HTML d'évaluation
│   └── cli.py                       # CLI : ingest, ask, eval, chat
├── tests/                           # Tests unitaires (baseline, v1..v5, agent, dashboard)
├── .env.example                     # Modèle pour GEMINI_API_KEY
└── pyproject.toml
```

## Démarrage rapide (local avec `uv`)

1. **Configurer les données et la clé API** :
   - Place tes PDF SC26 dans `data/pdfs/`
   - Copie `.env.example` vers `.env` et renseigne `GEMINI_API_KEY` :
     ```bash
     cp .env.example .env
     ```
2. **Installer les dépendances** :
   ```bash
   uv sync --extra dev
   ```
3. **Indexer les documents** :
   ```bash
   uv run python -m rag_sc26.cli ingest
   ```
4. **Utiliser le chatbot RAG ou l'Agent IA** :
   ```bash
   # Question ponctuelle (pipeline RAG)
   uv run python -m rag_sc26.cli ask "Quel est le speedup de LLaMA 2 entre 8 et 16 GPU ?"

   # Mode conversationnel multi-tours avec outils (Agent IA)
   uv run python -m rag_sc26.cli chat
   ```
5. **Évaluer & tester** :
   ```bash
   # Tests unitaires
   uv run pytest

   # Évaluation complète sur le Golden Dataset
   uv run python -m rag_sc26.cli eval --version v5

   # Suite de robustesse de l'Agent IA (génère reports/agent_robustness.html)
   uv run python -m rag_sc26.agent.robustness
   ```

## Feuille de route (Second cerveau)

- [x] **#130** — Pipeline PDF et chatbot RAG baseline (`v0`)
- [x] **#131** — Suite d'évaluation automatisée (`Recall@k`, `Precision@k`, `MRR`, `Hit Rate`, `Faithfulness`, abstention)
- [x] **#132** — Optimisation axe par axe A/B (`v0` → `v5`)
- [x] **#133** — Couche Agent IA outillé + tests de robustesse
