(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard) {
    throw new Error("RAGDashboard must be initialized before viz_pipeline.js");
  }

  // ==========================================================================
  // Données statiques vérifiées du dépôt RAG SC26 (100 % embarquées)
  // ==========================================================================

  // Longueurs exactes (en caractères) des 176 DocumentPages non vides du corpus SC26
  var SC26_PAGE_LENGTHS = [
    752, 1348, 2136, 2104, 204, 2141, 3126, 2488, 2636, 2374, 2324, 1630, 3569, 4746, 3265, 3316,
    2512, 3067, 2820, 3124, 2372, 2140, 2132, 2291, 3497, 1620, 2733, 2589, 2402, 3258, 3032, 2726,
    2726, 2989, 2301, 2433, 1772, 2707, 2847, 3441, 1095, 2628, 3238, 2622, 3075, 1234, 2558, 690,
    2571, 2008, 2577, 2146, 2593, 2955, 2580, 1315, 2849, 1798, 2396, 2893, 2293, 2431, 2093, 2754,
    1395, 3209, 1697, 931, 3242, 3073, 473, 2236, 1632, 784, 2094, 1861, 2759, 2301, 2449, 3079,
    2886, 3642, 2683, 2804, 2838, 985, 2785, 2326, 2335, 3409, 3273, 1312, 2067, 2918, 2300, 2439,
    1915, 1769, 2444, 2257, 1977, 1788, 3072, 2541, 1788, 2587, 3127, 3055, 842, 2463, 1706, 2527,
    2405, 3224, 2728, 2943, 2822, 1110, 1946, 1984, 2531, 992, 2835, 2594, 2459, 2175, 1741, 1527,
    3336, 1477, 846, 3029, 3345, 761, 1584, 2520, 2253, 2057, 1591, 2596, 932, 1880, 2361, 2228,
    2192, 2592, 1568, 2431, 1985, 2923, 3040, 2230, 863, 2946, 2543, 2593, 1493, 2477, 2542, 2142,
    2814, 2660, 2278, 1851, 2913, 1020, 3009, 1938, 2349, 1884, 2235, 2497, 2583, 1625, 4950, 2144
  ];

  var SCC26_PAGE1_EXCERPT =
    "1\n" +
    "Student Cluster Competition 26\n" +
    "Final Hardware Architecture Proposal\n" +
    "Team SegFAUlt\n" +
    "Nikita Bloshchanevich, Anna-Lena Burger, Stephane Montcheu Tchuatui, Faris Muzaferija, Oliver Kilo,\n" +
    "Leon Weckert, Jan Laukemann\n" +
    "I. HARDWARE CONFIGURATION\n" +
    "Our hardware is generously sponsored by our partner MEG-\n" +
    "WARE. Together, we developed a reliable cluster configuration\n" +
    "suited to the challenges of the Student Cluster Competition\n" +
    "and its applications. Our setup consists of three 128-core AMD\n" +
    "EPYC™9965 CPU nodes, each with 768 GB RDIMM DDR5-\n" +
    "4800 DRAM. Two of the nodes will additionally host eight\n" +
    "NVIDIA H200 NVL GPUs each, connected via two four-way\n" +
    "NVLink bridges per node. Furthermore, the CPU node, also\n" +
    "acting as headnode, is equipped with 30 TB storage for large\n" +
    "datasets and software storage tasks and serves as SSD-based\n" +
    "NFS storage to the cluster. The nodes will be connected by\n" +
    "dual NDR200 Infiniband, providing a 400Gb/s transfer rate\n" +
    "while the access to the cluster will be handled by a managed\n" +
    "ethernet switch. The whole cluster is air-cooled and we can\n" +
    "confirm that we will bring appropriate C13/C19 cables for the\n" +
    "Vertiv Geist NR30214 PDUs. We have an x86-based Mini-\n" +
    "PC running Debian 13 as our router and firewall; it has two\n" +
    "LAN ports, one for WAN and one towards the trunk port of the\n" +
    "managed switch. We will use VLAN tagging to partition\n" +
    "our network into the following isolated VLAN segments, and\n" +
    "route between them using the Mini-PC: 1. Compute nodes;\n" +
    "these have access to the internet 2. The BMCs. They are fully\n" +
    "isolated and cannot access the internet for security reasons.\n" +
    "They can only be reached from the Admin subnet. 3. Admins\n" +
    "(our laptops at the competition). These are allowed to access\n" +
    "the compute nodes as well as the BMCs and internet. 4.\n" +
    "Customers. As part of the CORE evaluation, we may be asked\n" +
    "to onboard ”customers”. They will be able to plug into the\n" +
    "customer network, and will only be allowed to access the\n" +
    "compute nodes and the internet.\n" +
    "All hardware will be properly enclosed and mounted in a\n" +
    "rock provided by us. A simple design of the cluster architecture\n" +
    "can be seen in Figure 1.\n" +
    "With CPU and GPU TDPs of 500 W and 600 W, respec-\n" +
    "tively, total power theoretically reaches 11.1 kW (excluding\n" +
    "fans and switch), slightly above the 10 kW limit. However,\n" +
    "since CPUs will be underutilized during GPU tasks—drawing\n" +
    "around 50% TDP—the accelerators can run at the sweet spot\n" +
    "of 1000–1400 MHz frequency achieving the most FLOPs/W\n" +
    "with an approximate power draw of 300–400 W, resulting in an\n" +
    "All authors are with the Department of Computer Science, Friedrich-\n" +
    "Alexander Universit¨at Erlangen-N¨urnberg, Germany\n" +
    "J. Laukemann is with the Erlangen National High Performance Computing\n" +
    "Center (NHR@FAU), Erlangen, Germany\n" +
    "overall power draw of 5.5–7.5 kW excluding fans and switch\n" +
    "that do not account for more than 2 kW. For CPU-only tasks,\n" +
    "the GPUs can be throttled to less than 200 W and the CPUs can\n" +
    "run on turbo mode for the highest achievable performance. A\n" +
    "setup of three nodes also allows dynamic resource distribution\n" +
    "for working on several tasks in parallel, as part of the team can\n" +
    "utilize one node for the mystery application and on compiling\n" +
    "and testing before deploying the run to the other two nodes.\n" +
    "II. SOFTWARE CONFIGURATION\n" +
    "Our software-stack is comprised of multiple roles:\n" +
    "• The operating system is AlmaLinux 10\n" +
    "• Our configuration and user management are done using\n" +
    "Ansible\n" +
    "• We have Spack environments for installing common HPC\n" +
    "dependencies\n" +
    "• We use Slurm for job submission and allocation\n" +
    "• We have job monitoring using ClusterCockpit\n" +
    "• We have an NFS server on the login-node\n" +
    "• We use hpc-workspace to prevent disks from uncontrolled\n" +
    "filling\n" +
    "For the Linux distribution, we decided on AlmaLinux 10,\n" +
    "because it is a mature, stable platform fully supported by our\n" +
    "main NVIDIA software requirements, while having relatively\n" +
    "recent software. The installation of CUDA, NVIDIA drivers,\n" +
    "as well as DOCA-OFED was supported out-of-the-box from\n" +
    "packages and NVIDIA repositories. Another advantage for\n" +
    "us is that our university clusters from the NHR also use\n" +
    "AlmaLinux, so that the operating environments could be made\n" +
    "more similar.\n" +
    "We chose Ansible for configuration management. Ansible\n" +
    "has many advantages at our scale: it is simple to deploy from\n" +
    "a laptop, and does not require setting up a dedicated master\n" +
    "server like SaltStack. This makes it convenient in a student\n" +
    "cluster competition environment, even if things go wrong. We\n" +
    "use Ansible to deploy the systems, apply changes, and manage\n" +
    "users and groups.\n" +
    "For dependency management, we rely on a global Spack\n" +
    "installation with multiple Spack environments partitioned by\n" +
    "different compilers and CUDA versions. Spack is used by\n" +
    "many production HPC centers, including our home institution\n" +
    "NHR@FAU and LLNL. Spack packages a lot of useful depen-\n" +
    "dencies for the cluster competition. For example, all depen-\n" +
    "dencies of WRF, as well as various old mystery applications,";

  function makeLegend(el, items) {
    var wrap = el("div", { className: "viz-legend", "aria-label": "Légende de la visualisation" });
    for (var i = 0; i < items.length; i += 1) {
      wrap.appendChild(
        el("span", { className: "viz-legend-item" }, [
          el("span", {
            className: "viz-legend-swatch",
            style: { backgroundColor: items[i].color }
          }),
          el("span", null, items[i].label)
        ])
      );
    }
    return wrap;
  }

  function makeStat(el, label, value, toneClass) {
    return el("div", { className: "viz-stat" }, [
      el("div", { className: "viz-stat-label" }, label),
      el("div", { className: "viz-stat-value" + (toneClass ? " " + toneClass : "") }, value)
    ]);
  }

  // ==========================================================================
  // VIZ-C01 : Pipeline RAG & Contrats Pydantic + Settings
  // ==========================================================================
  function mountVizC01(containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    var STAGES = [
      {
        id: "PDF",
        title: "Fichier PDF",
        sub: "data/pdfs/*.pdf",
        module: "ingest.py (entrée)",
        color: "#9fb0cc",
        fields: [
          { name: "DOCUMENTATION-CLUSTERCOCKPIT.pdf", type: "71 pages", sample: "113 chunks (offset 0)" },
          { name: "DOCUMENTATION-HPC-WORKSPACE.pdf", type: "59 pages", sample: "90 chunks (offset -1, couverture p.0)" },
          { name: "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", type: "44 pages", sample: "63 chunks (offset 0)" },
          { name: "SCC26_Final_Hardware_Architecture__Edit_.pdf", type: "2 pages", sample: "4 chunks (offset 0)" }
        ],
        note: "4 PDFs bruts sur disque (176 pages physiques non vides au total). Aucune contrainte Pydantic avant load_pdfs()."
      },
      {
        id: "DocumentPage",
        title: "DocumentPage",
        sub: "models.py · 176 pages",
        module: "ingest.py → load_pdfs()",
        color: "#38bdf8",
        fields: [
          { name: "source", type: "str", sample: "\"DOCUMENTATION-HPC-WORKSPACE.pdf\"" },
          { name: "page", type: "int", sample: "0..58 (numéro imprimé 1-indexé + offset)" },
          { name: "text", type: "str", sample: "\"ÉQUIPE SEGFAULT · CLUSTER DE COMPÉTITION PANTHEON...\"" }
        ],
        note: "Chaque page non vide devient un DocumentPage validé. Les pages vides après .strip() sont ignorées."
      },
      {
        id: "Chunk",
        title: "Chunk",
        sub: "models.py · 270 chunks (v0)",
        module: "chunking.py → chunk_pages()",
        color: "#a78bfa",
        fields: [
          { name: "chunk_id", type: "str", sample: "\"DOCUMENTATION-HPC-WORKSPACE.pdf::p4::c0\"" },
          { name: "source", type: "str", sample: "\"DOCUMENTATION-HPC-WORKSPACE.pdf\"" },
          { name: "page", type: "int", sample: "4" },
          { name: "chunk_index", type: "int", sample: "0 (= idx // step)" },
          { name: "text", type: "str", sample: "Extrait <= chunk_size_chars (2400 car. en v0)" }
        ],
        note: "Sensible à chunk_size_chars et chunk_overlap_chars. Identifiant déterministe permettant collection.upsert() idempotent."
      },
      {
        id: "RetrievedChunk",
        title: "RetrievedChunk",
        sub: "models.py · top_k=5",
        module: "retrieve.py → retrieve()",
        color: "#34d399",
        fields: [
          { name: "chunk", type: "Chunk", sample: "Objet Chunk reconstruit depuis ChromaDB" },
          { name: "score", type: "float", sample: "0.842 (= 1.0 - distance cosinus)" }
        ],
        note: "Sensible à top_k (défaut 5) et embedding_model=\"gemini-embedding-001\" (RETRIEVAL_QUERY)."
      },
      {
        id: "GenerationTrace",
        title: "GenerationTrace",
        sub: "models.py · traces/*.json",
        module: "generate.py → generate_answer()",
        color: "#fbbf24",
        fields: [
          { name: "question", type: "str", sample: "\"Quel nœud gère hpc-workspace ?\"" },
          { name: "retrieved_chunks", type: "list[RetrievedChunk]", sample: "[top_k éléments]" },
          { name: "system_prompt", type: "str", sample: "SYSTEM_PROMPT (3 règles d'ancrage)" },
          { name: "answer", type: "str", sample: "Réponse + citations [fichier, p. X]" },
          { name: "latency_ms", type: "float", sample: "7285.0 (P50 eval_v0)" },
          { name: "prompt_tokens / output_tokens", type: "int | None", sample: "usage_metadata Gemini" }
        ],
        note: "Sensible à temperature (0.1 en v0) et generation_model=\"gemini-3.8-flash\". Persisté dans traces/ (69 logs JSON)."
      }
    ];

    var state = {
      selectedStageId: "Chunk",
      chunkSize: 2400,
      overlap: 360,
      topK: 5,
      temperature: 0.1
    };

    var shell = el("div", { className: "viz-shell" });
    containerEl.appendChild(shell);

    // Contrôles montés une seule fois pour préserver le focus clavier
    var lblChunkSize = el("label", { for: "c01-chunk-size" });
    var sliderChunkSize = el("input", {
      id: "c01-chunk-size",
      type: "range",
      className: "viz-slider",
      min: "400",
      max: "3200",
      step: "100",
      value: String(state.chunkSize),
      onInput: function (ev) {
        state.chunkSize = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var lblOverlap = el("label", { for: "c01-overlap" });
    var sliderOverlap = el("input", {
      id: "c01-overlap",
      type: "range",
      className: "viz-slider",
      min: "0",
      max: "1200",
      step: "40",
      value: String(state.overlap),
      onInput: function (ev) {
        state.overlap = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var lblTopK = el("label", { for: "c01-topk" });
    var sliderTopK = el("input", {
      id: "c01-topk",
      type: "range",
      className: "viz-slider",
      min: "1",
      max: "10",
      step: "1",
      value: String(state.topK),
      onInput: function (ev) {
        state.topK = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var lblTemp = el("label", { for: "c01-temp" });
    var sliderTemp = el("input", {
      id: "c01-temp",
      type: "range",
      className: "viz-slider",
      min: "0",
      max: "1",
      step: "0.1",
      value: String(state.temperature),
      onInput: function (ev) {
        state.temperature = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var controls = el("div", { className: "viz-controls" }, [
      el("div", { className: "viz-control-group" }, [lblChunkSize, sliderChunkSize]),
      el("div", { className: "viz-control-group" }, [lblOverlap, sliderOverlap]),
      el("div", { className: "viz-control-group" }, [lblTopK, sliderTopK]),
      el("div", { className: "viz-control-group" }, [lblTemp, sliderTemp]),
      el(
        "button",
        {
          type: "button",
          className: "viz-btn viz-btn-secondary",
          onClick: function () {
            resetState();
          }
        },
        "Valeurs v0 (Settings)"
      )
    ]);
    shell.appendChild(controls);

    var outputWrap = el("div", { className: "viz-shell" });
    shell.appendChild(outputWrap);

    function syncControls() {
      lblChunkSize.textContent = "chunk_size_chars = " + state.chunkSize;
      sliderChunkSize.value = String(state.chunkSize);
      lblOverlap.textContent = "chunk_overlap_chars = " + state.overlap;
      sliderOverlap.value = String(state.overlap);
      lblTopK.textContent = "top_k = " + state.topK;
      sliderTopK.value = String(state.topK);
      lblTemp.textContent = "temperature = " + state.temperature.toFixed(1);
      sliderTemp.value = String(state.temperature);
    }

    function computeCorpusChunks(chunkSize, overlap) {
      if (overlap >= chunkSize) return null;
      var step = chunkSize - overlap;
      var total = 0;
      for (var p = 0; p < SC26_PAGE_LENGTHS.length; p += 1) {
        var pageLen = SC26_PAGE_LENGTHS[p];
        for (var idx = 0; idx < pageLen; idx += step) {
          total += 1;
          if (idx + chunkSize >= pageLen) break;
        }
      }
      return total;
    }

    function renderOutput() {
      clear(outputWrap);

      var invariantOk = state.overlap >= 0 && state.overlap < state.chunkSize;
      var stepVal = state.chunkSize - state.overlap;
      var exactChunks = computeCorpusChunks(state.chunkSize, state.overlap);

      if (!invariantOk) {
        outputWrap.appendChild(
          el("div", { className: "feedback-banner is-error", style: { marginTop: 0 } }, [
            el("strong", null, "Invariant violé (overlap >= chunk_size) : "),
            el(
              "span",
              null,
              "step = " +
                state.chunkSize +
                " - " +
                state.overlap +
                " = " +
                stepVal +
                " <= 0. En Python, range(0, len(text), step) lève ValueError (si step=0) ou recule indéfiniment ! chunk_overlap_chars doit rester strictement inférieur à chunk_size_chars."
            )
          ])
        );
      }

      var stageBox = el("div", { className: "viz-stage" });
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 920 210",
        width: "920",
        height: "210",
        role: "img",
        "aria-label": "Diagramme interactif du pipeline RAG SC26 et des contrats Pydantic"
      });

      var defs = svgEl("defs");
      var marker = svgEl("marker", {
        id: "c01-arrow",
        viewBox: "0 0 10 10",
        refX: "8",
        refY: "5",
        markerWidth: "6",
        markerHeight: "6",
        orient: "auto-start-reverse"
      });
      marker.appendChild(svgEl("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: "#64748b" }));
      defs.appendChild(marker);
      svg.appendChild(defs);

      var boxW = 156;
      var boxH = 110;
      var gap = 25;
      var startX = 20;
      var boxY = 48;

      var edgeLabels = ["load_pdfs()", "chunk_pages()", "retrieve(k=" + state.topK + ")", "generate(T=" + state.temperature.toFixed(1) + ")"];

      for (var i = 0; i < STAGES.length; i += 1) {
        (function (st, idx) {
          var x = startX + idx * (boxW + gap);
          var isSel = state.selectedStageId === st.id;
          var impacted =
            (st.id === "Chunk" && (state.chunkSize !== 2400 || state.overlap !== 360 || !invariantOk)) ||
            (st.id === "RetrievedChunk" && state.topK !== 5) ||
            (st.id === "GenerationTrace" && Math.abs(state.temperature - 0.1) > 0.01);

          if (idx < STAGES.length - 1) {
            var x1 = x + boxW + 2;
            var x2 = x + boxW + gap - 4;
            var midY = boxY + boxH / 2;
            svg.appendChild(
              svgEl("line", {
                x1: String(x1),
                y1: String(midY),
                x2: String(x2),
                y2: String(midY),
                stroke: "#64748b",
                "stroke-width": "2",
                "marker-end": "url(#c01-arrow)"
              })
            );
            var lbl = svgEl("text", {
              x: String((x1 + x2) / 2),
              y: String(boxY - 12),
              "text-anchor": "middle",
              fill: "#9fb0cc",
              "font-size": "10",
              "font-family": "ui-monospace, monospace"
            });
            lbl.textContent = edgeLabels[idx];
            svg.appendChild(lbl);
          }

          var g = svgEl("g", {
            style: { cursor: "pointer" },
            tabindex: "0",
            role: "button",
            "aria-label": "Inspecter " + st.id,
            onClick: function () {
              state.selectedStageId = st.id;
              renderOutput();
            },
            onKeydown: function (ev) {
              if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                state.selectedStageId = st.id;
                renderOutput();
              }
            }
          });

          g.appendChild(
            svgEl("rect", {
              x: String(x),
              y: String(boxY),
              width: String(boxW),
              height: String(boxH),
              rx: "10",
              fill: isSel ? "#1b2a46" : "#111827",
              stroke: !invariantOk && st.id === "Chunk" ? "#f87171" : isSel ? "#38bdf8" : impacted ? "#fbbf24" : st.color,
              "stroke-width": isSel ? "3" : impacted ? "2.5" : "1.5"
            })
          );

          g.appendChild(
            svgEl("rect", {
              x: String(x),
              y: String(boxY),
              width: String(boxW),
              height: "24",
              rx: "10",
              fill: !invariantOk && st.id === "Chunk" ? "#f87171" : st.color,
              opacity: "0.22"
            })
          );

          var tTitle = svgEl("text", {
            x: String(x + boxW / 2),
            y: String(boxY + 17),
            "text-anchor": "middle",
            fill: "#f1f5f9",
            "font-size": "12.5",
            "font-weight": "700",
            "font-family": "ui-monospace, monospace"
          });
          tTitle.textContent = st.id;
          g.appendChild(tTitle);

          var tSub = svgEl("text", {
            x: String(x + boxW / 2),
            y: String(boxY + 48),
            "text-anchor": "middle",
            fill: "#cbd5e1",
            "font-size": "11"
          });
          tSub.textContent = st.sub;
          g.appendChild(tSub);

          var dynamicVal = "";
          if (st.id === "PDF") dynamicVal = "4 PDFs · 176 p.";
          else if (st.id === "DocumentPage") dynamicVal = "176 DocumentPages";
          else if (st.id === "Chunk") {
            dynamicVal = invariantOk ? exactChunks + " Chunks (pas=" + stepVal + ")" : "ERREUR step=" + stepVal;
          } else if (st.id === "RetrievedChunk") {
            dynamicVal = state.topK + " chunks (~" + Math.round((state.topK * state.chunkSize) / 4) + " tok.)";
          } else {
            dynamicVal = "T=" + state.temperature.toFixed(1) + " · JSON trace";
          }

          var tDyn = svgEl("text", {
            x: String(x + boxW / 2),
            y: String(boxY + 73),
            "text-anchor": "middle",
            fill: !invariantOk && st.id === "Chunk" ? "#f87171" : impacted ? "#fbbf24" : "#38bdf8",
            "font-size": "11",
            "font-weight": "700",
            "font-family": "ui-monospace, monospace"
          });
          tDyn.textContent = dynamicVal;
          g.appendChild(tDyn);

          var tMod = svgEl("text", {
            x: String(x + boxW / 2),
            y: String(boxY + 96),
            "text-anchor": "middle",
            fill: "#9fb0cc",
            "font-size": "10"
          });
          tMod.textContent = st.module;
          g.appendChild(tMod);

          svg.appendChild(g);
        })(STAGES[i], i);
      }

      var hintTxt = svgEl("text", {
        x: "460",
        y: "190",
        "text-anchor": "middle",
        fill: "#9fb0cc",
        "font-size": "11.5"
      });
      hintTxt.textContent = "Clique sur une brique ci-dessus pour inspecter ses champs Pydantic exacts (src/rag_sc26/models.py).";
      svg.appendChild(hintTxt);

      stageBox.appendChild(svg);
      outputWrap.appendChild(stageBox);

      outputWrap.appendChild(
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Pas de découpe (step)", invariantOk ? stepVal + " car." : "Invalide (" + stepVal + ")"),
          makeStat(
            el,
            "Chunks produits (176 pages SC26)",
            invariantOk ? exactChunks + " chunks (270 en v0)" : "Bloqué"
          ),
          makeStat(el, "Contexte injecté (top_k)", state.topK + " chunks (~" + Math.round((state.topK * state.chunkSize) / 4) + " tokens)"),
          makeStat(el, "Régime température", state.temperature <= 0.2 ? "Factuel / stable (" + state.temperature.toFixed(1) + ")" : "Plus créatif / variable (" + state.temperature.toFixed(1) + ")")
        ])
      );

      var selected = STAGES[0];
      for (var s = 0; s < STAGES.length; s += 1) {
        if (STAGES[s].id === state.selectedStageId) {
          selected = STAGES[s];
          break;
        }
      }

      var inspector = el("div", { className: "viz-stage" }, [
        el("div", { className: "badge-row", style: { marginBottom: "0.55rem" } }, [
          el("span", { className: "viz-badge viz-badge--info" }, "Contrat inspecté : " + selected.id),
          el("span", { className: "viz-badge" }, selected.module)
        ]),
        el("p", { className: "muted", style: { margin: "0 0 0.65rem", fontSize: "0.86rem" } }, selected.note)
      ]);

      var tbl = el("table", { className: "viz-table" }, [
        el("thead", null, [
          el("tr", null, [el("th", null, "Champ"), el("th", null, "Type Pydantic / Unité"), el("th", null, "Exemple réel SC26")])
        ]),
        el(
          "tbody",
          null,
          selected.fields.map(function (f) {
            return el("tr", null, [
              el("td", null, el("span", { className: "code-chip" }, f.name)),
              el("td", null, f.type),
              el("td", null, f.sample)
            ]);
          })
        )
      ]);
      inspector.appendChild(tbl);
      outputWrap.appendChild(inspector);

      outputWrap.appendChild(
        makeLegend(el, [
          { color: "#38bdf8", label: "Brique sélectionnée (cliquer pour inspecter)" },
          { color: "#fbbf24", label: "Paramètre modifié vs baseline v0" },
          { color: "#f87171", label: "Invariant Settings violé (overlap >= chunk_size)" },
          { color: "#34d399", label: "Flux Retrieval → Génération" }
        ])
      );
    }

    function resetState() {
      state.selectedStageId = "Chunk";
      state.chunkSize = 2400;
      state.overlap = 360;
      state.topK = 5;
      state.temperature = 0.1;
      syncControls();
      renderOutput();
    }

    syncControls();
    renderOutput();
    return { reset: resetState };
  }

  // ==========================================================================
  // VIZ-C02 : Alignement des pages imprimées, pages vides & multi-colonnes
  // ==========================================================================
  function mountVizC02(containerEl, helpers) {
    var el = helpers.el;
    var clear = helpers.clear;

    var PDF_CASES = {
      hpc_workspace: {
        label: "DOCUMENTATION-HPC-WORKSPACE.pdf (59 phys. → pages 0..58, offset = -1)",
        expectedOffset: -1,
        pages: [
          {
            phys: 1,
            head: ["ÉQUIPE SEGFAULT · CLUSTER DE COMPÉTITION PANTHEON", "HPC Workspace"],
            foot: ["Rôle Ansible prévu, non déployé.", "Exemples de sortie reconstitués."],
            note: "Page de couverture sans compteur X / N. Avec offset = -1, elle reçoit page = 0."
          },
          {
            phys: 2,
            head: ["Avant-propos", "3"],
            foot: ["segFAUlt · novembre 2026", "1 / 58"],
            note: "Compteur détecté : printed=1, total=58, physical=2 → vote offset = 1 - 2 = -1."
          },
          {
            phys: 3,
            head: ["34. Libération par erreur à 23 h", "35"],
            foot: ["segFAUlt · novembre 2026", "2 / 58"],
            note: "Compteur détecté : printed=2, total=58, physical=3 → vote offset = 2 - 3 = -1."
          },
          {
            phys: 59,
            head: ["Règles : compte personnel, jamais root · tout se gère sur tritium", "/projects · prolonger une fois · libérer après fin jobs"],
            foot: ["segFAUlt · novembre 2026", "58 / 58"],
            note: "Dernière page : printed=58, total=58, physical=59 → page alignée = 59 + (-1) = 58."
          }
        ]
      },
      clustercockpit: {
        label: "DOCUMENTATION-CLUSTERCOCKPIT.pdf (71 phys. → pages 1..71, offset = 0)",
        expectedOffset: 0,
        pages: [
          {
            phys: 1,
            head: ["PANTHEON HPC · SC26", "ClusterCockpit, comptabilité"],
            foot: ["Le contrat est aujourd'hui en mode", "démo ( cc_cluster_ready: false )."],
            note: "Page de titre sans compteur X / N. Comme offset majoritaire = 0, elle garde page = 1."
          },
          {
            phys: 2,
            head: ["2 / 71", "ClusterCockpit · Pantheon — documentation détaillée"],
            foot: ["violet pour les utilisateurs et le serveur MCP", "rouge pour un refus ou un danger."],
            note: "Compteur en en-tête : printed=2, total=71, physical=2 → vote offset = 2 - 2 = 0."
          },
          {
            phys: 3,
            head: ["3 / 71", "ClusterCockpit · Pantheon — documentation détaillée"],
            foot: ["8.3 Récupération du JWT", "38"],
            note: "Compteur en en-tête : printed=3, total=71, physical=3 → vote offset = 0."
          },
          {
            phys: 71,
            head: ["71 / 71", "ClusterCockpit · Pantheon — documentation détaillée"],
            foot: ["Journal d'écriture anticipée qui persiste le metric-store", "(§2.4)."],
            note: "Dernière page : printed=71, physical=71 → page = 71."
          }
        ]
      },
      empty_skip: {
        label: "demo.pdf (test_baseline.py — page 2 vide ignorée)",
        expectedOffset: 0,
        pages: [
          {
            phys: 1,
            head: ["Page 1 contenu SC26"],
            foot: [],
            note: "Non vide → DocumentPage(source='demo.pdf', page=1)."
          },
          {
            phys: 2,
            head: [],
            foot: [],
            isEmpty: true,
            note: "text.strip() == '' → ignorée par `if text:` dans load_pdfs() ! Ne crée aucun DocumentPage."
          },
          {
            phys: 3,
            head: ["Page 3 autre contenu"],
            foot: [],
            note: "Non vide → DocumentPage(source='demo.pdf', page=3) (le numéro 3 est conservé, pas renuméroté 2)."
          }
        ]
      }
    };

    var PAGE_COUNTER_RE = /^(?:page\s+)?(\d+)\s*\/\s*(\d+)$/i;

    var state = {
      pdfKey: "hpc_workspace",
      stepIdx: 1,
      showMultiColDemo: true
    };

    var shell = el("div", { className: "viz-shell" });
    containerEl.appendChild(shell);

    var pdfSelect = el(
      "select",
      {
        id: "c02-pdf-select",
        className: "viz-select",
        onChange: function (ev) {
          state.pdfKey = ev.target.value;
          state.stepIdx = 0;
          syncControls();
          renderOutput();
        }
      },
      Object.keys(PDF_CASES).map(function (k) {
        return el("option", { value: k, selected: state.pdfKey === k }, PDF_CASES[k].label);
      })
    );

    var prevBtn = el(
      "button",
      {
        type: "button",
        className: "viz-btn viz-btn-secondary",
        onClick: function () {
          if (state.stepIdx > 0) {
            state.stepIdx -= 1;
            syncControls();
            renderOutput();
          }
        }
      },
      "← Page préc."
    );

    var nextBtn = el(
      "button",
      {
        type: "button",
        className: "viz-btn viz-btn-primary",
        onClick: function () {
          var pdfData = PDF_CASES[state.pdfKey];
          if (state.stepIdx < pdfData.pages.length - 1) {
            state.stepIdx += 1;
            syncControls();
            renderOutput();
          }
        }
      },
      "Page suiv. →"
    );

    var multiColBtn = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.showMultiColDemo = !state.showMultiColDemo;
          syncControls();
          renderOutput();
        }
      },
      ""
    );

    shell.appendChild(
      el("div", { className: "viz-controls" }, [
        el("div", { className: "viz-control-group", style: { minWidth: "280px" } }, [
          el("label", { for: "c02-pdf-select" }, "Document PDF inspecté"),
          pdfSelect
        ]),
        el("div", { className: "viz-control-group" }, [
          el("label", null, "Pas-à-pas physique"),
          el("div", { className: "badge-row" }, [prevBtn, nextBtn])
        ]),
        multiColBtn
      ])
    );

    var outputWrap = el("div", { className: "viz-shell" });
    shell.appendChild(outputWrap);

    function syncControls() {
      var pdfData = PDF_CASES[state.pdfKey];
      if (state.stepIdx >= pdfData.pages.length) {
        state.stepIdx = pdfData.pages.length - 1;
      }
      pdfSelect.value = state.pdfKey;
      prevBtn.disabled = state.stepIdx <= 0;
      nextBtn.disabled = state.stepIdx >= pdfData.pages.length - 1;
      multiColBtn.className = "viz-btn" + (state.showMultiColDemo ? " is-active" : "");
      multiColBtn.textContent = state.showMultiColDemo ? "Masquer aperçu multi-colonnes" : "Voir piège multi-colonnes PyMuPDF";
    }

    function renderOutput() {
      clear(outputWrap);
      var pdfData = PDF_CASES[state.pdfKey];
      var curPage = pdfData.pages[state.stepIdx];

      var linesToScan = curPage.head.concat(curPage.foot);
      var matched = null;
      for (var i = 0; i < linesToScan.length; i += 1) {
        var m = PAGE_COUNTER_RE.exec(linesToScan[i].trim());
        if (m) {
          matched = {
            raw: linesToScan[i],
            printed: parseInt(m[1], 10),
            total: parseInt(m[2], 10),
            vote: parseInt(m[1], 10) - curPage.phys
          };
          break;
        }
      }

      var alignedPage = curPage.isEmpty ? "IGNORÉE (vide)" : String(curPage.phys + pdfData.expectedOffset);

      outputWrap.appendChild(
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Index PDF physique (1-indexé)", "phys = " + curPage.phys),
          makeStat(el, "Regex _PAGE_COUNTER_RE", matched ? matched.raw + " → vote " + matched.vote : "Aucun compteur"),
          makeStat(el, "Offset majoritaire détecté", String(pdfData.expectedOffset)),
          makeStat(el, "DocumentPage.page final", alignedPage)
        ])
      );

      var split = el("div", { className: "viz-split" });

      var leftPane = el("div", { className: "viz-stage" }, [
        el("div", { style: { fontWeight: "700", marginBottom: "0.5rem" } }, "Aperçu des pages échantillonnées"),
        el(
          "div",
          { className: "badge-row", style: { marginBottom: "0.7rem" } },
          pdfData.pages.map(function (pg, idx) {
            return el(
              "button",
              {
                type: "button",
                className: "viz-btn" + (idx === state.stepIdx ? " is-active" : ""),
                onClick: function () {
                  state.stepIdx = idx;
                  syncControls();
                  renderOutput();
                }
              },
              "phys " + pg.phys + (pg.isEmpty ? " (vide)" : " → p." + (pg.phys + pdfData.expectedOffset))
            );
          })
        ),
        el("div", { className: "viz-code" }, [
          el("div", { style: { color: "#9fb0cc", marginBottom: "0.35rem" } }, "# Lignes inspectées (lines[:3] + lines[-3:]) :"),
          el(
            "div",
            null,
            curPage.isEmpty
              ? "(page blanche : get_text('text').strip() == '')"
              : linesToScan
                  .map(function (ln) {
                    var isMatch = matched && ln === matched.raw;
                    return (isMatch ? "[MATCH _PAGE_COUNTER_RE] " : "  ") + ln;
                  })
                  .join("\n")
          )
        ])
      ]);

      var rightPane = el("div", { className: "viz-stage" }, [
        el("div", { style: { fontWeight: "700", marginBottom: "0.5rem" } }, "Décision de detect_printed_page_offset() & load_pdfs()"),
        el("p", { style: { margin: "0 0 0.6rem", fontSize: "0.88rem" } }, curPage.note),
        el("div", { className: "viz-code" },
          "if len(offsets) < 2:\n" +
            "    return 0\n" +
            "most_common_offset, count = Counter(offsets).most_common(1)[0]\n" +
            "return most_common_offset if count * 2 >= len(offsets) else 0\n\n" +
            "# Résultat pour cette page :\n" +
            (curPage.isEmpty
              ? "if text:  # False -> page ignorée"
              : "DocumentPage(source=..., page=" + (curPage.phys + pdfData.expectedOffset) + ", text=...)")
        )
      ]);

      split.appendChild(leftPane);
      split.appendChild(rightPane);
      outputWrap.appendChild(split);

      if (state.showMultiColDemo) {
        outputWrap.appendChild(
          el("div", { className: "viz-stage" }, [
            el("div", { className: "badge-row", style: { marginBottom: "0.5rem" } }, [
              el("span", { className: "viz-badge viz-badge--warn" }, "Limite connue PyMuPDF (v0)"),
              el("span", { className: "viz-badge" }, "SCC26_Final_Hardware_Architecture__Edit_.pdf · p. 1")
            ]),
            el(
              "p",
              { className: "muted", style: { margin: "0 0 0.6rem", fontSize: "0.85rem" } },
              "Sur ce PDF IEEE à 2 colonnes, PyMuPDF get_text('text') intercale la note de bas de page des auteurs au milieu d'une phrase sur la puissance électrique :"
            ),
            el("div", { className: "viz-split" }, [
              el("div", null, [
                el("strong", { style: { fontSize: "0.82rem", color: "#f87171" } }, "Flux brut PyMuPDF (désordonné) :"),
                el(
                  "div",
                  { className: "viz-code", style: { marginTop: "0.35rem", borderColor: "rgba(248,113,113,0.45)" } },
                  "...with an approximate power draw of 300–400 W, resulting in an\n" +
                    "[NOTE BAS DE PAGE INTERCALÉE] All authors are with the Department of Computer Science, Friedrich-Alexander Universität Erlangen-Nürnberg, Germany\n" +
                    "J. Laukemann is with NHR@FAU...\n" +
                    "overall power draw of 5.5–7.5 kW excluding fans and switch..."
                )
              ]),
              el("div", null, [
                el("strong", { style: { fontSize: "0.82rem", color: "#34d399" } }, "Ordre de lecture logique visé (feuille de route #132 Docling) :"),
                el(
                  "div",
                  { className: "viz-code", style: { marginTop: "0.35rem", borderColor: "rgba(52,211,153,0.45)" } },
                  "...with an approximate power draw of 300–400 W, resulting in an overall power draw of 5.5–7.5 kW excluding fans and switch...\n\n" +
                    "[Note de bas de page séparée] All authors are with the Department of Computer Science, Friedrich-Alexander Universität Erlangen-Nürnberg, Germany..."
                )
              ])
            ])
          ])
        );
      }

      outputWrap.appendChild(
        makeLegend(el, [
          { color: "#38bdf8", label: "Compteur X / N détecté par _PAGE_COUNTER_RE" },
          { color: "#fbbf24", label: "Décalage (offset = printed - physical)" },
          { color: "#f87171", label: "Page vide ignorée ou ordre multi-colonne cassé par PyMuPDF" },
          { color: "#34d399", label: "Ordre logique / alignement validé" }
        ])
      );
    }

    function resetState() {
      state.pdfKey = "hpc_workspace";
      state.stepIdx = 1;
      state.showMultiColDemo = true;
      syncControls();
      renderOutput();
    }

    syncControls();
    renderOutput();
    return { reset: resetState };
  }

  // ==========================================================================
  // VIZ-C03 : Labo Fenêtre Glissante & Overlap (chunk_pages)
  // ==========================================================================
  function mountVizC03(containerEl, helpers) {
    var el = helpers.el;
    var svgEl = helpers.svgEl;
    var clear = helpers.clear;

    var TEXT = SCC26_PAGE1_EXCERPT;
    var TARGET_START = TEXT.indexOf("However,");
    var TARGET_END = TEXT.indexOf("300–400 W,") + "300–400 W,".length;
    var TARGET_SENTENCE = TEXT.slice(TARGET_START, TARGET_END);

    var state = {
      chunkSize: 2400,
      overlap: 360,
      selectedChunkIdx: 1
    };

    var shell = el("div", { className: "viz-shell" });
    containerEl.appendChild(shell);

    var lblSize = el("label", { for: "c03-size" });
    var sliderSize = el("input", {
      id: "c03-size",
      type: "range",
      className: "viz-slider",
      min: "400",
      max: "3000",
      step: "40",
      value: String(state.chunkSize),
      onInput: function (ev) {
        state.chunkSize = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var lblOverlap = el("label", { for: "c03-overlap" });
    var sliderOverlap = el("input", {
      id: "c03-overlap",
      type: "range",
      className: "viz-slider",
      min: "0",
      max: "600",
      step: "20",
      value: String(state.overlap),
      onInput: function (ev) {
        state.overlap = Math.min(Number(ev.target.value), state.chunkSize - 40);
        syncControls();
        renderOutput();
      }
    });

    shell.appendChild(
      el("div", { className: "viz-controls" }, [
        el("div", { className: "viz-control-group", style: { minWidth: "200px" } }, [lblSize, sliderSize]),
        el("div", { className: "viz-control-group", style: { minWidth: "200px" } }, [lblOverlap, sliderOverlap]),
        el("div", { className: "badge-row" }, [
          el(
            "button",
            {
              type: "button",
              className: "viz-btn viz-btn-primary",
              onClick: function () {
                state.chunkSize = 2400;
                state.overlap = 360;
                syncControls();
                renderOutput();
              }
            },
            "Baseline v0 (2400 / 360)"
          ),
          el(
            "button",
            {
              type: "button",
              className: "viz-btn viz-btn-secondary",
              onClick: function () {
                state.chunkSize = 2400;
                state.overlap = 0;
                syncControls();
                renderOutput();
              }
            },
            "Sans overlap (2400 / 0)"
          ),
          el(
            "button",
            {
              type: "button",
              className: "viz-btn viz-btn-secondary",
              onClick: function () {
                state.chunkSize = 800;
                state.overlap = 120;
                syncControls();
                renderOutput();
              }
            },
            "Fin (800 / 120)"
          )
        ])
      ])
    );

    var outputWrap = el("div", { className: "viz-shell" });
    shell.appendChild(outputWrap);

    function syncControls() {
      var maxAllowedOverlap = Math.min(600, state.chunkSize - 40);
      if (state.overlap > maxAllowedOverlap) {
        state.overlap = maxAllowedOverlap;
      }
      lblSize.textContent = "chunk_size = " + state.chunkSize + " car.";
      sliderSize.value = String(state.chunkSize);
      lblOverlap.textContent = "overlap = " + state.overlap + " car. (max " + maxAllowedOverlap + ")";
      sliderOverlap.value = String(state.overlap);
    }

    function computeChunks(chunkSize, overlap) {
      var safeOverlap = Math.min(overlap, chunkSize - 40);
      var step = chunkSize - safeOverlap;
      var chunks = [];
      for (var idx = 0; idx < TEXT.length; idx += step) {
        var rawEnd = Math.min(TEXT.length, idx + chunkSize);
        var slice = TEXT.slice(idx, rawEnd).trim();
        var hitTailGuard = idx + chunkSize >= TEXT.length;
        if (slice.length > 0) {
          chunks.push({
            index: chunks.length,
            chunkId: "SCC26_Final_Hardware_Architecture__Edit_.pdf::p1::c" + Math.floor(idx / step),
            start: idx,
            end: rawEnd,
            text: slice,
            hitTailGuard: hitTailGuard,
            containsFullTarget: idx <= TARGET_START && rawEnd >= TARGET_END
          });
        }
        if (hitTailGuard) break;
      }
      return { chunks: chunks, step: step, safeOverlap: safeOverlap };
    }

    function renderOutput() {
      clear(outputWrap);

      var res = computeChunks(state.chunkSize, state.overlap);
      var chunks = res.chunks;
      if (state.selectedChunkIdx >= chunks.length) {
        state.selectedChunkIdx = Math.max(0, chunks.length - 1);
      }

      var rescued = false;
      for (var r = 0; r < chunks.length; r += 1) {
        if (chunks[r].containsFullTarget) rescued = true;
      }

      outputWrap.appendChild(
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Pas (step = size - overlap)", res.step + " car."),
          makeStat(el, "Chunks produits", String(chunks.length)),
          makeStat(el, "Ratio d'overlap", ((state.overlap / state.chunkSize) * 100).toFixed(1) + " %"),
          makeStat(
            el,
            "Phrase cible [" + TARGET_START + ".." + TARGET_END + "]",
            rescued ? "SAUVÉE (intacte dans 1 chunk)" : "COUPÉE sur une frontière !"
          )
        ])
      );

      var stageBox = el("div", { className: "viz-stage" });
      var rowH = 22;
      var visibleRows = Math.min(chunks.length, 10);
      var svgH = 68 + visibleRows * rowH + 24;
      var svg = svgEl("svg", {
        className: "viz-svg",
        viewBox: "0 0 900 " + svgH,
        width: "900",
        height: String(svgH),
        role: "img",
        "aria-label": "Découpage en fenêtres glissantes sur SCC26 p.1 (4950 caractères)"
      });

      var padL = 62;
      var padR = 24;
      var plotW = 900 - padL - padR;
      var scaleX = function (pos) {
        return padL + (pos / TEXT.length) * plotW;
      };

      var tx1 = scaleX(TARGET_START);
      var tx2 = scaleX(TARGET_END);
      svg.appendChild(
        svgEl("rect", {
          x: String(tx1),
          y: "24",
          width: String(Math.max(4, tx2 - tx1)),
          height: String(svgH - 46),
          fill: rescued ? "rgba(52, 211, 153, 0.16)" : "rgba(248, 113, 113, 0.18)",
          stroke: rescued ? "#34d399" : "#f87171",
          "stroke-dasharray": "4 3",
          "stroke-width": "1.5"
        })
      );

      var targetLbl = svgEl("text", {
        x: String((tx1 + tx2) / 2),
        y: "16",
        "text-anchor": "middle",
        fill: rescued ? "#34d399" : "#f87171",
        "font-size": "11",
        "font-weight": "700"
      });
      targetLbl.textContent = "Phrase cible (" + TARGET_START + "–" + TARGET_END + ")";
      svg.appendChild(targetLbl);

      for (var tk = 0; tk <= TEXT.length; tk += 1000) {
        var ax = scaleX(tk);
        svg.appendChild(
          svgEl("line", {
            x1: String(ax),
            y1: "28",
            x2: String(ax),
            y2: String(svgH - 22),
            stroke: "#1f2940",
            "stroke-width": "1"
          })
        );
        var tickTxt = svgEl("text", {
          x: String(ax),
          y: String(svgH - 6),
          "text-anchor": "middle",
          fill: "#7b8dab",
          "font-size": "10",
          "font-family": "ui-monospace, monospace"
        });
        tickTxt.textContent = String(tk);
        svg.appendChild(tickTxt);
      }

      for (var c = 0; c < visibleRows; c += 1) {
        (function (ch, idx) {
          var y = 34 + idx * rowH;
          var x1 = scaleX(ch.start);
          var x2 = scaleX(ch.end);
          var isSel = state.selectedChunkIdx === idx;

          var g = svgEl("g", {
            style: { cursor: "pointer" },
            onClick: function () {
              state.selectedChunkIdx = idx;
              renderOutput();
            }
          });

          var lbl = svgEl("text", {
            x: "10",
            y: String(y + 13),
            fill: isSel ? "#38bdf8" : "#cbd5e1",
            "font-size": "11",
            "font-weight": isSel ? "700" : "400",
            "font-family": "ui-monospace, monospace"
          });
          lbl.textContent = "c" + ch.index;
          g.appendChild(lbl);

          g.appendChild(
            svgEl("rect", {
              x: String(x1),
              y: String(y + 2),
              width: String(Math.max(4, x2 - x1)),
              height: "15",
              rx: "3",
              fill: ch.containsFullTarget ? "#34d399" : "#38bdf8",
              opacity: isSel ? "0.88" : "0.52",
              stroke: isSel ? "#f1f5f9" : "none",
              "stroke-width": isSel ? "1.5" : "0"
            })
          );

          if (idx > 0 && state.overlap > 0) {
            var prevEnd = chunks[idx - 1].end;
            if (ch.start < prevEnd) {
              var ox1 = scaleX(ch.start);
              var ox2 = scaleX(Math.min(prevEnd, ch.end));
              g.appendChild(
                svgEl("rect", {
                  x: String(ox1),
                  y: String(y + 2),
                  width: String(Math.max(2, ox2 - ox1)),
                  height: "15",
                  rx: "2",
                  fill: "#fbbf24",
                  opacity: "0.7"
                })
              );
            }
          }

          var spanTxt = svgEl("text", {
            x: String(x1 + 5),
            y: String(y + 13),
            fill: "#060a14",
            "font-size": "9.5",
            "font-weight": "700",
            "font-family": "ui-monospace, monospace"
          });
          spanTxt.textContent = "[" + ch.start + ".." + ch.end + "]" + (ch.hitTailGuard ? " (tail guard)" : "");
          if (x2 - x1 > 105) {
            g.appendChild(spanTxt);
          }

          svg.appendChild(g);
        })(chunks[c], c);
      }

      if (chunks.length > visibleRows) {
        var moreTxt = svgEl("text", {
          x: String(padL),
          y: String(svgH - 24),
          fill: "#9fb0cc",
          "font-size": "10.5"
        });
        moreTxt.textContent = "... +" + (chunks.length - visibleRows) + " chunks suivants (total " + chunks.length + ")";
        svg.appendChild(moreTxt);
      }

      stageBox.appendChild(svg);
      outputWrap.appendChild(stageBox);

      var selChunk = chunks[state.selectedChunkIdx] || chunks[0];
      var inspector = el("div", { className: "viz-stage" });
      inspector.appendChild(
        el("div", { className: "badge-row", style: { marginBottom: "0.55rem" } }, [
          el("span", { className: "viz-badge viz-badge--info" }, selChunk.chunkId),
          el("span", { className: "viz-badge" }, "span [" + selChunk.start + ".." + selChunk.end + "] (" + selChunk.text.length + " car.)"),
          selChunk.hitTailGuard ? el("span", { className: "viz-badge viz-badge--warn" }, "Arrêt par garde-fou de queue") : null,
          selChunk.containsFullTarget ? el("span", { className: "viz-badge viz-badge--ok" }, "Contient la phrase cible entière") : null
        ])
      );

      inspector.appendChild(
        el(
          "p",
          { className: "muted", style: { margin: "0 0 0.55rem", fontSize: "0.85rem" } },
          "Phrase cible surveillée (indice " + TARGET_START + ".." + TARGET_END + ") : « " + TARGET_SENTENCE.replace(/\n/g, " ") + " »"
        )
      );

      var prevOverlapLen = selChunk.index > 0 ? Math.max(0, chunks[selChunk.index - 1].end - selChunk.start) : 0;
      var codeEl = el("div", { className: "viz-code", style: { maxHeight: "170px", overflowY: "auto" } });
      if (prevOverlapLen > 0 && prevOverlapLen < selChunk.text.length) {
        codeEl.appendChild(
          el(
            "span",
            { style: { backgroundColor: "rgba(251, 191, 36, 0.25)", color: "#fde68a", borderRadius: "3px" } },
            "[OVERLAP " + prevOverlapLen + " car.] " + selChunk.text.slice(0, prevOverlapLen)
          )
        );
        codeEl.appendChild(el("span", null, selChunk.text.slice(prevOverlapLen)));
      } else {
        codeEl.textContent = selChunk.text;
      }
      inspector.appendChild(codeEl);
      outputWrap.appendChild(inspector);

      outputWrap.appendChild(
        makeLegend(el, [
          { color: "#38bdf8", label: "Fenêtre de chunk standard" },
          { color: "#fbbf24", label: "Zone de recouvrement (overlap) répétée entre c(i-1) et c(i)" },
          { color: "#34d399", label: "Chunk / zone qui préserve la phrase cible complète" },
          { color: "#f87171", label: "Zone cible fragmentée entre deux chunks" }
        ])
      );
    }

    function resetState() {
      state.chunkSize = 2400;
      state.overlap = 360;
      state.selectedChunkIdx = 1;
      syncControls();
      renderOutput();
    }

    syncControls();
    renderOutput();
    return { reset: resetState };
  }

  // ==========================================================================
  // VIZ-C04 : Cosinus, Anisotropie 3072-D, Asymétrie Query/Doc & PCA 3D->2D
  // ==========================================================================
  function mountVizC04(containerEl, helpers) {
    var el = helpers.el;
    var clear = helpers.clear;

    var state = {
      angleDeg: 41,
      regime: "anisotropic", // "anisotropic" | "isotropic"
      taskMode: "asymmetric" // "asymmetric" | "symmetric"
    };

    var shell = el("div", { className: "viz-shell" });
    containerEl.appendChild(shell);

    var lblAngle = el("label", { for: "c04-angle" });
    var sliderAngle = el("input", {
      id: "c04-angle",
      type: "range",
      className: "viz-slider",
      min: "0",
      max: "180",
      step: "1",
      value: String(state.angleDeg),
      onInput: function (ev) {
        state.angleDeg = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var btnAniso = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.regime = "anisotropic";
          syncControls();
          renderOutput();
        }
      },
      "Anisotropie 3072-D (0.55–0.65)"
    );

    var btnIso = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.regime = "isotropic";
          syncControls();
          renderOutput();
        }
      },
      "Isotrope (0.0)"
    );

    var btnAsym = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.taskMode = "asymmetric";
          syncControls();
          renderOutput();
        }
      },
      "RETRIEVAL_QUERY ↔ DOCUMENT"
    );

    var btnSym = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.taskMode = "symmetric";
          syncControls();
          renderOutput();
        }
      },
      "DOCUMENT ↔ DOCUMENT"
    );

    shell.appendChild(
      el("div", { className: "viz-controls" }, [
        el("div", { className: "viz-control-group", style: { minWidth: "200px" } }, [lblAngle, sliderAngle]),
        el("div", { className: "viz-control-group" }, [
          el("label", null, "Géométrie de l'espace"),
          el("div", { className: "badge-row" }, [btnAniso, btnIso])
        ]),
        el("div", { className: "viz-control-group" }, [
          el("label", null, "Asymétrie task_type"),
          el("div", { className: "badge-row" }, [btnAsym, btnSym])
        ]),
        el("div", { className: "badge-row" }, [
          el(
            "button",
            {
              type: "button",
              className: "viz-btn viz-btn-secondary",
              onClick: function () {
                state.angleDeg = 17;
                state.regime = "anisotropic";
                syncControls();
                renderOutput();
              }
            },
            "Paire proche SC26 (0.956)"
          ),
          el(
            "button",
            {
              type: "button",
              className: "viz-btn viz-btn-secondary",
              onClick: function () {
                state.angleDeg = 41;
                state.regime = "anisotropic";
                syncControls();
                renderOutput();
              }
            },
            "Médiane SC26 (0.752)"
          ),
          el(
            "button",
            {
              type: "button",
              className: "viz-btn viz-btn-secondary",
              onClick: function () {
                state.angleDeg = 51;
                state.regime = "anisotropic";
                syncControls();
                renderOutput();
              }
            },
            "Paire lointaine SC26 (0.627)"
          )
        ])
      ])
    );

    var outputWrap = el("div", { className: "viz-shell" });
    shell.appendChild(outputWrap);

    var canvas = el("canvas", {
      className: "viz-canvas",
      width: "460",
      height: "310",
      style: { width: "100%", height: "310px" },
      "aria-label": "Cercle unité interactif illustrant l'angle theta et la similarité cosinus"
    });

    function syncControls() {
      var isAniso = state.regime === "anisotropic";
      lblAngle.textContent = "Angle θ = " + state.angleDeg + "°";
      sliderAngle.value = String(state.angleDeg);
      btnAniso.className = "viz-btn" + (isAniso ? " is-active" : "");
      btnIso.className = "viz-btn" + (!isAniso ? " is-active" : "");
      btnAsym.className = "viz-btn" + (state.taskMode === "asymmetric" ? " is-active" : "");
      btnSym.className = "viz-btn" + (state.taskMode === "symmetric" ? " is-active" : "");
    }

    function drawUnitCircle(cosVal, angleDeg, isAniso) {
      var ctx = canvas.getContext("2d");
      if (!ctx) return;
      var w = canvas.width;
      var h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      ctx.fillStyle = "#060a14";
      ctx.fillRect(0, 0, w, h);

      var cx = 170;
      var cy = 165;
      var r = 112;

      ctx.strokeStyle = "#1f2940";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(cx - r - 20, cy);
      ctx.lineTo(cx + r + 24, cy);
      ctx.moveTo(cx, cy - r - 20);
      ctx.lineTo(cx, cy + r + 20);
      ctx.stroke();

      ctx.strokeStyle = "#2e3c5c";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();

      if (isAniso) {
        ctx.fillStyle = "rgba(251, 191, 36, 0.12)";
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.arc(cx, cy, r, -Math.acos(0.6272), -Math.acos(0.9561), false);
        ctx.closePath();
        ctx.fill();
      }

      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + r, cy);
      ctx.stroke();

      ctx.fillStyle = "#38bdf8";
      ctx.beginPath();
      ctx.arc(cx + r, cy, 4.5, 0, Math.PI * 2);
      ctx.fill();

      var rad = (angleDeg * Math.PI) / 180;
      var bx = cx + r * Math.cos(rad);
      var by = cy - r * Math.sin(rad);

      var px = cx + r * cosVal;
      ctx.strokeStyle = "#34d399";
      ctx.setLineDash([4, 3]);
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.lineTo(px, cy);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.strokeStyle = "#34d399";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(cx, cy + 4);
      ctx.lineTo(px, cy + 4);
      ctx.stroke();

      ctx.strokeStyle = "#a78bfa";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(bx, by);
      ctx.stroke();

      ctx.fillStyle = "#a78bfa";
      ctx.beginPath();
      ctx.arc(bx, by, 4.5, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = "#fbbf24";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, 34, -rad, 0, false);
      ctx.stroke();

      ctx.font = "12px ui-monospace, monospace";
      ctx.fillStyle = "#38bdf8";
      ctx.fillText(state.taskMode === "asymmetric" ? "A (QUERY)" : "A (DOC)", cx + r - 38, cy + 18);
      ctx.fillStyle = "#a78bfa";
      ctx.fillText("B (DOC)", bx + 6, by - 6);
      ctx.fillStyle = "#fbbf24";
      ctx.fillText("θ=" + angleDeg + "°", cx + 40, cy - 12);
      ctx.fillStyle = "#34d399";
      ctx.fillText("cos(θ)=" + cosVal.toFixed(3), 18, 24);

      var sx = 335;
      var syTop = 44;
      var syBot = 266;
      var sh = syBot - syTop;
      ctx.fillStyle = "#111827";
      ctx.fillRect(sx, syTop, 96, sh);
      ctx.strokeStyle = "#2e3c5c";
      ctx.strokeRect(sx, syTop, 96, sh);

      ctx.font = "11px sans-serif";
      ctx.fillStyle = "#9fb0cc";
      ctx.fillText("Échelle SC26", sx + 12, syTop - 10);

      var marks = isAniso
        ? [
            { v: 0.9561, lbl: "max 0.96", c: "#34d399" },
            { v: 0.8186, lbl: "même PDF 0.82", c: "#38bdf8" },
            { v: 0.7351, lbl: "diff PDF 0.74", c: "#a78bfa" },
            { v: 0.6272, lbl: "min 0.63", c: "#f87171" },
            { v: 0.55, lbl: "bruit 0.55", c: "#fbbf24" }
          ]
        : [
            { v: 1.0, lbl: "identique 1.0", c: "#34d399" },
            { v: 0.5, lbl: "proche 0.5", c: "#38bdf8" },
            { v: 0.0, lbl: "ortho 0.0", c: "#9fb0cc" },
            { v: -0.5, lbl: "opposé -0.5", c: "#f87171" }
          ];

      for (var m = 0; m < marks.length; m += 1) {
        var normY = isAniso ? 1 - (marks[m].v - 0.4) / 0.6 : 1 - (marks[m].v + 1) / 2;
        var my = syTop + Math.max(0.03, Math.min(0.97, normY)) * sh;
        ctx.strokeStyle = marks[m].c;
        ctx.beginPath();
        ctx.moveTo(sx + 2, my);
        ctx.lineTo(sx + 16, my);
        ctx.stroke();
        ctx.fillStyle = marks[m].c;
        ctx.font = "10px ui-monospace, monospace";
        ctx.fillText(marks[m].lbl, sx + 18, my + 3);
      }

      var curNormY = isAniso ? 1 - (cosVal - 0.4) / 0.6 : 1 - (cosVal + 1) / 2;
      var curY = syTop + Math.max(0.02, Math.min(0.98, curNormY)) * sh;
      ctx.fillStyle = "#f1f5f9";
      ctx.fillRect(sx - 6, curY - 2, 14, 4);
    }

    function renderOutput() {
      clear(outputWrap);

      var cosVal = Math.cos((state.angleDeg * Math.PI) / 180);
      var distVal = 1.0 - cosVal;
      var isAniso = state.regime === "anisotropic";

      var interpretation = "";
      if (isAniso) {
        if (cosVal >= 0.82) interpretation = "Forte proximité (au-dessus moyenne même PDF 0.819)";
        else if (cosVal >= 0.74) interpretation = "Zone médiane SC26 (0.735–0.819)";
        else if (cosVal >= 0.55) interpretation = "Plancher anisotrope 3072-D (chunks peu liés !)";
        else interpretation = "Sous le plancher réel SC26 (min = 0.6272)";
      } else {
        interpretation = cosVal >= 0.7 ? "Très proche (espace isotrope)" : cosVal >= 0.2 ? "Proximité modérée" : "Orthogonal / opposé";
      }

      outputWrap.appendChild(
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Produit scalaire (a·b = cos θ)", cosVal.toFixed(4)),
          makeStat(el, "Distance ChromaDB (1 - cos θ)", distVal.toFixed(4)),
          makeStat(el, "Interprétation", interpretation),
          makeStat(
            el,
            "Asymétrie task_type",
            state.taskMode === "asymmetric" ? "Query court -> Doc long (retrieve.py)" : "Doc <-> Doc (explore_embeddings.py)"
          )
        ])
      );

      var split = el("div", { className: "viz-split" });
      var leftStage = el("div", { className: "viz-stage" });
      leftStage.appendChild(canvas);
      drawUnitCircle(cosVal, state.angleDeg, isAniso);

      var rightStage = el("div", { className: "viz-stage" }, [
        el("div", { style: { fontWeight: "700", marginBottom: "0.5rem" } }, "Fidélité de projection PCA 3D → 2D (explore_embeddings.py)"),
        el(
          "p",
          { className: "muted", style: { margin: "0 0 0.65rem", fontSize: "0.85rem" } },
          "Les 270 vecteurs gemini-embedding-001 vivent en 3 072 dimensions (norme = 1). Une carte PCA 2D ou 3D ne conserve qu'une fraction de la variance totale :"
        ),
        el("div", { className: "viz-readout-grid", style: { marginBottom: "0.75rem" } }, [
          makeStat(el, "PC1 (axe X)", "16.04 %"),
          makeStat(el, "PC2 (axe Y)", "10.95 %"),
          makeStat(el, "PC3 (axe Z)", "3.80 %"),
          makeStat(el, "Total 2D / Total 3D", "26.99 % / 30.79 %")
        ]),
        el("div", { className: "viz-code" },
          "# Statistiques réelles sc26_v0 (36 315 paires) :\n" +
            "min = 0.6272 | p10 = 0.7032 | median = 0.7524\n" +
            "mean(diff_pdf) = 0.7351 | mean(same_pdf) = 0.8186 | max = 0.9561\n\n" +
            "# Conséquence clé :\n" +
            "- 69.2 % de la variance est PERDUE en PCA 3D (73.0 % en 2D).\n" +
            "- Les distances exactes se calculent TOUJOURS en 3072-D.\n" +
            "- " +
            (state.taskMode === "asymmetric"
              ? "retrieve.py utilise RETRIEVAL_QUERY (vs RETRIEVAL_DOCUMENT à l'indexation) pour aligner question et réponse."
              : "Comparer deux chunks DOCUMENT vs DOCUMENT mesure la proximité thématique symétrique (explore_embeddings.py).")
        )
      ]);

      split.appendChild(leftStage);
      split.appendChild(rightStage);
      outputWrap.appendChild(split);

      outputWrap.appendChild(
        makeLegend(el, [
          { color: "#38bdf8", label: "Vecteur A normalisé (||A|| = 1)" },
          { color: "#a78bfa", label: "Vecteur B à l'angle θ" },
          { color: "#34d399", label: "Projection cos(θ) = produit scalaire a·b" },
          { color: "#fbbf24", label: "Cône d'anisotropie réel SC26 (0.63–0.96)" }
        ])
      );
    }

    function resetState() {
      state.angleDeg = 41;
      state.regime = "anisotropic";
      state.taskMode = "asymmetric";
      syncControls();
      renderOutput();
    }

    syncControls();
    renderOutput();
    return { reset: resetState };
  }

  // ==========================================================================
  // VIZ-C05 : ChromaDB Upsert, Stale Chunk Pruning & HNSW vs Scan O(N)
  // ==========================================================================
  function mountVizC05(containerEl, helpers) {
    var el = helpers.el;
    var clear = helpers.clear;

    var state = {
      step: 1, // 1 = initial, 2 = pdf modified, 3 = reindex comparison
      strategy: "upsert_prune", // "naive_add" | "upsert_prune"
      corpusN: 270,
      hnswEf: 50
    };

    var shell = el("div", { className: "viz-shell" });
    containerEl.appendChild(shell);

    var btnStep1 = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.step = 1;
          syncControls();
          renderOutput();
        }
      },
      "1. Index initial"
    );
    var btnStep2 = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.step = 2;
          syncControls();
          renderOutput();
        }
      },
      "2. PDF modifié"
    );
    var btnStep3 = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.step = 3;
          syncControls();
          renderOutput();
        }
      },
      "3. Ré-indexation"
    );

    var btnNaive = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.strategy = "naive_add";
          state.step = 3;
          syncControls();
          renderOutput();
        }
      },
      "add() naïf (chunks fantômes)"
    );
    var btnUpsert = el(
      "button",
      {
        type: "button",
        className: "viz-btn",
        onClick: function () {
          state.strategy = "upsert_prune";
          state.step = 3;
          syncControls();
          renderOutput();
        }
      },
      "index_chunks() : upsert + pruning"
    );

    var lblN = el("label", { for: "c05-n" });
    var sliderN = el("input", {
      id: "c05-n",
      type: "range",
      className: "viz-slider",
      min: "270",
      max: "200000",
      step: "1000",
      value: String(state.corpusN),
      onInput: function (ev) {
        state.corpusN = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    var lblEf = el("label", { for: "c05-ef" });
    var sliderEf = el("input", {
      id: "c05-ef",
      type: "range",
      className: "viz-slider",
      min: "10",
      max: "200",
      step: "10",
      value: String(state.hnswEf),
      onInput: function (ev) {
        state.hnswEf = Number(ev.target.value);
        syncControls();
        renderOutput();
      }
    });

    shell.appendChild(
      el("div", { className: "viz-controls" }, [
        el("div", { className: "viz-control-group" }, [
          el("label", null, "Cycle d'indexation"),
          el("div", { className: "badge-row" }, [btnStep1, btnStep2, btnStep3])
        ]),
        el("div", { className: "viz-control-group" }, [
          el("label", null, "Stratégie à l'étape 3"),
          el("div", { className: "badge-row" }, [btnNaive, btnUpsert])
        ]),
        el("div", { className: "viz-control-group", style: { minWidth: "180px" } }, [lblN, sliderN]),
        el("div", { className: "viz-control-group", style: { minWidth: "150px" } }, [lblEf, sliderEf])
      ])
    );

    var outputWrap = el("div", { className: "viz-shell" });
    shell.appendChild(outputWrap);

    function syncControls() {
      btnStep1.className = "viz-btn" + (state.step === 1 ? " is-active" : "");
      btnStep2.className = "viz-btn" + (state.step === 2 ? " is-active" : "");
      btnStep3.className = "viz-btn" + (state.step === 3 ? " is-active" : "");
      btnNaive.className = "viz-btn" + (state.strategy === "naive_add" ? " is-active" : "");
      btnUpsert.className = "viz-btn" + (state.strategy === "upsert_prune" ? " is-active" : "");
      lblN.textContent = "Taille corpus N = " + state.corpusN.toLocaleString("fr-FR");
      sliderN.value = String(state.corpusN);
      lblEf.textContent = "HNSW efSearch = " + state.hnswEf;
      sliderEf.value = String(state.hnswEf);
    }

    function getDbState() {
      if (state.step === 1) {
        return {
          title: "Étape 1 — Indexation initiale (sc26_v0)",
          desc: "Premier passage de index_chunks() : 4 chunks créés à partir de doc.pdf (p.1, p.2, p.3).",
          rows: [
            { id: "doc.pdf::p1::c0", ver: "v1 (ok)", status: "active", note: "Présent dans ChromaDB" },
            { id: "doc.pdf::p2::c0", ver: "v1 (ok)", status: "active", note: "Présent dans ChromaDB" },
            { id: "doc.pdf::p3::c0", ver: "v1 (ok)", status: "active", note: "Présent dans ChromaDB" },
            { id: "doc.pdf::p3::c1", ver: "v1 (ok)", status: "active", note: "Présent dans ChromaDB" }
          ],
          existingIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0", "doc.pdf::p3::c1"],
          newIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0", "doc.pdf::p3::c1"],
          staleIds: []
        };
      }
      if (state.step === 2) {
        return {
          title: "Étape 2 — Modification du PDF source (p.2 modifiée, p.3 raccourcie)",
          desc: "On édite doc.pdf : la page 2 change de contenu et la page 3 perd son second morceau (doc.pdf::p3::c1 n'existe plus dans new_ids).",
          rows: [
            { id: "doc.pdf::p1::c0", ver: "v1 (inchangé)", status: "active", note: "Identique" },
            { id: "doc.pdf::p2::c0", ver: "v2 (modifié -> écrasement requis)", status: "warn", note: "Contenu obsolète v1 encore en base" },
            { id: "doc.pdf::p3::c0", ver: "v1 (inchangé)", status: "active", note: "Identique" },
            { id: "doc.pdf::p3::c1", ver: "SUPPRIMÉ du PDF", status: "stale", note: "Devenu orphelin si non purgé !" }
          ],
          existingIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0", "doc.pdf::p3::c1"],
          newIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0"],
          staleIds: ["doc.pdf::p3::c1"]
        };
      }
      if (state.strategy === "naive_add") {
        return {
          title: "Étape 3A — Ré-indexation naïve (add() sans pruning)",
          desc: "collection.add() échoue ou ignore les IDs existants (p.2 reste bloqué en v1 !) et ne supprime jamais doc.pdf::p3::c1 : un chunk fantôme pollue le retrieval.",
          rows: [
            { id: "doc.pdf::p1::c0", ver: "v1 (DuplicateIDError ignoré)", status: "active", note: "Inchangé" },
            { id: "doc.pdf::p2::c0", ver: "v1 OBSOLÈTE (non mis à jour)", status: "warn", note: "add() ne met pas à jour les IDs existants" },
            { id: "doc.pdf::p3::c0", ver: "v1", status: "active", note: "Inchangé" },
            { id: "doc.pdf::p3::c1", ver: "CHUNK FANTÔME", status: "stale", note: "Jamais supprimé → faux résultats !" }
          ],
          existingIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0", "doc.pdf::p3::c1"],
          newIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0"],
          staleIds: ["doc.pdf::p3::c1"]
        };
      }
      return {
        title: "Étape 3B — index_chunks() réel (upsert + pruning existing_ids - new_ids)",
        desc: "collection.upsert() met à jour p2::c0 en v2 sans doublon, puis collection.delete(ids=stale_ids) supprime doc.pdf::p3::c1. Base 100 % idempotente.",
        rows: [
          { id: "doc.pdf::p1::c0", ver: "v1 (upsert idempotent)", status: "active", note: "À jour" },
          { id: "doc.pdf::p2::c0", ver: "v2 (mis à jour par upsert)", status: "updated", note: "Remplacé proprement" },
          { id: "doc.pdf::p3::c0", ver: "v1 (upsert idempotent)", status: "active", note: "À jour" },
          { id: "doc.pdf::p3::c1", ver: "PURGÉ via delete(ids=stale_ids)", status: "deleted", note: "Supprimé de ChromaDB" }
        ],
        existingIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0"],
        newIds: ["doc.pdf::p1::c0", "doc.pdf::p2::c0", "doc.pdf::p3::c0"],
        staleIds: []
      };
    }

    function renderOutput() {
      clear(outputWrap);
      var db = getDbState();

      var split = el("div", { className: "viz-split" });
      var left = el("div", { className: "viz-stage" }, [
        el("div", { style: { fontWeight: "700", marginBottom: "0.4rem" } }, db.title),
        el("p", { className: "muted", style: { margin: "0 0 0.65rem", fontSize: "0.85rem" } }, db.desc)
      ]);

      var tbl = el("table", { className: "viz-table" }, [
        el("thead", null, [
          el("tr", null, [el("th", null, "chunk_id"), el("th", null, "État"), el("th", null, "Impact")])
        ]),
        el(
          "tbody",
          null,
          db.rows.map(function (r) {
            var badgeCls =
              r.status === "active"
                ? "viz-badge viz-badge--info"
                : r.status === "updated"
                ? "viz-badge viz-badge--ok"
                : r.status === "warn"
                ? "viz-badge viz-badge--warn"
                : r.status === "stale"
                ? "viz-badge viz-badge--danger"
                : "viz-badge";
            return el("tr", null, [
              el("td", null, el("span", { className: "code-chip" }, r.id)),
              el("td", null, el("span", { className: badgeCls }, r.ver)),
              el("td", null, r.note)
            ]);
          })
        )
      ]);
      left.appendChild(tbl);

      var hnswOps = Math.round(Math.log2(Math.max(2, state.corpusN)) * Math.max(4, state.hnswEf * 0.35));
      var speedup = (state.corpusN / Math.max(1, hnswOps)).toFixed(1);

      var right = el("div", { className: "viz-stage" }, [
        el("div", { style: { fontWeight: "700", marginBottom: "0.45rem" } }, "Calcul ensembliste & HNSW vs Scan linéaire"),
        el(
          "div",
          { className: "viz-code", style: { marginBottom: "0.7rem" } },
          "existing_ids = {" +
            db.existingIds.join(", ") +
            "}\n" +
            "new_ids      = {" +
            db.newIds.join(", ") +
            "}\n" +
            "stale_ids    = existing_ids - new_ids\n" +
            "             = {" +
            (db.staleIds.length ? db.staleIds.join(", ") : "∅ (aucun orphelin)") +
            "}"
        ),
        el("div", { className: "viz-readout-grid" }, [
          makeStat(el, "Scan naïf O(N)", state.corpusN.toLocaleString("fr-FR") + " cosinus"),
          makeStat(el, "HNSW O(log N) approx.", "~" + hnswOps + " cosinus (×" + speedup + ")"),
          makeStat(el, "Rappel HNSW (ef=" + state.hnswEf + ")", (Math.min(99.9, 86 + state.hnswEf * 0.08)).toFixed(1) + " %"),
          makeStat(el, "Stockage sc26_v0 réel", "270 vec · 24.67 Mo")
        ])
      ]);

      split.appendChild(left);
      split.appendChild(right);
      outputWrap.appendChild(split);

      outputWrap.appendChild(
        makeLegend(el, [
          { color: "#38bdf8", label: "Chunk actif dans ChromaDB (hnsw:space='cosine')" },
          { color: "#34d399", label: "Chunk mis à jour de façon idempotente par upsert()" },
          { color: "#fbbf24", label: "Donnée modifiée / désynchronisée sans upsert" },
          { color: "#f87171", label: "Chunk fantôme (stale_id) à purger via collection.delete()" }
        ])
      );
    }

    function resetState() {
      state.step = 1;
      state.strategy = "upsert_prune";
      state.corpusN = 270;
      state.hnswEf = 50;
      syncControls();
      renderOutput();
    }

    syncControls();
    renderOutput();
    return { reset: resetState };
  }

  // Enregistrement des 5 visualizers C01..C05
  dashboard.registerVisualizer("viz-c01", mountVizC01);
  dashboard.registerVisualizer("viz-c02", mountVizC02);
  dashboard.registerVisualizer("viz-c03", mountVizC03);
  dashboard.registerVisualizer("viz-c04", mountVizC04);
  dashboard.registerVisualizer("viz-c05", mountVizC05);
})(typeof window !== "undefined" ? window : globalThis);
