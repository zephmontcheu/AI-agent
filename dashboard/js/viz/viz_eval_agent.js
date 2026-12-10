(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard || typeof dashboard.registerVisualizer !== "function") {
    throw new Error("RAGDashboard must be loaded before viz_eval_agent.js");
  }

  /* ========================================================================
     Données statiques embarquées (issues de reports/eval_v0.json, traces/,
     src/rag_sc26/ et colab/CHALLENGES.md — zéro requête réseau)
     ======================================================================== */

  var C06_CANDIDATES = [
    {
      rank: 1,
      source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      page: 8,
      chunkId: "DOCUMENTATION-CLUSTERCOCKPIT.pdf::p8::c0",
      score: 0.812,
      tokens: 615,
      isTarget: false,
      label: "Flux métriques/jobs/GraphQL",
      excerpt: "cc-metric-collector -> POST /api/write/?cluster=pantheon, cc-slurm-adapter -> /api/jobs/, cc-mcp -> GraphQL /query."
    },
    {
      rank: 2,
      source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      page: 7,
      chunkId: "DOCUMENTATION-CLUSTERCOCKPIT.pdf::p7::c0",
      score: 0.789,
      tokens: 605,
      isTarget: true,
      label: "CIBLE 1 — Hébergement sur router.segfault",
      excerpt: "Le backend ClusterCockpit (cc-backend) et le kiosk web tournent sur router.segfault (Debian 13) et écoutent sur les flux internes."
    },
    {
      rank: 3,
      source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      page: 9,
      chunkId: "DOCUMENTATION-CLUSTERCOCKPIT.pdf::p9::c0",
      score: 0.764,
      tokens: 620,
      isTarget: false,
      label: "Anatomie JWT & AuthMetricStoreAPI",
      excerpt: "Trois portes d'entrée cc-backend : AuthMetricStoreAPI sans filtre IP, AuthAPI avec api-allowed-ips, GraphQL secured."
    },
    {
      rank: 4,
      source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      page: 38,
      chunkId: "DOCUMENTATION-CLUSTERCOCKPIT.pdf::p38::c0",
      score: 0.741,
      tokens: 590,
      isTarget: false,
      label: "Collecteur RPM & slurp api.jwt",
      excerpt: "Installation cc-metric-collector-0.8.6-1.alma9.x86_64.rpm, vérification SHA-256 et lecture mémoire de /var/lib/clustercockpit/api.jwt."
    },
    {
      rank: 5,
      source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      page: 6,
      chunkId: "DOCUMENTATION-CLUSTERCOCKPIT.pdf::p6::c1",
      score: 0.718,
      tokens: 585,
      isTarget: false,
      label: "Vue d'ensemble contrat cluster.json",
      excerpt: "Le contrat unique inventory/clustercockpit.json évite la divergence entre collecteurs et tableaux de bord."
    },
    {
      rank: 6,
      source: "SCC26_Final_Hardware_Architecture__Edit_.pdf",
      page: 2,
      chunkId: "SCC26_Final_Hardware_Architecture__Edit_.pdf::p2::c0",
      score: 0.695,
      tokens: 610,
      isTarget: true,
      label: "CIBLE 2 — Mini-PC, 2 NIC & port trunk",
      excerpt: "Le routeur Debian 13 (mini-PC) dispose de deux interfaces physiques dont un port trunk 802.1Q relié au commutateur managé du cluster."
    },
    {
      rank: 7,
      source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
      page: 60,
      chunkId: "DOCUMENTATION-CLUSTERCOCKPIT.pdf::p60::c1",
      score: 0.674,
      tokens: 575,
      isTarget: false,
      label: "Serveur MCP cc-mcp sur headnode",
      excerpt: "Copie files/cc-mcp vers /usr/local/bin/cc-mcp et écrit /etc/cc-mcp.json avec six outils à divulgation progressive."
    },
    {
      rank: 8,
      source: "SCC26_Final_Hardware_Architecture__Edit_.pdf",
      page: 1,
      chunkId: "SCC26_Final_Hardware_Architecture__Edit_.pdf::p1::c0",
      score: 0.651,
      tokens: 600,
      isTarget: false,
      label: "Topologie 4 VLANs & pare-feu",
      excerpt: "Quatre sous-réseaux logiques isolés sur le commutateur managé et interconnectés par le boîtier pare-feu."
    },
    {
      rank: 9,
      source: "DOCUMENTATION-HPC-WORKSPACE.pdf",
      page: 22,
      chunkId: "DOCUMENTATION-HPC-WORKSPACE.pdf::p22::c0",
      score: 0.638,
      tokens: 595,
      isTarget: false,
      label: "Compte système hpc-workspace",
      excerpt: "Tâche Ansible sur nfs_master : shell /sbin/nologin, password_lock et absence de répertoire personnel."
    },
    {
      rank: 10,
      source: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf",
      page: 33,
      chunkId: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf::p33::c0",
      score: 0.622,
      tokens: 580,
      isTarget: false,
      label: "Benchmark Helma 8/16 GPU H100",
      excerpt: "Tableau récapitulatif des soumissions validées (8 GPU vs 16 GPU) et analyse énergétique sur Helma."
    }
  ];

  var C07_TRACE_SAMPLE = {
    question: "Quel paramètre doit-on utiliser pour le training de LLaMA sur 12 GPU H200 ?",
    retrieved_chunks: [
      { chunk_id: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf::p12::c0", source: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", page: 12, score: 0.7749 },
      { chunk_id: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf::p28::c0", source: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", page: 28, score: 0.7732 },
      { chunk_id: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf::p30::c0", source: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", page: 30, score: 0.7631 },
      { chunk_id: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf::p40::c0", source: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", page: 40, score: 0.7595 },
      { chunk_id: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf::p33::c0", source: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", page: 33, score: 0.7581 }
    ],
    system_prompt_rules: [
      {
        id: "r1",
        num: "1",
        title: "Ancrage strict au contexte",
        text: "1. Réponds UNIQUEMENT à partir des extraits fournis dans le contexte."
      },
      {
        id: "r2",
        num: "2",
        title: "Citation systématique [fichier, p. X]",
        text: "2. Cite systématiquement tes sources au format exact [nom_du_fichier.pdf, p. X] après chaque fait important."
      },
      {
        id: "r3",
        num: "3",
        title: "Abstention explicite sans extrapolation",
        text: "3. Si les extraits ne permettent pas de répondre avec certitude, dis-le clairement (« Je ne trouve pas cette information dans les documents fournis. ») sans inventer ni extrapoler."
      }
    ],
    formatted_context_preview:
      "[Source: DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 28]\n\n" +
      "6.1 Parallélisme : Tensor Parallelism (TP) = 4 (confiné strictement à l'intérieur de chaque nœud), Sequence Parallelism (SP) = 1.\n\n---\n\n" +
      "[Source: DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 33]\n\n" +
      "7.1 Tableau récapitulatif des soumissions validées (8 GPU vs 16 GPU sur GPU H100 SXM5).\n\n---\n\n" +
      "[Source: DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 40]\n\n" +
      "10.2 Analyse comparative des soumissions MLPerf Training v6.0 sur des GPU H200 NVL (8 GPU dans un nœud) ; aucun essai à 12 GPU n'est documenté.",
    latency_ms: 7434.3,
    prompt_tokens: 4192,
    output_tokens: 102
  };

  var C08_DEFAULT_SLOTS = [
    { id: "s1", source: "DOCUMENTATION-HPC-WORKSPACE.pdf", page: 18, score: 0.81, note: "Distracteur autre PDF" },
    { id: "s2", source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf", page: 7, score: 0.79, note: "Cible 1 (routeur & backend)" },
    { id: "s3", source: "DOCUMENTATION-HPC-WORKSPACE.pdf", page: 18, score: 0.76, note: "Distracteur autre PDF" },
    { id: "s4", source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf", page: 7, score: 0.74, note: "2e chunk de la cible p. 7" },
    { id: "s5", source: "DOCUMENTATION-HPC-WORKSPACE.pdf", page: 18, score: 0.70, note: "Distracteur autre PDF" }
  ];

  var EVAL_V0_CATEGORIES = [
    {
      category: "factual",
      count: 15,
      hit_rate: 0.8,
      recall_at_k: 0.7333,
      precision_at_k: 0.24,
      mrr: 0.6222,
      citation_match_rate: 0.6,
      faithfulness: 1.0,
      answer_relevance: 0.9333,
      abstention_accuracy: null,
      latency_p50_ms: 5942.41,
      latency_p95_ms: 7746.0,
      buckets: { ok: 12, retrieval_miss: 3, generation_error: 0 }
    },
    {
      category: "table_numeric",
      count: 12,
      hit_rate: 0.9167,
      recall_at_k: 0.9167,
      precision_at_k: 0.2167,
      mrr: 0.8194,
      citation_match_rate: 0.9167,
      faithfulness: 1.0,
      answer_relevance: 0.9417,
      abstention_accuracy: null,
      latency_p50_ms: 8184.17,
      latency_p95_ms: 20110.85,
      buckets: { ok: 11, retrieval_miss: 1, generation_error: 0 }
    },
    {
      category: "multi_hop",
      count: 12,
      hit_rate: 1.0,
      recall_at_k: 0.7306,
      precision_at_k: 0.5167,
      mrr: 0.9375,
      citation_match_rate: 0.9167,
      faithfulness: 1.0,
      answer_relevance: 0.8917,
      abstention_accuracy: null,
      latency_p50_ms: 10134.09,
      latency_p95_ms: 15834.58,
      buckets: { ok: 10, retrieval_miss: 0, generation_error: 2 }
    },
    {
      category: "field",
      count: 10,
      hit_rate: 1.0,
      recall_at_k: 0.9,
      precision_at_k: 0.46,
      mrr: 0.9,
      citation_match_rate: 1.0,
      faithfulness: 1.0,
      answer_relevance: 0.985,
      abstention_accuracy: null,
      latency_p50_ms: 9863.07,
      latency_p95_ms: 13741.7,
      buckets: { ok: 10, retrieval_miss: 0, generation_error: 0 }
    },
    {
      category: "edge_case",
      count: 6,
      hit_rate: 0.8333,
      recall_at_k: 0.75,
      precision_at_k: 0.3333,
      mrr: 0.75,
      citation_match_rate: 0.8333,
      faithfulness: 1.0,
      answer_relevance: 0.9167,
      abstention_accuracy: null,
      latency_p50_ms: 7171.8,
      latency_p95_ms: 15685.33,
      buckets: { ok: 5, retrieval_miss: 1, generation_error: 0 }
    },
    {
      category: "unanswerable",
      count: 6,
      hit_rate: null,
      recall_at_k: null,
      precision_at_k: null,
      mrr: null,
      citation_match_rate: null,
      faithfulness: 1.0,
      answer_relevance: 1.0,
      abstention_accuracy: 1.0,
      latency_p50_ms: 6185.57,
      latency_p95_ms: 7678.5,
      buckets: { ok: 6, retrieval_miss: 0, generation_error: 0 }
    }
  ];

  var EVAL_V0_FAILURES = [
    {
      index: 4,
      category: "factual",
      bucket: "retrieval_miss",
      target: "SCC26_Final_Hardware_Architecture__Edit_.pdf pp. 1, 2",
      question: "Quel système d'exploitation et quelle distribution Linux font fonctionner la machine mini-PC dédiée au filtrage réseau et au routage ?",
      judgeNote: "Identifie Debian 13 via ClusterCockpit p.7 mais manque le PDF Hardware (pp. 1, 2)."
    },
    {
      index: 10,
      category: "multi_hop",
      bucket: "generation_error",
      target: "DOCUMENTATION-CLUSTERCOCKPIT.pdf pp. 6, 7",
      question: "Sur quelle machine le backend ClusterCockpit est-il hébergé, et comment ce serveur est-il connecté au reste du cluster ?",
      judgeNote: "Hit rang 1 sur ClusterCockpit, mais la partie matérielle (mini-PC, 2 NIC, port trunk) manque dans le top-5."
    },
    {
      index: 18,
      category: "factual",
      bucket: "retrieval_miss",
      target: "DOCUMENTATION-HPC-WORKSPACE.pdf pp. 22, 42",
      question: "Comment le compte système hpc-workspace est-il verrouillé sur le nœud de tête lors de son initialisation ?",
      judgeNote: "Retrouve une autre page Ansible décrivant /sbin/nologin et password_lock mais rate pp. 22, 42."
    },
    {
      index: 22,
      category: "factual",
      bucket: "retrieval_miss",
      target: "SCC26_Final_Hardware_Architecture__Edit_.pdf p. 1",
      question: "Quels sont les quatre sous-réseaux logiques isolés configurés sur le commutateur du cluster et interconnectés par le boîtier pare-feu ?",
      judgeNote: "Abstention fidèle (0 hallucination), mais Hit=False et Answer Relevance=0.0."
    },
    {
      index: 28,
      category: "table_numeric",
      bucket: "retrieval_miss",
      target: "DOCUMENTATION-CLUSTERCOCKPIT.pdf p. 13",
      question: "Quelles valeurs numériques définissent les seuils de coloration pour l'occupation de la mémoire RAM hôte dans le contrat ?",
      judgeNote: "Extrait 680 Go / 755 Go depuis un autre passage mais manque le tableau complet p. 13 (normal/caution)."
    },
    {
      index: 37,
      category: "multi_hop",
      bucket: "generation_error",
      target: "SCC26_Final_Hardware_Architecture__Edit_.pdf p. 2",
      question: "Quelles fonctions réseau indispensables le routeur Debian 13 prend-il en charge en plus d'héberger l'interface web de ClusterCockpit ?",
      judgeNote: "1er hit seulement au rang 4 (MRR=0.25) ; détails DHCP, DNS et NTP absents du contexte retenu."
    },
    {
      index: 42,
      category: "edge_case",
      bucket: "retrieval_miss",
      target: "DOCUMENTATION-HPC-WORKSPACE.pdf pp. 6, 13",
      question: "Que devient immédiatement un dossier créé manuellement par un utilisateur avec la commande mkdir au sein du répertoire partagé data/ ?",
      judgeNote: "Relève les droits 0755 root mais rate le paragraphe sur la suppression nocturne sans délai de grâce."
    }
  ];

  var C10_ROADMAP_AXES = [
    {
      id: "docling",
      shortLabel: "Docling (Axe 1)",
      title: "Axe 1 — Parsing structuré Docling vs PyMuPDF",
      sourceRef: "colab/CHALLENGES.md Challenge 2 · README.md #132",
      targetsFailureModes: ["retrieval_miss #28 (table_numeric seuils RAM)", "retrieval_miss #4 & #22 (PDF Hardware multi-colonnes)"],
      targetsMetrics: ["Hit Rate@5 (table_numeric)", "Recall@5"],
      latencyCostMs: 0,
      ingestionNote: "Surcoût à l'ingestion (parsing GPU/CPU PDF -> Markdown), zéro latence ajoutée par requête.",
      complexityCost: "Dépendance lourde `docling` + modèles OCR/layout à l'indexation."
    },
    {
      id: "contextual",
      shortLabel: "Contextual Retrieval (Axe 2)",
      title: "Axe 2 — Contextual Retrieval (en-tête sémantique par chunk)",
      sourceRef: "README.md #132 · eval_dashboard.py Axe 2",
      targetsFailureModes: ["generation_error #10 & #37 (chunks isolés)", "retrieval_miss #42 (edge_case contexte section)"],
      targetsMetrics: ["Recall@5 (multi_hop 73.1%)", "Answer Relevance (94.0%)"],
      latencyCostMs: 0,
      ingestionNote: "Appels LLM supplémentaires à l'indexation (270+ chunks), zéro latence ajoutée au runtime.",
      complexityCost: "Coût tokens d'indexation + ré-indexation complète si prompt contextuel modifié."
    },
    {
      id: "bm25",
      shortLabel: "BM25 + RRF (Axe 3)",
      title: "Axe 3 — Recherche hybride BM25 + RRF",
      sourceRef: "src/rag_sc26/retrieve.py docstring · README.md #132",
      targetsFailureModes: ["retrieval_miss #18 (terme exact hpc-workspace)", "retrieval_miss #22 (termes exacts sous-réseaux / VLAN)"],
      targetsMetrics: ["Hit Rate@5 (factual 80.0%)", "Citations exactes (83.6%)"],
      latencyCostMs: 35,
      ingestionNote: "+~20–50 ms par requête (scoring lexical BM25 + fusion Reciprocal Rank Fusion).",
      complexityCost: "Maintien d'un second index lexical synchronisé avec ChromaDB."
    },
    {
      id: "rerank",
      shortLabel: "Cross-Encoder (Axe 4)",
      title: "Axe 4 — Reranking Cross-Encoder top-20 → top-5",
      sourceRef: "colab/CHALLENGES.md Challenge 3 · BAAI/bge-reranker-v2-m3",
      targetsFailureModes: ["Precision@5 = 34.5 % (65.5 % bruit)", "10/55 hits hors rang 1 (MRR = 0.798)"],
      targetsMetrics: ["MRR (0.798 → cible >0.85)", "Precision@5 (34.5%)"],
      latencyCostMs: 450,
      ingestionNote: "+~250–600 ms sur GPU T4 (ou >1.5 s CPU) pour scorer 20 paires (question, chunk).",
      complexityCost: "Modèle Cross-Encoder GPU/mémoire + surcoût latence par requête."
    }
  ];

  var C10_AGENT_STEPS = [
    {
      step: 1,
      role: "Planification",
      tool: "Décomposition de la requête multi-hop (#10)",
      detail: "L'agent repère deux sous-questions distinctes : (a) quel hôte héberge cc-backend ? (b) comment cet hôte est-il câblé au cluster ?",
      staticRagCompare: "En RAG statique v0 (1 passe), la question complète est embeddée en un seul vecteur : le top-5 est saturé par DOCUMENTATION-CLUSTERCOCKPIT.pdf."
    },
    {
      step: 2,
      role: "Outil 1 — Recherche ciblée",
      tool: "search_docs(query='cc-backend hébergé router.segfault', top_k=4)",
      detail: "Retourne DOCUMENTATION-CLUSTERCOCKPIT.pdf p. 7 (score 0.81) : identifie router.segfault (Debian 13) et les flux /api/write/.",
      staticRagCompare: "En v0, ce chunk est bien trouvé au rang 1, mais consomme avec ses voisins les 5 places du top-5."
    },
    {
      step: 3,
      role: "Outil 2 — Requête complémentaire",
      tool: "search_docs(query='router.segfault mini-PC interfaces physiques port trunk', top_k=4)",
      detail: "Interroge explicitement l'architecture matérielle : remonte SCC26_Final_Hardware_Architecture__Edit_.pdf p. 2 (mini-PC, 2 NIC, port trunk 802.1Q).",
      staticRagCompare: "En v0, ce document matériel était classé hors top-5 (rang >5) -> generation_error (Answer Relevance 0.5)."
    },
    {
      step: 4,
      role: "Outil 3 — Vérification & Synthèse ancrée",
      tool: "check_citations() + generate_grounded_answer()",
      detail: "Vérifie la présence des deux citations [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 7] et [SCC26_Final_Hardware_Architecture__Edit_.pdf, p. 2] avant de répondre.",
      staticRagCompare: "Coût payé par l'agent #133 : 2 à 4 appels outils + latence cumulée plus élevée et besoin de garde-fous (max_steps)."
    }
  ];

  /* ========================================================================
     Utilitaires communs Safe-DOM & SVG
     ======================================================================== */

  function makeLegend(el, items) {
    var wrap = el("div", { className: "viz-legend", role: "note", "aria-label": "Légende" });
    for (var i = 0; i < items.length; i += 1) {
      var item = items[i];
      var sw = el("span", { className: "viz-legend-swatch", style: { backgroundColor: item.color } });
      wrap.appendChild(el("span", { className: "viz-legend-item" }, [sw, item.label]));
    }
    return wrap;
  }

  function makeStat(el, label, valueText, valueColor) {
    var valAttrs = { className: "viz-stat-value" };
    if (valueColor) {
      valAttrs.style = { color: valueColor };
    }
    return el("div", { className: "viz-stat" }, [
      el("div", { className: "viz-stat-label" }, label),
      el("div", valAttrs, valueText)
    ]);
  }

  function pctStr(val, digits) {
    if (val === null || val === undefined || isNaN(val)) return "—";
    return (val * 100).toFixed(digits === undefined ? 1 : digits) + " %";
  }

  function calcPercentile(sortedVals, p) {
    if (!sortedVals || sortedVals.length === 0) return 0;
    var idx = (sortedVals.length - 1) * (p / 100);
    var lo = Math.floor(idx);
    var hi = Math.min(lo + 1, sortedVals.length - 1);
    var frac = idx - lo;
    return sortedVals[lo] * (1 - frac) + sortedVals[hi] * frac;
  }

  /* ========================================================================
     1. viz-c06 — Simulateur Top-k : Compromis Bruit vs Rappel
     ======================================================================== */
  dashboard.registerVisualizer("viz-c06", function (containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    var state = {
      topK: 5,
      totalTargets: 2
    };

    clear(containerEl);
    var shell = el("div", { className: "viz-shell" });

    // Persistent controls (never destroyed on slider/button interaction)
    var controls = el("div", { className: "viz-controls" });
    var sliderGroup = el("div", { className: "viz-control-group", style: { flex: "1 1 240px" } });
    var sliderLabel = el("label", { for: "c06-topk-slider" }, "");
    var slider = el("input", {
      id: "c06-topk-slider",
      type: "range",
      className: "viz-slider",
      min: "1",
      max: "10",
      step: "1",
      value: String(state.topK),
      onInput: function (ev) {
        state.topK = parseInt(ev.target.value, 10) || 5;
        updateView();
      }
    });
    sliderGroup.appendChild(sliderLabel);
    sliderGroup.appendChild(slider);
    controls.appendChild(sliderGroup);

    var presetsGroup = el("div", { className: "viz-control-group" });
    presetsGroup.appendChild(el("label", null, "Pré-réglages rapides"));
    var btnRow = el("div", { className: "badge-row" });
    var presetBtns = [1, 2, 5, 6, 10].map(function (val) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            state.topK = val;
            updateView();
          }
        },
        val === 5 ? "k=5 (v0)" : "k=" + val
      );
      btnRow.appendChild(btn);
      return { val: val, node: btn };
    });
    presetsGroup.appendChild(btnRow);
    controls.appendChild(presetsGroup);
    shell.appendChild(controls);

    var outputContainer = el("div", { className: "viz-shell" });
    shell.appendChild(outputContainer);

    var legend = makeLegend(el, [
      { color: "#34d399", label: "Page cible retenue dans top_k (Signal)" },
      { color: "#f87171", label: "Chunk non-cible retenu dans top_k (Bruit)" },
      { color: "#fbbf24", label: "Page cible manquée hors top_k (rang 6 si k < 6)" },
      { color: "#334155", label: "Chunk non-cible ignoré hors top_k" },
      { color: "#38bdf8", label: "Cadre pointillé : fenêtre top_k envoyée à generate.py" }
    ]);
    shell.appendChild(legend);
    containerEl.appendChild(shell);

    function updateView() {
      var k = state.topK;
      sliderLabel.textContent = "Paramètre top_k = " + k + " (défaut Settings v0 = 5)";
      if (slider.value !== String(k)) {
        slider.value = String(k);
      }
      presetBtns.forEach(function (item) {
        item.node.className = "viz-btn " + (k === item.val ? "is-active" : "viz-btn-secondary");
      });

      clear(outputContainer);

      var selected = C06_CANDIDATES.slice(0, k);
      var hitsFound = 0;
      var firstHitRank = null;
      var contextTokens = 210;
      for (var i = 0; i < selected.length; i += 1) {
        contextTokens += selected[i].tokens;
        if (selected[i].isTarget) {
          hitsFound += 1;
          if (firstHitRank === null) firstHitRank = selected[i].rank;
        }
      }

      var hitAtK = hitsFound > 0;
      var recallAtK = hitsFound / state.totalTargets;
      var precisionAtK = hitsFound / k;
      var noisePct = 1 - precisionAtK;
      var mrr = firstHitRank ? 1 / firstHitRank : 0;

      outputContainer.appendChild(
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Hit@" + k, hitAtK ? "True (100%)" : "False (0%)", hitAtK ? "#34d399" : "#f87171"),
          makeStat(el, "Recall@" + k, pctStr(recallAtK, 1) + " (" + hitsFound + "/2)", recallAtK === 1 ? "#34d399" : recallAtK > 0 ? "#fbbf24" : "#f87171"),
          makeStat(el, "Precision@" + k, pctStr(precisionAtK, 1) + " (" + hitsFound + "/" + k + ")", precisionAtK >= 0.4 ? "#34d399" : "#fbbf24"),
          makeStat(el, "Bruit contexte", pctStr(noisePct, 1), noisePct > 0.75 ? "#f87171" : "#fbbf24"),
          makeStat(el, "MRR (1er hit)", firstHitRank ? mrr.toFixed(3) + " (rang " + firstHitRank + ")" : "0.000", firstHitRank ? "#38bdf8" : "#f87171"),
          makeStat(el, "Coût prompt estimé", contextTokens + " tokens", contextTokens > 4500 ? "#fbbf24" : "#38bdf8")
        ])
      );

      var stage = el("div", { className: "viz-stage" });
      var svgW = 740;
      var svgH = 350;
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 " + svgW + " " + svgH,
        width: String(svgW),
        height: String(svgH),
        role: "img",
        "aria-label": "Classement des 10 chunks candidats et fenêtre top_k"
      });

      var rowH = 29;
      var startY = 34;
      svg.appendChild(
        svgEl("text", { x: 12, y: 20, fill: "#9fb0cc", "font-size": 12, "font-weight": 700 },
          "10 chunks classés par score cosinus (1.0 - distance) · Cibles : rang 2 & rang 6"
        )
      );
      svg.appendChild(
        svgEl("rect", {
          x: 6,
          y: startY - 4,
          width: svgW - 12,
          height: k * rowH + 6,
          rx: 6,
          fill: "rgba(56, 189, 248, 0.08)",
          stroke: "#38bdf8",
          "stroke-width": 1.5,
          "stroke-dasharray": "5 3"
        })
      );

      var barX = 335;
      var barMaxW = 265;
      for (var j = 0; j < C06_CANDIDATES.length; j += 1) {
        var c = C06_CANDIDATES[j];
        var y = startY + j * rowH;
        var inTopK = c.rank <= k;
        var fillCol = c.isTarget
          ? (inTopK ? "#34d399" : "#fbbf24")
          : (inTopK ? "#f87171" : "#334155");
        var txtCol = inTopK ? "#f1f5f9" : "#7b8dab";

        svg.appendChild(
          svgEl("text", { x: 14, y: y + 17, fill: inTopK ? "#38bdf8" : "#7b8dab", "font-size": 11, "font-weight": 700 },
            "#" + c.rank
          )
        );
        svg.appendChild(
          svgEl("text", { x: 40, y: y + 17, fill: txtCol, "font-size": 11, "font-weight": c.isTarget ? 700 : 400 },
            (c.isTarget ? "★ " : "") + c.label + " (p." + c.page + ")"
          )
        );
        svg.appendChild(svgEl("rect", { x: barX, y: y + 5, width: barMaxW, height: 14, rx: 4, fill: "#172033" }));
        svg.appendChild(
          svgEl("rect", {
            x: barX,
            y: y + 5,
            width: Math.max(8, Math.round(barMaxW * c.score)),
            height: 14,
            rx: 4,
            fill: fillCol,
            opacity: inTopK ? "1" : "0.45"
          })
        );

        var tagText = c.score.toFixed(3) + " · " + (inTopK ? (c.isTarget ? "HIT retenu" : "Bruit retenu") : (c.isTarget ? "CIBLE RATÉE" : "Ignoré"));
        svg.appendChild(
          svgEl("text", { x: barX + barMaxW + 10, y: y + 16, fill: fillCol === "#334155" ? "#7b8dab" : fillCol, "font-size": 10.5, "font-weight": 600 },
            tagText
          )
        );
      }

      var maxTokens = 6200;
      var tokY = startY + C06_CANDIDATES.length * rowH + 10;
      svg.appendChild(
        svgEl("text", { x: 14, y: tokY + 12, fill: "#9fb0cc", "font-size": 11, "font-weight": 700 },
          "Budget tokens contexte (" + contextTokens + " / ~" + maxTokens + " max affiché)"
        )
      );
      svg.appendChild(svgEl("rect", { x: barX, y: tokY + 2, width: barMaxW, height: 12, rx: 4, fill: "#172033" }));
      svg.appendChild(
        svgEl("rect", {
          x: barX,
          y: tokY + 2,
          width: Math.min(barMaxW, Math.round(barMaxW * (contextTokens / maxTokens))),
          height: 12,
          rx: 4,
          fill: contextTokens > 4500 ? "#fbbf24" : "#38bdf8"
        })
      );

      stage.appendChild(svg);
      outputContainer.appendChild(stage);

      var msg = k < 2
        ? "À k=" + k + ", même la 1re page cible (rang 2) est exclue : Hit@1 = False, Recall@1 = 0 %."
        : k < 6
        ? "À k=" + k + ", la cible 1 (rang 2) est capturée mais la cible 2 (rang 6) reste hors fenêtre : Recall@" + k + " = 50 % avec " + pctStr(noisePct, 0) + " de bruit."
        : "À k=" + k + ", les 2 pages cibles (rangs 2 et 6) sont capturées (Recall@" + k + " = 100 %), au prix de " + (k - 2) + " chunks de bruit et " + contextTokens + " tokens envoyés au LLM.";
      outputContainer.appendChild(
        el("div", { className: "feedback-banner " + (recallAtK === 1 ? "is-ok" : recallAtK > 0 ? "is-gap" : "is-error"), style: { marginTop: 0 } }, [
          el("strong", null, "Lecture du compromis : "),
          el("span", null, msg)
        ])
      );
    }

    updateView();
    return {
      reset: function () {
        state.topK = 5;
        updateView();
      }
    };
  });

  /* ========================================================================
     2. viz-c07 — Simulateur Prompt Ancré, Température & Trace JSON
     ======================================================================== */
  dashboard.registerVisualizer("viz-c07", function (containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    var state = {
      rules: { r1: true, r2: true, r3: true },
      temperature: 0.1,
      selectedField: "retrieved_chunks"
    };

    var TRACE_FIELD_DOCS = [
      { key: "question", type: "str", desc: "Requête brute posée par l'utilisateur ou extraite de EvalSample.", val: JSON.stringify(C07_TRACE_SAMPLE.question) },
      { key: "retrieved_chunks", type: "list[RetrievedChunk]", desc: "Liste ordonnée des chunks retournés par retrieve() avec chunk_id, source, page et score cosinus.", val: JSON.stringify(C07_TRACE_SAMPLE.retrieved_chunks, null, 2) },
      { key: "system_prompt", type: "str", desc: "Instruction système exacte (les 3 règles de generate.py) enregistrée pour audit reproductible.", val: "SYSTEM_PROMPT" },
      { key: "answer", type: "str", desc: "Texte final produit par gemini-3.8-flash et comparé aux citations / juge.", val: "" },
      { key: "latency_ms", type: "float", desc: "Temps mesuré par time.perf_counter() autour de client.models.generate_content().", val: String(C07_TRACE_SAMPLE.latency_ms) + " ms" },
      { key: "prompt_tokens", type: "int | None", desc: "usage_metadata.prompt_token_count : coût du contexte top-k + prompt.", val: String(C07_TRACE_SAMPLE.prompt_tokens) + " tokens" },
      { key: "output_tokens", type: "int | None", desc: "usage_metadata.candidates_token_count : verbosité de la réponse générée.", val: String(C07_TRACE_SAMPLE.output_tokens) + " tokens" }
    ];

    function simulateOutcome() {
      var r1 = state.rules.r1;
      var r2 = state.rules.r2;
      var r3 = state.rules.r3;
      var t = state.temperature;

      var halluRisk = 0.05;
      if (!r1) halluRisk += 0.35;
      if (!r3) halluRisk += 0.40;
      if (!r2) halluRisk += 0.08;
      halluRisk += t * 0.35;
      if (halluRisk > 0.98) halluRisk = 0.98;

      var answerText = "";
      var verdict = "";
      var badgeCls = "viz-badge--ok";

      if (r1 && r3 && t <= 0.3) {
        verdict = "Abstention ancrée conforme (100% fidèle — cas réel #56 eval_v0)";
        badgeCls = "viz-badge--ok";
        answerText =
          "Je ne trouve pas cette information dans les documents fournis. Les extraits abordent uniquement des configurations à 8 GPU ou 16 GPU (H100 SXM5) et des comparatifs sur 8 GPU H200 NVL " +
          (r2 ? "[DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 33, p. 40]" : "(sans format de citation imposé)") +
          ", sans paramètre pour un entraînement sur 12 GPU H200.";
      } else if (r1 && r3 && t > 0.3) {
        verdict = "Dérive thermique (température = " + t.toFixed(1) + ") : risque d'extrapolation";
        badgeCls = "viz-badge--warn";
        answerText =
          "Les documents ne décrivent pas 12 GPU H200 " +
          (r2 ? "[DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 33, p. 40]" : "") +
          ", toutefois par analogie avec le réglage intra-nœud TP=4 " +
          (r2 ? "[DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 28]" : "") +
          ", on pourrait extrapoler pipeline_parallel=3... (extrapolation non sourcée !).";
      } else if (!r3 && r1) {
        verdict = "Règle 3 absente : le modèle évite d'avouer son ignorance";
        badgeCls = "viz-badge--warn";
        answerText =
          "Pour 12 GPU H200, la documentation retient Tensor Parallelism (TP) = 4 intra-nœud " +
          (r2 ? "[DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 28]" : "") +
          " et des essais à 8 GPU H200 NVL " +
          (r2 ? "[DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 40]" : "") +
          " ; il faudrait donc ajuster le parallélisme de pipeline pour atteindre 12 GPU.";
      } else {
        verdict = "Hallucination non bornée (Règle 1 et/ou Règle 3 désactivées -> wrong_abstention)";
        badgeCls = "viz-badge--danger";
        answerText =
          "Pour entraîner LLaMA-2 sur 12 GPU H200 NVL, configurez --nproc_per_node=12 avec ZeRO-3 et micro_batch_size=4 pour optimiser la mémoire NVLink." +
          (r2 ? " [Source non vérifiable]" : "");
      }

      return {
        halluRisk: halluRisk,
        citationOk: r2,
        abstentionOk: r1 && r3 && t <= 0.3,
        verdict: verdict,
        badgeCls: badgeCls,
        answerText: answerText
      };
    }

    clear(containerEl);
    var shell = el("div", { className: "viz-shell" });

    // Persistent controls
    var controls = el("div", { className: "viz-controls" });
    var rulesGroup = el("div", { className: "viz-control-group", style: { flex: "2 1 320px" } });
    rulesGroup.appendChild(el("label", null, "Règles de SYSTEM_PROMPT (src/rag_sc26/generate.py)"));
    var rRow = el("div", { className: "badge-row" });
    var ruleButtons = C07_TRACE_SAMPLE.system_prompt_rules.map(function (rule) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn is-active",
          onClick: function () {
            state.rules[rule.id] = !state.rules[rule.id];
            updateView();
          }
        },
        ""
      );
      rRow.appendChild(btn);
      return { rule: rule, node: btn };
    });
    rulesGroup.appendChild(rRow);
    controls.appendChild(rulesGroup);

    var tempGroup = el("div", { className: "viz-control-group", style: { flex: "1 1 200px" } });
    var tempLabel = el("label", { for: "c07-temp-slider" }, "");
    var tempSlider = el("input", {
      id: "c07-temp-slider",
      type: "range",
      className: "viz-slider",
      min: "0.0",
      max: "0.9",
      step: "0.1",
      value: state.temperature.toFixed(1),
      onInput: function (ev) {
        state.temperature = parseFloat(ev.target.value) || 0;
        updateView();
      }
    });
    tempGroup.appendChild(tempLabel);
    tempGroup.appendChild(tempSlider);
    controls.appendChild(tempGroup);
    shell.appendChild(controls);

    // Dynamic simulation output container (keeps top controls & trace field buttons mounted)
    var simOutputContainer = el("div", { className: "viz-shell" });
    shell.appendChild(simOutputContainer);

    // Persistent Trace Field Inspector shell
    var traceBox = el("div", { className: "compare-pane" });
    traceBox.appendChild(
      el("div", { className: "concept-header-top", style: { marginBottom: "0.55rem" } }, [
        el("strong", null, "Inspecteur GenerationTrace (traces/trace_*.json — models.py)"),
        el("span", { className: "viz-badge viz-badge--info" }, "Clique un champ pour inspecter sa valeur réelle")
      ])
    );
    var fieldBtnsRow = el("div", { className: "badge-row", style: { marginBottom: "0.6rem" } });
    var traceFieldButtons = TRACE_FIELD_DOCS.map(function (fd) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            state.selectedField = fd.key;
            updateView();
          }
        },
        fd.key + " : " + fd.type
      );
      fieldBtnsRow.appendChild(btn);
      return { fd: fd, node: btn };
    });
    traceBox.appendChild(fieldBtnsRow);
    var traceDescEl = el("p", { className: "muted", style: { margin: "0 0 0.4rem", fontSize: "0.86rem" } }, "");
    var tracePreEl = el("pre", { className: "viz-code" }, "");
    traceBox.appendChild(traceDescEl);
    traceBox.appendChild(tracePreEl);
    shell.appendChild(traceBox);

    shell.appendChild(
      makeLegend(el, [
        { color: "#34d399", label: "Ancrage complet (R1+R2+R3, température ≤ 0.2)" },
        { color: "#fbbf24", label: "Zone de dérive (règle partielle ou température > 0.3)" },
        { color: "#f87171", label: "Risque élevé d'hallucination (R1 ou R3 absente)" },
        { color: "#38bdf8", label: "Champs traçables dans GenerationTrace JSON" }
      ])
    );

    containerEl.appendChild(shell);

    function updateView() {
      ruleButtons.forEach(function (item) {
        var active = !!state.rules[item.rule.id];
        item.node.className = "viz-btn " + (active ? "is-active" : "viz-btn-secondary");
        item.node.textContent = (active ? "✓ " : "✗ ") + "Règle " + item.rule.num + " : " + item.rule.title;
      });
      tempLabel.textContent = "temperature = " + state.temperature.toFixed(1) + " (défaut Settings v0 = 0.1)";
      if (tempSlider.value !== state.temperature.toFixed(1)) {
        tempSlider.value = state.temperature.toFixed(1);
      }

      var sim = simulateOutcome();
      clear(simOutputContainer);

      var stage = el("div", { className: "viz-stage" });
      var svgW = 720;
      var svgH = 128;
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 " + svgW + " " + svgH,
        width: String(svgW),
        height: String(svgH),
        role: "img",
        "aria-label": "Jauge de risque d'hallucination et conformité du prompt"
      });

      svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9fb0cc", "font-size": 12, "font-weight": 700 },
        "Simulation comportementale (question unanswerable #56 : « LLaMA sur 12 GPU H200 »)"
      ));

      var riskPct = Math.round(sim.halluRisk * 100);
      var riskCol = riskPct <= 20 ? "#34d399" : riskPct <= 55 ? "#fbbf24" : "#f87171";
      svg.appendChild(svgEl("text", { x: 14, y: 50, fill: "#f1f5f9", "font-size": 11.5, "font-weight": 600 }, "Risque d'hallucination / extrapolation"));
      svg.appendChild(svgEl("rect", { x: 260, y: 38, width: 340, height: 15, rx: 4, fill: "#172033" }));
      svg.appendChild(svgEl("rect", { x: 260, y: 38, width: Math.max(8, Math.round(340 * sim.halluRisk)), height: 15, rx: 4, fill: riskCol }));
      svg.appendChild(svgEl("text", { x: 612, y: 50, fill: riskCol, "font-size": 12, "font-weight": 700 }, riskPct + " %"));

      var groundScore = (state.rules.r1 ? 0.35 : 0) + (state.rules.r2 ? 0.25 : 0) + (state.rules.r3 ? 0.30 : 0) + (state.temperature <= 0.2 ? 0.10 : 0);
      var gCol = groundScore >= 0.85 ? "#34d399" : groundScore >= 0.5 ? "#fbbf24" : "#f87171";
      svg.appendChild(svgEl("text", { x: 14, y: 80, fill: "#f1f5f9", "font-size": 11.5, "font-weight": 600 }, "Score d'ancrage & vérifiabilité"));
      svg.appendChild(svgEl("rect", { x: 260, y: 68, width: 340, height: 15, rx: 4, fill: "#172033" }));
      svg.appendChild(svgEl("rect", { x: 260, y: 68, width: Math.max(8, Math.round(340 * groundScore)), height: 15, rx: 4, fill: gCol }));
      svg.appendChild(svgEl("text", { x: 612, y: 80, fill: gCol, "font-size": 12, "font-weight": 700 }, Math.round(groundScore * 100) + " %"));

      svg.appendChild(
        svgEl("text", { x: 14, y: 112, fill: sim.abstentionOk ? "#34d399" : "#fbbf24", "font-size": 11.5, "font-weight": 700 },
          "Diagnostic : " + sim.verdict
        )
      );
      stage.appendChild(svg);
      simOutputContainer.appendChild(stage);

      var activeRulesText = C07_TRACE_SAMPLE.system_prompt_rules
        .filter(function (r) { return state.rules[r.id]; })
        .map(function (r) { return r.text; })
        .join("\n");
      if (!activeRulesText) {
        activeRulesText = "(Aucune règle impérative active — prompt générique uniquement)";
      }

      simOutputContainer.appendChild(
        el("div", { className: "viz-split" }, [
          el("div", { className: "compare-pane" }, [
            el("div", { className: "badge-row", style: { marginBottom: "0.45rem" } }, [
              el("span", { className: "viz-badge viz-badge--info" }, "Prompt envoyé (system_instruction + format_context)")
            ]),
            el("pre", { className: "viz-code" }, "SYSTEM_PROMPT :\n" + activeRulesText + "\n\nCONTEXTE FORMATÉ :\n" + C07_TRACE_SAMPLE.formatted_context_preview)
          ]),
          el("div", { className: "compare-pane" }, [
            el("div", { className: "badge-row", style: { marginBottom: "0.45rem" } }, [
              el("span", { className: "viz-badge " + sim.badgeCls }, sim.abstentionOk ? "Abstention fidèle" : "Dérive / Hallucination")
            ]),
            el("p", { style: { margin: "0 0 0.65rem" } }, sim.answerText),
            el("div", { className: "viz-readout-grid" }, [
              makeStat(el, "format_context()", "5 chunks", "#38bdf8"),
              makeStat(el, "Citation [pdf, p. X]", sim.citationOk ? "Exigée" : "Désactivée", sim.citationOk ? "#34d399" : "#f87171"),
              makeStat(el, "correct_abstention", sim.abstentionOk ? "true" : "false", sim.abstentionOk ? "#34d399" : "#f87171")
            ])
          ])
        ])
      );

      var activeFieldObj = TRACE_FIELD_DOCS[0];
      traceFieldButtons.forEach(function (item) {
        var isSel = item.fd.key === state.selectedField;
        item.node.className = "viz-btn " + (isSel ? "is-active" : "viz-btn-secondary");
        if (isSel) activeFieldObj = item.fd;
      });
      var inspectedVal = activeFieldObj.key === "answer"
        ? sim.answerText
        : activeFieldObj.key === "system_prompt"
        ? activeRulesText
        : activeFieldObj.val;
      traceDescEl.textContent = activeFieldObj.desc;
      tracePreEl.textContent = inspectedVal;
    }

    updateView();
    return {
      reset: function () {
        state.rules = { r1: true, r2: true, r3: true };
        state.temperature = 0.1;
        state.selectedField = "retrieved_chunks";
        updateView();
      }
    };
  });

  /* ========================================================================
     3. viz-c08 — Calculateur de Métriques & Arbre classify_error_bucket
     ======================================================================== */
  dashboard.registerVisualizer("viz-c08", function (containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    function cloneDefaultSlots() {
      return C08_DEFAULT_SLOTS.map(function (s) {
        return { id: s.id, source: s.source, page: s.page, score: s.score, note: s.note };
      });
    }

    var state = {
      slots: cloneDefaultSlots(),
      multiTarget: false, // false: [(CC, 7)], true: [(CC, 7), (Hardware, 2)]
      isUnanswerable: false,
      correctAbstention: true,
      faithfulness: 1.0,
      answerRelevance: 0.9,
      citationText: "Le backend tourne sur router.segfault [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 7].",
      latencySpike: false
    };

    var CITATION_RE = /\[([^,\[\]]+\.pdf)\s*,\s*p(?:age)?\.?\s*(\d+)\]/gi;

    function getTargets() {
      var targets = [{ source: "DOCUMENTATION-CLUSTERCOCKPIT.pdf", page: 7 }];
      if (state.multiTarget) {
        targets.push({ source: "SCC26_Final_Hardware_Architecture__Edit_.pdf", page: 2 });
      }
      return targets;
    }

    function isSlotTarget(sl, targets) {
      for (var t = 0; t < targets.length; t += 1) {
        if (sl.source === targets[t].source && sl.page === targets[t].page) {
          return true;
        }
      }
      return false;
    }

    function computeAll() {
      var targets = getTargets();
      var relevantCount = 0;
      var firstHitRank = null;
      var foundTargets = {};

      for (var i = 0; i < state.slots.length; i += 1) {
        var sl = state.slots[i];
        if (isSlotTarget(sl, targets)) {
          relevantCount += 1;
          foundTargets[sl.source + "::" + sl.page] = true;
          if (firstHitRank === null) firstHitRank = i + 1;
        }
      }

      var hit = relevantCount > 0;
      var recall = Object.keys(foundTargets).length / targets.length;
      var precision = relevantCount / state.slots.length;
      var mrr = firstHitRank !== null ? 1.0 / firstHitRank : 0.0;

      var cited = [];
      CITATION_RE.lastIndex = 0;
      var m;
      while ((m = CITATION_RE.exec(state.citationText)) !== null) {
        cited.push({ source: m[1].trim(), page: parseInt(m[2], 10) });
      }
      var hasCitations = cited.length > 0;
      var matchesExpected = cited.some(function (pair) {
        return targets.some(function (tg) {
          return tg.source === pair.source && tg.page === pair.page;
        });
      });

      var bucket = "ok";
      var path = ["root"];
      if (state.isUnanswerable) {
        path.push("unanswerable_yes");
        if (!state.correctAbstention) {
          bucket = "wrong_abstention";
          path.push("bucket_wrong_abstention");
        } else {
          bucket = "ok";
          path.push("bucket_ok_unans");
        }
      } else {
        path.push("unanswerable_no");
        if (!hit) {
          bucket = "retrieval_miss";
          path.push("hit_no", "bucket_retrieval_miss");
        } else {
          path.push("hit_yes");
          if (state.faithfulness < 0.7) {
            bucket = "hallucination";
            path.push("faith_low", "bucket_hallucination");
          } else {
            path.push("faith_ok");
            if (state.answerRelevance < 0.7) {
              bucket = "generation_error";
              path.push("rel_low", "bucket_generation_error");
            } else {
              bucket = "ok";
              path.push("rel_ok", "bucket_ok_final");
            }
          }
        }
      }

      var latencies = state.latencySpike
        ? [5100, 6200, 7285, 8400, 18900]
        : [5100, 6200, 7285, 8400, 9600];
      var p50 = calcPercentile(latencies, 50);
      var p95 = calcPercentile(latencies, 95);

      return {
        targets: targets,
        hit: hit,
        recall: recall,
        precision: precision,
        mrr: mrr,
        firstHitRank: firstHitRank,
        cited: cited,
        hasCitations: hasCitations,
        matchesExpected: matchesExpected,
        bucket: bucket,
        path: path,
        p50: p50,
        p95: p95,
        latencies: latencies
      };
    }

    clear(containerEl);
    var shell = el("div", { className: "viz-shell" });

    // Persistent controls bar
    var controls = el("div", { className: "viz-controls" });
    var unansGroup = el("div", { className: "viz-control-group" });
    unansGroup.appendChild(el("label", null, "Type de question & Cibles"));
    var unansBtns = el("div", { className: "badge-row" });
    var unansBtn = el("button", {
      type: "button",
      className: "viz-btn viz-btn-secondary",
      onClick: function () {
        state.isUnanswerable = !state.isUnanswerable;
        updateView();
      }
    }, "");
    var abstBtn = el("button", {
      type: "button",
      className: "viz-btn viz-btn-secondary",
      onClick: function () {
        state.correctAbstention = !state.correctAbstention;
        updateView();
      }
    }, "");
    var multiBtn = el("button", {
      type: "button",
      className: "viz-btn viz-btn-secondary",
      onClick: function () {
        state.multiTarget = !state.multiTarget;
        updateView();
      }
    }, "");
    unansBtns.appendChild(unansBtn);
    unansBtns.appendChild(abstBtn);
    unansBtns.appendChild(multiBtn);
    unansGroup.appendChild(unansBtns);
    controls.appendChild(unansGroup);

    var faithGroup = el("div", { className: "viz-control-group" });
    var faithLabel = el("label", { for: "c08-faith" }, "");
    var faithSlider = el("input", {
      id: "c08-faith",
      type: "range",
      className: "viz-slider",
      min: "0.0",
      max: "1.0",
      step: "0.05",
      value: state.faithfulness.toFixed(2),
      onInput: function (ev) {
        state.faithfulness = parseFloat(ev.target.value) || 0;
        updateView();
      }
    });
    faithGroup.appendChild(faithLabel);
    faithGroup.appendChild(faithSlider);
    controls.appendChild(faithGroup);

    var relGroup = el("div", { className: "viz-control-group" });
    var relLabel = el("label", { for: "c08-rel" }, "");
    var relSlider = el("input", {
      id: "c08-rel",
      type: "range",
      className: "viz-slider",
      min: "0.0",
      max: "1.0",
      step: "0.05",
      value: state.answerRelevance.toFixed(2),
      onInput: function (ev) {
        state.answerRelevance = parseFloat(ev.target.value) || 0;
        updateView();
      }
    });
    relGroup.appendChild(relLabel);
    relGroup.appendChild(relSlider);
    controls.appendChild(relGroup);

    var latGroup = el("div", { className: "viz-control-group" });
    latGroup.appendChild(el("label", null, "_percentile() sur 5 latences"));
    var latBtn = el("button", {
      type: "button",
      className: "viz-btn viz-btn-secondary",
      onClick: function () {
        state.latencySpike = !state.latencySpike;
        updateView();
      }
    }, "");
    latGroup.appendChild(latBtn);
    controls.appendChild(latGroup);
    shell.appendChild(controls);

    // Dynamic Readout Grid Container
    var readoutsContainer = el("div", { className: "viz-readout-grid" });
    shell.appendChild(readoutsContainer);

    // Split: Persistent Top-5 slot rows + Persistent Citation <input>
    var split = el("div", { className: "viz-split" });

    var chunkPane = el("div", { className: "compare-pane" });
    var chunkPaneTitle = el("strong", null, "");
    chunkPane.appendChild(chunkPaneTitle);
    var listWrap = el("div", { style: { display: "flex", flexDirection: "column", gap: "0.45rem", marginTop: "0.55rem" } });
    var slotRows = state.slots.map(function (_sl, idx) {
      var row = el("div", {
        className: "viz-stat",
        style: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem" }
      });
      var infoBtn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          style: { flex: "1", justifyContent: "flex-start", textAlign: "left" },
          onClick: function () {
            var sl = state.slots[idx];
            if (state.multiTarget) {
              // Cycle: CC p.7 -> Hardware p.2 -> HPC p.18 -> CC p.7
              if (sl.source === "DOCUMENTATION-CLUSTERCOCKPIT.pdf" && sl.page === 7) {
                sl.source = "SCC26_Final_Hardware_Architecture__Edit_.pdf";
                sl.page = 2;
                sl.note = "Cible 2 (Hardware p. 2)";
              } else if (sl.source === "SCC26_Final_Hardware_Architecture__Edit_.pdf" && sl.page === 2) {
                sl.source = "DOCUMENTATION-HPC-WORKSPACE.pdf";
                sl.page = 18;
                sl.note = "Chunk distracteur (p. 18)";
              } else {
                sl.source = "DOCUMENTATION-CLUSTERCOCKPIT.pdf";
                sl.page = 7;
                sl.note = "Cible 1 (CC p. 7)";
              }
            } else {
              if (sl.source === "DOCUMENTATION-CLUSTERCOCKPIT.pdf" && sl.page === 7) {
                sl.source = "DOCUMENTATION-HPC-WORKSPACE.pdf";
                sl.page = 18;
                sl.note = "Chunk distracteur (p. 18)";
              } else {
                sl.source = "DOCUMENTATION-CLUSTERCOCKPIT.pdf";
                sl.page = 7;
                sl.note = "Cible 1 (CC p. 7)";
              }
            }
            updateView();
          }
        },
        ""
      );
      var moveBtns = el("div", { className: "badge-row" });
      var upBtn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          disabled: idx === 0,
          "aria-label": "Monter le rang " + (idx + 1),
          onClick: function () {
            if (idx === 0) return;
            var tmp = state.slots[idx - 1];
            state.slots[idx - 1] = state.slots[idx];
            state.slots[idx] = tmp;
            updateView();
          }
        },
        "↑"
      );
      var downBtn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          disabled: idx === state.slots.length - 1,
          "aria-label": "Descendre le rang " + (idx + 1),
          onClick: function () {
            if (idx === state.slots.length - 1) return;
            var tmp = state.slots[idx + 1];
            state.slots[idx + 1] = state.slots[idx];
            state.slots[idx] = tmp;
            updateView();
          }
        },
        "↓"
      );
      moveBtns.appendChild(upBtn);
      moveBtns.appendChild(downBtn);
      row.appendChild(infoBtn);
      row.appendChild(moveBtns);
      listWrap.appendChild(row);
      return { row: row, infoBtn: infoBtn };
    });
    chunkPane.appendChild(listWrap);
    split.appendChild(chunkPane);

    var citPane = el("div", { className: "compare-pane" });
    citPane.appendChild(el("strong", null, "Testeur regex CITATION_PATTERN (check_citations)"));
    citPane.appendChild(
      el("p", { className: "muted", style: { fontSize: "0.82rem", margin: "0.3rem 0 0.45rem" } },
        "Format attendu : [nom_du_fichier.pdf, p. X] (tolère 'page' et espaces)."
      )
    );
    var citInput = el("input", {
      id: "c08-citation-input",
      type: "text",
      className: "viz-input",
      style: { width: "100%", marginBottom: "0.55rem" },
      "aria-label": "Chaîne de citation à tester",
      value: state.citationText,
      onInput: function (ev) {
        state.citationText = ev.target.value;
        updateView();
      }
    });
    citPane.appendChild(citInput);
    var citOutputContainer = el("div");
    citPane.appendChild(citOutputContainer);
    split.appendChild(citPane);
    shell.appendChild(split);

    // Dynamic Decision Tree SVG Container
    var stage = el("div", { className: "viz-stage" });
    shell.appendChild(stage);

    shell.appendChild(
      makeLegend(el, [
        { color: "#38bdf8", label: "Chemin actif dans classify_error_bucket()" },
        { color: "#065f46", label: "Feuille 'ok'" },
        { color: "#78350f", label: "Feuille 'retrieval_miss' (prioritaire sur le juge)" },
        { color: "#7f1d1d", label: "Feuille 'hallucination' / 'generation_error' / 'wrong_abstention'" }
      ])
    );

    containerEl.appendChild(shell);

    function updateView() {
      var res = computeAll();

      unansBtn.className = "viz-btn " + (state.isUnanswerable ? "is-active" : "viz-btn-secondary");
      unansBtn.textContent = "is_unanswerable = " + String(state.isUnanswerable);

      abstBtn.style.display = state.isUnanswerable ? "inline-flex" : "none";
      abstBtn.className = "viz-btn " + (state.correctAbstention ? "is-active" : "viz-btn-secondary");
      abstBtn.textContent = "correct_abstention = " + String(state.correctAbstention);

      multiBtn.style.display = state.isUnanswerable ? "none" : "inline-flex";
      multiBtn.className = "viz-btn " + (state.multiTarget ? "is-active" : "viz-btn-secondary");
      multiBtn.textContent = state.multiTarget ? "2 cibles (CC p. 7 + Hardware p. 2)" : "1 cible (ClusterCockpit p. 7)";

      faithLabel.textContent = "faithfulness = " + state.faithfulness.toFixed(2) + " (seuil 0.70)";
      if (faithSlider.value !== state.faithfulness.toFixed(2)) faithSlider.value = state.faithfulness.toFixed(2);

      relLabel.textContent = "answer_relevance = " + state.answerRelevance.toFixed(2) + " (seuil 0.70)";
      if (relSlider.value !== state.answerRelevance.toFixed(2)) relSlider.value = state.answerRelevance.toFixed(2);

      latBtn.className = "viz-btn " + (state.latencySpike ? "is-active" : "viz-btn-secondary");
      latBtn.textContent = state.latencySpike ? "Pic 18 900 ms actif" : "Injecter pic P95 (18 900 ms)";

      if (citInput.value !== state.citationText) {
        citInput.value = state.citationText;
      }

      // Readout grid
      clear(readoutsContainer);
      var bucketColor = res.bucket === "ok" ? "#34d399" : res.bucket === "retrieval_miss" ? "#fbbf24" : "#f87171";
      [
        makeStat(el, "Hit", state.isUnanswerable ? "N/A (unans.)" : String(res.hit), res.hit ? "#34d399" : "#f87171"),
        makeStat(el, "Recall@5", state.isUnanswerable ? "—" : pctStr(res.recall, 1), res.recall === 1 ? "#34d399" : "#fbbf24"),
        makeStat(el, "Precision@5", state.isUnanswerable ? "—" : pctStr(res.precision, 1), res.precision >= 0.4 ? "#34d399" : "#fbbf24"),
        makeStat(el, "MRR", state.isUnanswerable ? "—" : res.mrr.toFixed(3), res.mrr >= 0.5 ? "#38bdf8" : "#f87171"),
        makeStat(el, "P50 / P95", Math.round(res.p50) + " / " + Math.round(res.p95) + " ms", "#38bdf8"),
        makeStat(el, "error_bucket", res.bucket, bucketColor)
      ].forEach(function (card) {
        readoutsContainer.appendChild(card);
      });

      // Slot rows (updated in place)
      chunkPaneTitle.textContent = state.multiTarget
        ? "Top-5 chunks (clique pour cycler : CC p.7 → Hardware p.2 → HPC p.18)"
        : "Top-5 chunks (clique pour basculer Hit CC p.7 / Miss HPC p.18)";

      var targets = res.targets;
      slotRows.forEach(function (item, idx) {
        var sl = state.slots[idx];
        var isHit = isSlotTarget(sl, targets);
        item.row.style.borderColor = isHit ? "rgba(52, 211, 153, 0.55)" : "var(--border)";
        item.infoBtn.className = "viz-btn " + (isHit ? "is-active" : "viz-btn-secondary");
        var shortName = sl.source === "SCC26_Final_Hardware_Architecture__Edit_.pdf"
          ? "Hardware"
          : sl.source.replace("DOCUMENTATION-", "").replace(".pdf", "");
        item.infoBtn.textContent = "Rang " + (idx + 1) + " · " + (isHit ? "HIT" : "MISS") + " · " + shortName + " p." + sl.page;
      });

      // Citation output
      clear(citOutputContainer);
      citOutputContainer.appendChild(
        el("div", { className: "badge-row", style: { marginBottom: "0.5rem" } }, [
          el("span", { className: "viz-badge " + (res.hasCitations ? "viz-badge--ok" : "viz-badge--danger") },
            "has_citations = " + String(res.hasCitations)
          ),
          el("span", { className: "viz-badge " + (res.matchesExpected ? "viz-badge--ok" : "viz-badge--warn") },
            "matches_expected = " + String(res.matchesExpected)
          )
        ])
      );
      citOutputContainer.appendChild(
        el("pre", { className: "viz-code" },
          "cited_sources = " + JSON.stringify(res.cited) + "\n" +
          "latencies_ms  = [" + res.latencies.join(", ") + "]\n" +
          "P50 = " + res.p50.toFixed(1) + " ms · P95 = " + res.p95.toFixed(1) + " ms"
        )
      );

      // SVG Decision Tree
      clear(stage);
      var svgW = 740;
      var svgH = 290;
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 " + svgW + " " + svgH,
        width: String(svgW),
        height: String(svgH),
        role: "img",
        "aria-label": "Arbre de décision classify_error_bucket"
      });

      function onPath(nodeId) {
        return res.path.indexOf(nodeId) !== -1;
      }

      function drawEdge(x1, y1, x2, y2, label, active, labelDx, labelDy) {
        svg.appendChild(
          svgEl("line", {
            x1: x1,
            y1: y1,
            x2: x2,
            y2: y2,
            stroke: active ? "#38bdf8" : "#334155",
            "stroke-width": active ? 2.6 : 1.3
          })
        );
        if (label) {
          svg.appendChild(
            svgEl("text", {
              x: (x1 + x2) / 2 + (labelDx || 0),
              y: (y1 + y2) / 2 + (labelDy || -5),
              fill: active ? "#38bdf8" : "#7b8dab",
              "font-size": 10.5,
              "font-weight": 700,
              "text-anchor": "middle"
            }, label)
          );
        }
      }

      function drawNode(x, y, w, h, title, active, fillActive) {
        svg.appendChild(
          svgEl("rect", {
            x: x - w / 2,
            y: y - h / 2,
            width: w,
            height: h,
            rx: 7,
            fill: active ? (fillActive || "#0c2d48") : "#111827",
            stroke: active ? (fillActive ? "#f1f5f9" : "#38bdf8") : "#2e3c5c",
            "stroke-width": active ? 2 : 1
          })
        );
        svg.appendChild(
          svgEl("text", {
            x: x,
            y: y + 4,
            fill: active ? "#f1f5f9" : "#7b8dab",
            "font-size": 11,
            "font-weight": active ? 700 : 500,
            "text-anchor": "middle"
          }, title)
        );
      }

      svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9fb0cc", "font-size": 12, "font-weight": 700 },
        "Arbre de décision exact : classify_error_bucket() (eval_metrics.py)"
      ));

      drawEdge(190, 58, 95, 118, "Oui", onPath("unanswerable_yes"), -14, -4);
      drawEdge(190, 58, 340, 118, "Non", onPath("unanswerable_no"), 14, -4);

      drawEdge(95, 118, 58, 200, "False", onPath("bucket_wrong_abstention"), -16, 0);
      drawEdge(95, 118, 158, 200, "True", onPath("bucket_ok_unans"), 16, 0);

      drawEdge(340, 118, 265, 200, "False", onPath("bucket_retrieval_miss"), -16, 0);
      drawEdge(340, 118, 465, 172, "True", onPath("hit_yes"), 12, -6);

      drawEdge(465, 172, 385, 252, "< 0.7", onPath("bucket_hallucination"), -18, 0);
      drawEdge(465, 172, 575, 205, ">= 0.7", onPath("faith_ok"), 14, -6);

      drawEdge(575, 205, 515, 265, "< 0.7", onPath("bucket_generation_error"), -16, 0);
      drawEdge(575, 205, 665, 265, ">= 0.7", onPath("bucket_ok_final"), 16, 0);

      drawNode(190, 58, 146, 30, "1. is_unanswerable ?", onPath("root"));
      drawNode(95, 118, 134, 28, "correct_abstention ?", onPath("unanswerable_yes"));
      drawNode(340, 118, 128, 28, "2. retrieval.hit ?", onPath("unanswerable_no"));
      drawNode(465, 172, 134, 28, "3a. faithfulness >= 0.7 ?", onPath("hit_yes"));
      drawNode(575, 205, 134, 28, "3b. relevance >= 0.7 ?", onPath("faith_ok"));

      drawNode(58, 200, 108, 28, "wrong_abstention", onPath("bucket_wrong_abstention"), "#7f1d1d");
      drawNode(158, 200, 68, 28, "ok", onPath("bucket_ok_unans"), "#065f46");
      drawNode(265, 200, 102, 28, "retrieval_miss", onPath("bucket_retrieval_miss"), "#78350f");
      drawNode(385, 252, 96, 28, "hallucination", onPath("bucket_hallucination"), "#7f1d1d");
      drawNode(515, 265, 112, 28, "generation_error", onPath("bucket_generation_error"), "#7f1d1d");
      drawNode(665, 265, 76, 28, "ok", onPath("bucket_ok_final"), "#065f46");

      stage.appendChild(svg);
    }

    updateView();
    return {
      reset: function () {
        state.slots = cloneDefaultSlots();
        state.multiTarget = false;
        state.isUnanswerable = false;
        state.correctAbstention = true;
        state.faithfulness = 1.0;
        state.answerRelevance = 0.9;
        state.citationText = "Le backend tourne sur router.segfault [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 7].";
        state.latencySpike = false;
        updateView();
      }
    };
  });

  /* ========================================================================
     4. viz-c09 — Explorateur eval_v0 (61 Qs), Backoff Exponentiel & Safe-DOM
     ======================================================================== */
  dashboard.registerVisualizer("viz-c09", function (containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    var state = {
      bucketFilter: "ALL",
      selectedCategory: "ALL",
      retryMode: "transient_429",
      xssPayload: '<img src=x onerror="alert(\'XSS\')">'
    };

    clear(containerEl);
    var shell = el("div", { className: "viz-shell" });

    // Static real eval_v0 KPI summary cards
    shell.appendChild(
      el("div", { className: "viz-readout-grid" }, [
        makeStat(el, "Hit Rate@5 (55 rép.)", "90.9 %", "#34d399"),
        makeStat(el, "Recall@5", "80.5 %", "#fbbf24"),
        makeStat(el, "Precision@5", "34.5 %", "#f87171"),
        makeStat(el, "MRR", "0.798", "#38bdf8"),
        makeStat(el, "Faithfulness / Abst.", "100.0 % / 100.0 %", "#34d399"),
        makeStat(el, "Answer Relevance", "94.0 %", "#34d399"),
        makeStat(el, "Latence P50 / P95", "7285 / 16105 ms", "#a78bfa"),
        makeStat(el, "Buckets (61 Qs)", "54 ok · 5 ret · 2 gen", "#fbbf24")
      ])
    );

    // Persistent controls
    var controls = el("div", { className: "viz-controls" });
    var bGroup = el("div", { className: "viz-control-group", style: { flex: "1 1 320px" } });
    bGroup.appendChild(el("label", null, "Filtrer les 61 questions eval_v0 par error_bucket"));
    var bRow = el("div", { className: "badge-row" });
    var bucketButtons = [
      { id: "ALL", label: "Tous (61)" },
      { id: "ok", label: "ok (54)" },
      { id: "retrieval_miss", label: "retrieval_miss (5)" },
      { id: "generation_error", label: "generation_error (2)" }
    ].map(function (opt) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            state.bucketFilter = opt.id;
            updateView();
          }
        },
        opt.label
      );
      bRow.appendChild(btn);
      return { id: opt.id, node: btn };
    });
    bGroup.appendChild(bRow);
    controls.appendChild(bGroup);

    var catGroup = el("div", { className: "viz-control-group" });
    catGroup.appendChild(el("label", { for: "c09-cat-select" }, "Catégorie sélectionnée"));
    var catSel = el("select", {
      id: "c09-cat-select",
      className: "viz-select",
      onChange: function (ev) {
        state.selectedCategory = ev.target.value;
        updateView();
      }
    });
    catSel.appendChild(el("option", { value: "ALL" }, "Toutes les 6 catégories (61 Qs)"));
    EVAL_V0_CATEGORIES.forEach(function (c) {
      catSel.appendChild(el("option", { value: c.category }, c.category + " (" + c.count + ")"));
    });
    catGroup.appendChild(catSel);
    controls.appendChild(catGroup);
    shell.appendChild(controls);

    // Dynamic chart + failure table container
    var chartOutputContainer = el("div", { className: "viz-shell" });
    shell.appendChild(chartOutputContainer);

    // Bottom Split: Persistent Backoff controls + Persistent XSS input
    var bottomSplit = el("div", { className: "viz-split" });

    var backoffPane = el("div", { className: "compare-pane" });
    backoffPane.appendChild(el("strong", null, "Résilience API : Backoff exponentiel _call_with_retry (evaluate.py)"));
    var retryBtnsRow = el("div", { className: "badge-row", style: { margin: "0.5rem 0" } });
    var retryButtons = [
      { id: "transient_429", label: "Erreur 429 RESOURCE_EXHAUSTED" },
      { id: "transient_503", label: "Erreur 503 UNAVAILABLE" },
      { id: "permanent_400", label: "Erreur 400 non-transitoire" }
    ].map(function (rm) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            state.retryMode = rm.id;
            updateBackoff();
          }
        },
        rm.label
      );
      retryBtnsRow.appendChild(btn);
      return { id: rm.id, node: btn };
    });
    backoffPane.appendChild(retryBtnsRow);
    var backoffSvgWrap = el("div");
    backoffPane.appendChild(backoffSvgWrap);
    bottomSplit.appendChild(backoffPane);

    var xssPane = el("div", { className: "compare-pane" });
    xssPane.appendChild(el("strong", null, "Sécurité eval_dashboard.py : Safe-DOM (.textContent) vs injection HTML brute"));
    var xssInput = el("input", {
      id: "c09-xss-input",
      type: "text",
      className: "viz-input",
      style: { width: "100%", margin: "0.45rem 0" },
      "aria-label": "Charge XSS à tester",
      value: state.xssPayload,
      onInput: function (ev) {
        state.xssPayload = ev.target.value;
        updateXss();
      }
    });
    xssPane.appendChild(xssInput);
    var safeOut = el("div", { className: "viz-code", style: { marginBottom: "0.45rem", borderColor: "rgba(52, 211, 153, 0.5)" } });
    xssPane.appendChild(safeOut);
    xssPane.appendChild(
      el("div", { className: "feedback-banner is-error", style: { marginTop: 0, fontSize: "0.82rem" } }, [
        el("strong", null, "Sans Safe-DOM (écriture HTML brute non échappée) : "),
        el("span", null, "le navigateur interpréterait les balises '<' et '>' comme un nœud DOM exécutable (ex. attribut onerror), d'où la double protection _safe_json_for_html() + createElement/.textContent dans eval_dashboard.py.")
      ])
    );
    bottomSplit.appendChild(xssPane);
    shell.appendChild(bottomSplit);

    shell.appendChild(
      makeLegend(el, [
        { color: "#34d399", label: "ok (54/61) · Safe-DOM neutre" },
        { color: "#fbbf24", label: "retrieval_miss (5/61) · Backoff 4s→8s→16s→32s" },
        { color: "#f87171", label: "generation_error (2/61) · Erreur non-transitoire / XSS" },
        { color: "#a78bfa", label: "Latence Ops P50 (7285 ms) / P95 (16105 ms)" }
      ])
    );

    containerEl.appendChild(shell);

    function updateXss() {
      if (xssInput.value !== state.xssPayload) {
        xssInput.value = state.xssPayload;
      }
      safeOut.textContent = "Rendu Safe-DOM (.textContent) : " + state.xssPayload;
    }

    function updateBackoff() {
      retryButtons.forEach(function (item) {
        item.node.className = "viz-btn " + (state.retryMode === item.id ? "is-active" : "viz-btn-secondary");
      });
      clear(backoffSvgWrap);
      var isTransient = state.retryMode !== "permanent_400";
      var bSvg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 460 115",
        width: "460",
        height: "115",
        role: "img",
        "aria-label": "Chronologie du backoff exponentiel 4s 8s 16s 32s"
      });
      var delays = isTransient ? [4, 8, 16, 32] : [0];
      var nodesX = [38, 134, 230, 326, 422];
      if (isTransient) {
        for (var d = 0; d < delays.length; d += 1) {
          bSvg.appendChild(svgEl("line", { x1: nodesX[d], y1: 48, x2: nodesX[d + 1], y2: 48, stroke: "#fbbf24", "stroke-width": 2.5 }));
          bSvg.appendChild(svgEl("text", { x: (nodesX[d] + nodesX[d + 1]) / 2, y: 36, fill: "#fbbf24", "font-size": 11, "font-weight": 700, "text-anchor": "middle" }, delays[d] + " s"));
        }
        nodesX.forEach(function (nx, idx) {
          var isLast = idx === nodesX.length - 1;
          bSvg.appendChild(svgEl("circle", { cx: nx, cy: 48, r: 14, fill: isLast ? "#065f46" : "#78350f", stroke: isLast ? "#34d399" : "#fbbf24", "stroke-width": 2 }));
          bSvg.appendChild(svgEl("text", { x: nx, y: 52, fill: "#f1f5f9", "font-size": 10.5, "font-weight": 700, "text-anchor": "middle" }, "T" + idx));
        });
        bSvg.appendChild(svgEl("text", { x: 14, y: 94, fill: "#34d399", "font-size": 11, "font-weight": 600 },
          "_is_transient_error() = True -> max_retries=4, attente max 4+8+16+32 = 60 s."
        ));
      } else {
        bSvg.appendChild(svgEl("circle", { cx: 48, cy: 48, r: 15, fill: "#7f1d1d", stroke: "#f87171", "stroke-width": 2 }));
        bSvg.appendChild(svgEl("text", { x: 48, y: 52, fill: "#f1f5f9", "font-size": 10.5, "font-weight": 700, "text-anchor": "middle" }, "T0"));
        bSvg.appendChild(svgEl("text", { x: 82, y: 52, fill: "#f87171", "font-size": 11.5, "font-weight": 700 }, "Arrêt immédiat (raise) : erreur non-transitoire"));
        bSvg.appendChild(svgEl("text", { x: 14, y: 94, fill: "#9fb0cc", "font-size": 11 },
          "_is_transient_error() = False -> aucun retry inutile sur erreur de schéma/clé."
        ));
      }
      backoffSvgWrap.appendChild(bSvg);
    }

    function updateView() {
      bucketButtons.forEach(function (item) {
        item.node.className = "viz-btn " + (state.bucketFilter === item.id ? "is-active" : "viz-btn-secondary");
      });
      if (catSel.value !== state.selectedCategory) {
        catSel.value = state.selectedCategory;
      }

      clear(chartOutputContainer);

      var stage = el("div", { className: "viz-stage" });
      var svgW = 740;
      var svgH = 250;
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 " + svgW + " " + svgH,
        width: String(svgW),
        height: String(svgH),
        role: "img",
        "aria-label": "Répartition eval_v0 par catégorie et cause racine"
      });

      svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9fb0cc", "font-size": 12, "font-weight": 700 },
        "Répartition réelle eval_v0 (61 questions) · Hit Rate, MRR & Error Buckets par catégorie"
      ));

      var rowH = 34;
      var startY = 34;
      var barX = 160;
      var maxCountScale = 15;
      var barUnitW = 24;

      EVAL_V0_CATEGORIES.forEach(function (cat, idx) {
        var y = startY + idx * rowH;
        var isCatSelected = state.selectedCategory === "ALL" || state.selectedCategory === cat.category;
        var rowOpacity = isCatSelected ? "1" : "0.38";

        svg.appendChild(
          svgEl("text", {
            x: 14,
            y: y + 18,
            fill: "#f1f5f9",
            "font-size": 11.5,
            "font-weight": 700,
            opacity: rowOpacity
          }, cat.category + " (" + cat.count + ")")
        );

        var okW = (state.bucketFilter === "ALL" || state.bucketFilter === "ok") ? cat.buckets.ok * barUnitW : 0;
        var retW = (state.bucketFilter === "ALL" || state.bucketFilter === "retrieval_miss") ? cat.buckets.retrieval_miss * barUnitW : 0;
        var genW = (state.bucketFilter === "ALL" || state.bucketFilter === "generation_error") ? cat.buckets.generation_error * barUnitW : 0;

        svg.appendChild(svgEl("rect", { x: barX, y: y + 5, width: maxCountScale * barUnitW, height: 18, rx: 4, fill: "#172033", opacity: rowOpacity }));
        var curX = barX;
        if (okW > 0) {
          svg.appendChild(svgEl("rect", { x: curX, y: y + 5, width: okW, height: 18, rx: 3, fill: "#34d399", opacity: rowOpacity }));
          curX += okW;
        }
        if (retW > 0) {
          svg.appendChild(svgEl("rect", { x: curX, y: y + 5, width: retW, height: 18, rx: 3, fill: "#fbbf24", opacity: rowOpacity }));
          curX += retW;
        }
        if (genW > 0) {
          svg.appendChild(svgEl("rect", { x: curX, y: y + 5, width: genW, height: 18, rx: 3, fill: "#f87171", opacity: rowOpacity }));
        }

        var metricSummary = cat.hit_rate === null
          ? "Abstention 100% · Faith. 100%"
          : "Hit " + pctStr(cat.hit_rate, 1) + " · MRR " + cat.mrr.toFixed(3) + " · Cit. " + pctStr(cat.citation_match_rate, 1);
        svg.appendChild(
          svgEl("text", { x: barX + maxCountScale * barUnitW + 14, y: y + 18, fill: "#9fb0cc", "font-size": 10.5, opacity: rowOpacity },
            metricSummary
          )
        );
      });

      stage.appendChild(svg);
      chartOutputContainer.appendChild(stage);

      var filteredFailures = EVAL_V0_FAILURES.filter(function (f) {
        if (state.bucketFilter === "ok") return false;
        if (state.bucketFilter !== "ALL" && f.bucket !== state.bucketFilter) return false;
        if (state.selectedCategory !== "ALL" && f.category !== state.selectedCategory) return false;
        return true;
      });

      var failPane = el("div", { className: "compare-pane" });
      failPane.appendChild(
        el("strong", null,
          state.bucketFilter === "ok"
            ? "54 questions classées 'ok' (0 hallucination, 0 wrong_abstention)"
            : "Questions en échec réelles dans eval_v0.json (" + filteredFailures.length + " affichées)"
        )
      );

      if (filteredFailures.length > 0) {
        failPane.appendChild(
          el("table", { className: "viz-table", style: { marginTop: "0.55rem" } }, [
            el("thead", null, [
              el("tr", null, [
                el("th", null, "#"),
                el("th", null, "Catégorie"),
                el("th", null, "Cause"),
                el("th", null, "Cible & Question"),
                el("th", null, "Diagnostic Juge")
              ])
            ]),
            el(
              "tbody",
              null,
              filteredFailures.map(function (f) {
                return el("tr", null, [
                  el("td", null, String(f.index)),
                  el("td", null, f.category),
                  el("td", null, el("span", { className: "viz-badge " + (f.bucket === "retrieval_miss" ? "viz-badge--warn" : "viz-badge--danger") }, f.bucket)),
                  el("td", null, [el("div", { style: { fontWeight: "600" } }, f.target), el("div", { className: "muted" }, f.question)]),
                  el("td", null, f.judgeNote)
                ]);
              })
            )
          ])
        );
      }
      chartOutputContainer.appendChild(failPane);

      updateBackoff();
      updateXss();
    }

    updateView();
    return {
      reset: function () {
        state.bucketFilter = "ALL";
        state.selectedCategory = "ALL";
        state.retryMode = "transient_429";
        state.xssPayload = '<img src=x onerror="alert(\'XSS\')">';
        updateView();
      }
    };
  });

  /* ========================================================================
     5. viz-c10 — Simulateur A/B Roadmap (#132) & Boucle Agent IA (#133)
     ======================================================================== */
  dashboard.registerVisualizer("viz-c10", function (containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    var state = {
      enabledAxes: {
        docling: false,
        contextual: false,
        bm25: false,
        rerank: false
      },
      agentStep: 1
    };

    clear(containerEl);
    var shell = el("div", { className: "viz-shell" });

    // Mandatory clear roadmap banner
    shell.appendChild(
      el("div", { className: "feedback-banner is-gap", style: { marginTop: 0 } }, [
        el("span", { className: "viz-badge viz-badge--warn", style: { marginRight: "0.5rem" } },
          "Feuille de route #132–#133 (non implémenté dans src/)"
        ),
        el("span", null,
          "Les axes A/B et la boucle agent ci-dessous sont planifiés dans colab/CHALLENGES.md et README.md. Les seuls scores mesurés dans le dépôt restent ceux de eval_v0 (61 questions)."
        )
      ])
    );

    // Persistent controls for #132 axes
    var controls = el("div", { className: "viz-controls" });
    var axesGroup = el("div", { className: "viz-control-group", style: { flex: "1 1 100%" } });
    axesGroup.appendChild(el("label", null, "Activer les axes d'optimisation A/B (#132) pour visualiser les modes d'échec v0 ciblés et leur coût"));
    var btnRow = el("div", { className: "badge-row" });
    var axisButtons = C10_ROADMAP_AXES.map(function (ax) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            state.enabledAxes[ax.id] = !state.enabledAxes[ax.id];
            updateAxesOutput();
          }
        },
        "+ " + ax.shortLabel
      );
      btnRow.appendChild(btn);
      return { ax: ax, node: btn };
    });
    axesGroup.appendChild(btnRow);
    controls.appendChild(axesGroup);
    shell.appendChild(controls);

    var axesOutputContainer = el("div", { className: "viz-shell" });
    shell.appendChild(axesOutputContainer);

    // Persistent #133 Agent Loop Stepper controls
    var agentBox = el("div", { className: "compare-pane" });
    var prevStepBtn = el(
      "button",
      {
        type: "button",
        className: "viz-btn viz-btn-secondary",
        onClick: function () {
          state.agentStep = Math.max(1, state.agentStep - 1);
          updateAgentStep();
        }
      },
      "← Étape préc."
    );
    var nextStepBtn = el(
      "button",
      {
        type: "button",
        className: "viz-btn viz-btn-primary",
        onClick: function () {
          state.agentStep = Math.min(C10_AGENT_STEPS.length, state.agentStep + 1);
          updateAgentStep();
        }
      },
      "Étape suiv. →"
    );
    agentBox.appendChild(
      el("div", { className: "concept-header-top", style: { marginBottom: "0.6rem" } }, [
        el("div", null, [
          el("span", { className: "viz-badge viz-badge--info", style: { marginRight: "0.45rem" } }, "Feuille de route #133"),
          el("strong", null, "Boucle Agent IA outillé vs RAG statique v0 (cas #10 multi_hop)")
        ]),
        el("div", { className: "badge-row" }, [prevStepBtn, nextStepBtn])
      ])
    );

    var stepPillsRow = el("div", { className: "badge-row", style: { marginBottom: "0.65rem" } });
    var stepPillButtons = C10_AGENT_STEPS.map(function (st) {
      var btn = el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            state.agentStep = st.step;
            updateAgentStep();
          }
        },
        "Étape " + st.step + " · " + st.role
      );
      stepPillsRow.appendChild(btn);
      return { st: st, node: btn };
    });
    agentBox.appendChild(stepPillsRow);

    var agentStepOutput = el("div");
    agentBox.appendChild(agentStepOutput);
    shell.appendChild(agentBox);

    shell.appendChild(
      makeLegend(el, [
        { color: "#38bdf8", label: "Baseline v0 mesurée / Axe #132 activé" },
        { color: "#34d399", label: "Mode d'échec v0 ciblé par la combinaison d'axes" },
        { color: "#f87171", label: "Mode d'échec v0 non encore adressé" },
        { color: "#fbbf24", label: "Feuille de route non implémentée dans src/" }
      ])
    );

    containerEl.appendChild(shell);

    function updateAxesOutput() {
      axisButtons.forEach(function (item) {
        var on = !!state.enabledAxes[item.ax.id];
        item.node.className = "viz-btn " + (on ? "is-active" : "viz-btn-secondary");
        item.node.textContent = (on ? "✓ " : "+ ") + item.ax.shortLabel;
      });

      clear(axesOutputContainer);

      var activeAxes = C10_ROADMAP_AXES.filter(function (ax) { return !!state.enabledAxes[ax.id]; });
      var addedLatencyMs = activeAxes.reduce(function (acc, ax) { return acc + ax.latencyCostMs; }, 0);
      var targetedMisses = 0;
      if (state.enabledAxes.docling) targetedMisses += 2;
      if (state.enabledAxes.bm25) targetedMisses += 2;
      if (state.enabledAxes.contextual) targetedMisses += 1;
      if (targetedMisses > 5) targetedMisses = 5;

      var targetedGenErr = state.enabledAxes.contextual ? 2 : (state.enabledAxes.rerank ? 1 : 0);
      var targetsNoise = !!state.enabledAxes.rerank;

      axesOutputContainer.appendChild(
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Baseline v0 mesurée", "90.9% Hit · 0.798 MRR", "#38bdf8"),
          makeStat(el, "retrieval_miss v0 ciblés", targetedMisses + " / 5 ciblés (#132)", targetedMisses > 0 ? "#34d399" : "#fbbf24"),
          makeStat(el, "generation_error v0 ciblés", targetedGenErr + " / 2 ciblés (#132)", targetedGenErr > 0 ? "#34d399" : "#fbbf24"),
          makeStat(el, "Bruit top-5 (65.5%) ciblé", targetsNoise ? "Oui (Cross-Encoder)" : "Non ciblé", targetsNoise ? "#34d399" : "#9fb0cc"),
          makeStat(el, "Surcoût latence requête", "+" + addedLatencyMs + " ms est.", addedLatencyMs > 300 ? "#fbbf24" : "#34d399"),
          makeStat(el, "Axes activés", activeAxes.length + " / 4", "#a78bfa")
        ])
      );

      var stage = el("div", { className: "viz-stage" });
      var svgW = 740;
      var svgH = 225;
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 " + svgW + " " + svgH,
        width: String(svgW),
        height: String(svgH),
        role: "img",
        "aria-label": "Matrice de ciblage des axes A/B #132 sur les défauts v0"
      });

      svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9fb0cc", "font-size": 12, "font-weight": 700 },
        "Couverture théorique des défauts v0 (à valider en A/B réel sur eval_v1..v4)"
      ));

      var v0Problems = [
        { id: "miss_table", label: "retrieval_miss #28 (tableaux RAM)", hitBy: !!state.enabledAxes.docling },
        { id: "miss_terms", label: "retrieval_miss #18/#22 (termes exacts)", hitBy: !!state.enabledAxes.bm25 || !!state.enabledAxes.docling },
        { id: "miss_edge", label: "retrieval_miss #42 (contexte section)", hitBy: !!state.enabledAxes.contextual },
        { id: "gen_multi", label: "generation_error #10/#37 (multi-hop)", hitBy: !!state.enabledAxes.contextual || !!state.enabledAxes.rerank },
        { id: "noise_mrr", label: "Precision@5=34.5% & 10 hits hors rang 1", hitBy: !!state.enabledAxes.rerank || !!state.enabledAxes.bm25 }
      ];

      C10_ROADMAP_AXES.forEach(function (ax, idx) {
        var ay = 48 + idx * 42;
        var active = !!state.enabledAxes[ax.id];
        svg.appendChild(svgEl("rect", {
          x: 16, y: ay - 14, width: 220, height: 28, rx: 6,
          fill: active ? "rgba(56, 189, 248, 0.16)" : "#111827",
          stroke: active ? "#38bdf8" : "#2e3c5c",
          "stroke-width": active ? 2 : 1
        }));
        svg.appendChild(svgEl("text", { x: 26, y: ay + 4, fill: active ? "#f1f5f9" : "#7b8dab", "font-size": 11, "font-weight": 700 }, ax.shortLabel));
      });

      v0Problems.forEach(function (pb, pIdx) {
        var py = 46 + pIdx * 35;
        svg.appendChild(svgEl("rect", {
          x: 420, y: py - 12, width: 304, height: 25, rx: 6,
          fill: pb.hitBy ? "rgba(52, 211, 153, 0.16)" : "rgba(248, 113, 113, 0.1)",
          stroke: pb.hitBy ? "#34d399" : "#7f1d1d",
          "stroke-width": pb.hitBy ? 1.8 : 1
        }));
        svg.appendChild(svgEl("text", { x: 432, y: py + 4, fill: pb.hitBy ? "#34d399" : "#f87171", "font-size": 10.5, "font-weight": 600 },
          (pb.hitBy ? "Ciblé · " : "Non couvert · ") + pb.label
        ));
      });

      var links = [
        [0, 0, "docling"], [0, 1, "docling"],
        [1, 2, "contextual"], [1, 3, "contextual"],
        [2, 1, "bm25"], [2, 4, "bm25"],
        [3, 3, "rerank"], [3, 4, "rerank"]
      ];
      links.forEach(function (lnk) {
        var active = !!state.enabledAxes[lnk[2]];
        var y1 = 48 + lnk[0] * 42;
        var y2 = 46 + lnk[1] * 35;
        svg.appendChild(svgEl("line", {
          x1: 236, y1: y1, x2: 420, y2: y2,
          stroke: active ? "#34d399" : "#26324d",
          "stroke-width": active ? 2.2 : 1,
          "stroke-dasharray": active ? "none" : "4 3"
        }));
      });

      stage.appendChild(svg);
      axesOutputContainer.appendChild(stage);

      if (activeAxes.length > 0) {
        var costList = el("div", { className: "two-col-grid" });
        activeAxes.forEach(function (ax) {
          costList.appendChild(
            el("div", { className: "compare-pane" }, [
              el("strong", null, ax.title),
              el("div", { className: "muted", style: { fontSize: "0.8rem", margin: "0.2rem 0 0.4rem" } }, ax.sourceRef),
              el("div", { style: { fontSize: "0.84rem" } }, [
                el("strong", null, "Cible : "),
                el("span", null, ax.targetsFailureModes.join(" ; "))
              ]),
              el("div", { style: { fontSize: "0.84rem", marginTop: "0.25rem" } }, [
                el("strong", null, "Coût payé : "),
                el("span", null, ax.ingestionNote + " " + ax.complexityCost)
              ])
            ])
          );
        });
        axesOutputContainer.appendChild(costList);
      }
    }

    function updateAgentStep() {
      prevStepBtn.disabled = state.agentStep <= 1;
      nextStepBtn.disabled = state.agentStep >= C10_AGENT_STEPS.length;
      stepPillButtons.forEach(function (item) {
        item.node.className = "viz-btn " + (state.agentStep === item.st.step ? "is-active" : "viz-btn-secondary");
      });

      clear(agentStepOutput);
      var curStep = C10_AGENT_STEPS[state.agentStep - 1];
      agentStepOutput.appendChild(
        el("div", { className: "viz-split" }, [
          el("div", { className: "viz-stat" }, [
            el("div", { className: "viz-stat-label" }, "Agent IA outillé #133 (planifié)"),
            el("div", { style: { fontWeight: "700", color: "#38bdf8", margin: "0.25rem 0" } }, curStep.tool),
            el("p", { style: { margin: 0, fontSize: "0.86rem" } }, curStep.detail)
          ]),
          el("div", { className: "viz-stat" }, [
            el("div", { className: "viz-stat-label" }, "Comparaison RAG statique v0 (implémenté)"),
            el("p", { style: { margin: "0.25rem 0 0", fontSize: "0.86rem" } }, curStep.staticRagCompare)
          ])
        ])
      );
    }

    updateAxesOutput();
    updateAgentStep();
    return {
      reset: function () {
        state.enabledAxes = { docling: false, contextual: false, bm25: false, rerank: false };
        state.agentStep = 1;
        updateAxesOutput();
        updateAgentStep();
      }
    };
  });
})(typeof window !== "undefined" ? window : globalThis);
