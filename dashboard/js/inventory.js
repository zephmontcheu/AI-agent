(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard) {
    throw new Error("RAGDashboard must be initialized before inventory.js");
  }

  var entries = [
    // Root baseline files
    {
      path: "README.md",
      kind: "file",
      concepts: ["C01", "C10"],
      status: "implemented",
      note: "Documentation principale : architecture RAG SC26, démarrage uv, et feuille de route (#130–#133)."
    },
    {
      path: "pyproject.toml",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Dépendances Python (google-genai, pymupdf, chromadb, pydantic, python-dotenv) et configuration hatchling/pytest."
    },
    {
      path: "uv.lock",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Fichier de verrouillage uv garantissant la reproductibilité exacte des versions installées."
    },
    {
      path: ".env.example",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Modèle de configuration listant la variable d'environnement GEMINI_API_KEY (aucun secret stocké)."
    },
    {
      path: ".gitignore",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Exclut .env, .venv/, chroma_db/, traces/, reports/ et les PDF bruts du suivi Git."
    },

    // Data files & corpus PDFs
    {
      path: "data/pdfs/.gitkeep",
      kind: "file",
      concepts: ["C01", "C02"],
      status: "implemented",
      note: "Marqueur conservant le dossier data/pdfs/ dans Git alors que les PDF sont ignorés."
    },
    {
      path: "data/pdfs/DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      kind: "file",
      concepts: ["C02", "C03", "C08"],
      status: "implemented",
      note: "PDF SC26 ClusterCockpit (pages 1..71) utilisé pour l'ingestion, le chunking et les questions d'évaluation."
    },
    {
      path: "data/pdfs/DOCUMENTATION-HPC-WORKSPACE.pdf",
      kind: "file",
      concepts: ["C02", "C03", "C08"],
      status: "implemented",
      note: "PDF SC26 HPC Workspace (couverture en page 0 + marqueurs 1 / 58 .. 58 / 58) testant detect_printed_page_offset."
    },
    {
      path: "data/pdfs/DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf",
      kind: "file",
      concepts: ["C02", "C08"],
      status: "implemented",
      note: "PDF SC26 Llama2 Benchmark Helma avec tableaux numériques et métriques de performance."
    },
    {
      path: "data/pdfs/SCC26_Final_Hardware_Architecture__Edit_.pdf",
      kind: "file",
      concepts: ["C02", "C08", "C09"],
      status: "implemented",
      note: "PDF SC26 d'architecture matérielle finale (4e document du corpus, couverture multi-hop et table_numeric)."
    },
    {
      path: "data/golden_dataset.example.json",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Exemple minimal du schéma Golden Dataset (EvalSample) servant de gabarit."
    },
    {
      path: "data/rag-evaluation-dataset.json",
      kind: "file",
      concepts: ["C08", "C09"],
      status: "implemented",
      note: "Jeu d'évaluation complet de 61 questions réparties en 6 catégories (factual, table_numeric, multi_hop, field, edge_case, unanswerable)."
    },

    // Colab Challenges & Roadmap
    {
      path: "colab/CHALLENGES.md",
      kind: "file",
      concepts: ["C10"],
      status: "roadmap",
      note: "Cahier des charges Colab (#132) : embeddings locaux GPU T4 (bge-m3/e5), Docling vs PyMuPDF, Cross-Encoder reranking."
    },

    // Source Python modules (src/rag_sc26)
    {
      path: "src/rag_sc26/__init__.py",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Point d'entrée du package Python rag_sc26."
    },
    {
      path: "src/rag_sc26/config.py",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Paramètres centralisés (Settings, ROOT_DIR, chunk_size_chars=2400, chunk_overlap_chars=360, top_k=5, temperature=0.1, modèles Gemini)."
    },
    {
      path: "src/rag_sc26/models.py",
      kind: "file",
      concepts: ["C01"],
      status: "implemented",
      note: "Contrats Pydantic v0 : DocumentPage, Chunk, RetrievedChunk et GenerationTrace."
    },
    {
      path: "src/rag_sc26/cli.py",
      kind: "file",
      concepts: ["C01", "C08", "C09"],
      status: "implemented",
      note: "Interface CLI exposant les sous-commandes ingest, ask et eval."
    },
    {
      path: "src/rag_sc26/ingest.py",
      kind: "file",
      concepts: ["C02"],
      status: "implemented",
      note: "Extraction PDF via PyMuPDF (load_pdfs), filtrage des pages vides et alignement detect_printed_page_offset."
    },
    {
      path: "src/rag_sc26/chunking.py",
      kind: "file",
      concepts: ["C03"],
      status: "implemented",
      note: "Découpage par fenêtre glissante (chunk_pages), pas step = chunk_size - overlap, identifiants déterministes et garde de fin."
    },
    {
      path: "src/rag_sc26/index.py",
      kind: "file",
      concepts: ["C04", "C05"],
      status: "implemented",
      note: "Embeddings Gemini RETRIEVAL_DOCUMENT par lots (batch_size=50) et indexation ChromaDB HNSW cosinus idempotente avec purge des IDs obsolètes."
    },
    {
      path: "src/rag_sc26/retrieve.py",
      kind: "file",
      concepts: ["C04", "C06"],
      status: "implemented",
      note: "Embedding requête RETRIEVAL_QUERY, interrogation ChromaDB top_k et conversion score = 1.0 - distance."
    },
    {
      path: "src/rag_sc26/generate.py",
      kind: "file",
      concepts: ["C07"],
      status: "implemented",
      note: "Prompt système strict (SYSTEM_PROMPT), format_context avec [fichier, p. X], génération ancrée et écriture de trace JSON."
    },
    {
      path: "src/rag_sc26/visualize.py",
      kind: "file",
      concepts: ["C02", "C03", "C05", "C06", "C07"],
      status: "implemented",
      note: "Générateur des rapports visuels HTML step1 à step5 et cache PNG des pages PDF (_render_pdf_pages_cached)."
    },
    {
      path: "src/rag_sc26/explore_embeddings.py",
      kind: "file",
      concepts: ["C04"],
      status: "implemented",
      note: "Analyse PCA 3D via SVD NumPy (_pca_3d), matrice de similarité cosinus, mesure d'anisotropie et encodage Float32/Int16."
    },
    {
      path: "src/rag_sc26/eval_models.py",
      kind: "file",
      concepts: ["C08", "C09"],
      status: "implemented",
      note: "Modèles Pydantic d'évaluation (#131) : EvalSample, CrossDocRef, RetrievalMetrics, CitationCheck, JudgeResult, ErrorBucket, EvalReport."
    },
    {
      path: "src/rag_sc26/eval_metrics.py",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Calculs déterministes : Hit Rate@k, Recall@k, Precision@k, MRR, CITATION_PATTERN, _percentile et classify_error_bucket."
    },
    {
      path: "src/rag_sc26/eval_judge.py",
      kind: "file",
      concepts: ["C09"],
      status: "implemented",
      note: "Évaluation LLM-as-a-Judge (judge_answer, JUDGE_SYSTEM_PROMPT, temperature=0.0, schéma structuré JudgeResult)."
    },
    {
      path: "src/rag_sc26/evaluate.py",
      kind: "file",
      concepts: ["C09"],
      status: "implemented",
      note: "Orchestrateur d'évaluation avec retry exponentiel (_call_with_retry), agrégation par catégorie et rapport Markdown/JSON."
    },
    {
      path: "src/rag_sc26/eval_dashboard.py",
      kind: "file",
      concepts: ["C09", "C10"],
      status: "implemented",
      note: "Générateur du dashboard d'évaluation HTML XSS-safe (render_dashboard_html), distribution des rangs et recommandations (#132)."
    },
    {
      path: "src/rag_sc26/visualize_eval.py",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Rapport visuel pédagogique step7_eval_metrics.html illustrant les métriques déterministes."
    },

    // Baseline & Evaluation Tests
    {
      path: "tests/test_baseline.py",
      kind: "file",
      concepts: ["C02", "C03", "C07"],
      status: "implemented",
      note: "5 tests unitaires validant l'ingestion PDF, le décalage de pages imprimées, le chunking avec overlap et format_context."
    },
    {
      path: "tests/test_eval.py",
      kind: "file",
      concepts: ["C08", "C09"],
      status: "implemented",
      note: "11 tests validant les métriques IR, les citations multi-pages/cross-doc, le jeu de 61 questions, le juge et la sûreté DOM XSS."
    },

    // Generated HTML/JSON/MD reports
    {
      path: "reports/step1_ingest.html",
      kind: "file",
      concepts: ["C02"],
      status: "implemented",
      note: "Rapport visuel généré pour l'étape 1 (aperçu des pages extraites et décalage détecté)."
    },
    {
      path: "reports/step2_chunking.html",
      kind: "file",
      concepts: ["C03"],
      status: "implemented",
      note: "Rapport visuel généré pour l'étape 2 (découpage en chunks et zones de chevauchement)."
    },
    {
      path: "reports/step3_index.html",
      kind: "file",
      concepts: ["C05"],
      status: "implemented",
      note: "Rapport visuel généré pour l'étape 3 (état de la collection ChromaDB sc26_v0)."
    },
    {
      path: "reports/step4_retrieve.html",
      kind: "file",
      concepts: ["C06"],
      status: "implemented",
      note: "Rapport visuel généré pour l'étape 4 (top-k chunks récupérés et scores cosinus)."
    },
    {
      path: "reports/step5_generate.html",
      kind: "file",
      concepts: ["C07"],
      status: "implemented",
      note: "Rapport visuel généré pour l'étape 5 (réponse générée, citations et trace associée)."
    },
    {
      path: "reports/step7_eval_metrics.html",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Rapport visuel généré pour l'étape 7 (illustration des métriques d'évaluation)."
    },
    {
      path: "reports/embeddings_explorer.html",
      kind: "file",
      concepts: ["C04"],
      status: "implemented",
      note: "Explorateur 3D PCA interactif des 270 vecteurs de sc26_v0 et de leur anisotropie."
    },
    {
      path: "reports/eval_v0.json",
      kind: "file",
      concepts: ["C09"],
      status: "implemented",
      note: "Résultats complets JSON de l'évaluation v0 avec LLM-as-a-Judge (61 questions, Hit@5 90.9%, MRR 0.798)."
    },
    {
      path: "reports/eval_v0.md",
      kind: "file",
      concepts: ["C09"],
      status: "implemented",
      note: "Synthèse Markdown générée de l'évaluation v0 avec ventilations par catégorie et erreurs."
    },
    {
      path: "reports/dashboard_v0.html",
      kind: "file",
      concepts: ["C09", "C10"],
      status: "implemented",
      note: "Dashboard HTML complet de la campagne eval_v0 incluant le diagnostic et les pistes #132."
    },
    {
      path: "reports/eval_v0-no-judge.json",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Résultats JSON de l'évaluation déterministe v0 sans appel au juge LLM."
    },
    {
      path: "reports/eval_v0-no-judge.md",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Synthèse Markdown de l'évaluation déterministe v0 sans juge LLM."
    },
    {
      path: "reports/dashboard_v0-no-judge.html",
      kind: "file",
      concepts: ["C08"],
      status: "implemented",
      note: "Dashboard HTML de l'évaluation v0 centré sur les métriques déterministes."
    },

    // Directory-level artifact stores
    {
      path: "reports/pages/",
      kind: "dir",
      concepts: ["C02"],
      status: "implemented",
      note: "Cache d'images PNG des pages PDF rendues pour la vérification visuelle de l'étape 1."
    },
    {
      path: "traces/",
      kind: "dir",
      concepts: ["C07"],
      status: "implemented",
      note: "Répertoire des traces JSON (GenerationTrace) enregistrant question, chunks, latence et tokens."
    },
    {
      path: "chroma_db/",
      kind: "dir",
      concepts: ["C05"],
      status: "implemented",
      note: "Base vectorielle ChromaDB persistante (collection sc26_v0 : 270 vecteurs × 3072 dims, sqlite3 + index HNSW)."
    }
  ];

  dashboard.registerInventory({ entries: entries });
})(typeof window !== "undefined" ? window : globalThis);
