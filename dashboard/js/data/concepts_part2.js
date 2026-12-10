(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard) {
    throw new Error("RAGDashboard must be initialized before concepts_part2.js");
  }

  var C06 = {
    id: "C06",
    theme: "2. Espace Vectoriel & Retrieval",
    title: "Retrieval Top-k & Compromis Bruit / Rappel",
    status: "implemented",
    statusLabel: "Implémenté (v0)",
    nature: "processus",
    objective:
      "Calculer la similarité cosinus à partir de la distance ChromaDB, diagnostiquer l'impact de top_k sur Precision@k et Recall@k, et expliquer pourquoi un chunk pertinent peut être noyé par du bruit.",
    repoFiles: [
      "src/rag_sc26/retrieve.py",
      "src/rag_sc26/visualize.py",
      "reports/step4_retrieve.html"
    ],

    diagnosticPrediction: {
      scenario:
        "Dans la baseline v0 (top_k = 5), une question du Golden Dataset demande comment les agents cc-metric-collector s'authentifient (cible : DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 8). L'index ChromaDB contient 270 chunks. On passe top_k de 5 à 15 pour être plus sûr de ne rien rater.",
      prompt:
        "Que va-t-il se passer pour le Rappel (Recall@k), la Précision (Precision@k) et le contexte envoyé au LLM ?",
      options: [
        {
          id: "A",
          label:
            "Le Rappel ne peut qu'augmenter ou rester égal, mais la Précision chute fortement et le contexte injecte davantage de chunks hors-cible qui diluent l'attention du LLM.",
          isCorrect: true,
          gapFeedback:
            "Exact : élargir k inclut tous les chunks précédents plus 10 voisins moins similaires. Si la cible était absente du top-5, le rappel peut monter, mais le ratio chunks_pertinents / k baisse mécaniquement et le prompt grossit."
        },
        {
          id: "B",
          label:
            "La Précision et le Rappel augmentent tous les deux car Gemini reçoit plus d'informations pour vérifier sa réponse.",
          isCorrect: false,
          gapFeedback:
            "Precision@k mesure la proportion de chunks pertinents parmi les k retournés (pertinents / k). Sur un seul document cible, passer de k=5 à k=15 triple le dénominateur sans tripler le nombre de chunks utiles."
        },
        {
          id: "C",
          label:
            "Les scores cosinus (1 - distance) de chaque chunk changent quand on augmente top_k, ce qui réordonne le classement.",
          isCorrect: false,
          gapFeedback:
            "Le score cosinus entre le vecteur requête et un chunk donné ne dépend pas de top_k. Augmenter n_results dans collection.query ajoute simplement les rangs 6 à 15 après les 5 premiers."
        }
      ],
      observationReveal: {
        actualOutcome:
          "Dans eval_v0 (top_k = 5), la question 1 obtient déjà la page 8 au rang 3 (score 0.7340) derrière les pages 9 (0.7391) et 38 (0.7367) : Precision@5 vaut 1/5 = 0.20 (80 % de bruit). Passer à k = 15 ajoute 10 chunks supplémentaires à lire pour le LLM (passant de ~3 100 à ~9 000+ tokens d'entrée).",
        evidenceCodeOrMetric:
          "# src/rag_sc26/retrieve.py\ncollection_results = collection.query(\n    query_embeddings=[question_embedding],\n    n_results=top_k or settings.top_k,\n    include=[\"documents\", \"metadatas\", \"distances\"]\n)\nscore = 1.0 - dist\n# eval_v0 global (top_k=5) : Hit Rate@5 = 90.9 %, Precision@5 = 34.5 % (65.5 % bruit)",
        coreTakeaway:
          "Augmenter top_k élargit le filet de sécurité (rappel) au prix d'une baisse de précision (bruit), d'un coût en tokens accru et d'un risque de distraction du générateur."
      }
    },

    coreBlocks: [
      {
        heading: "1. Chaîne causale de retrieve() et conversion distance → score",
        body:
          "La fonction retrieve() isole la recherche sémantique du LLM générateur. D'abord, elle vectorise la question avec embed_texts(..., task_type=\"RETRIEVAL_QUERY\") afin d'aligner la requête dans le même espace que les documents indexés. Ensuite, elle interroge la collection ChromaDB sc26_v0 (configurée avec hnsw:space=\"cosine\") via collection.query(..., n_results=top_k). ChromaDB renvoie des distances cosinus croissantes : plus la distance est proche de 0, plus les vecteurs sont alignés. retrieve() convertit chaque distance en score de similarité par score = 1.0 - distance, puis reconstruit des objets typés RetrievedChunk avec source, page et chunk_index.",
        simplificationNote: {
          simplified:
            "Le classement HNSW est présenté comme un tri exact par score = 1.0 - distance.",
          omitted:
            "En interne, ChromaDB exécute une recherche approchée dans un graphe HNSW (paramètres ef_search), ce qui peut très rarement manquer un voisin exact au profit de la vitesse."
        }
      },
      {
        heading: "2. Compromis top_k : filet de rappel vs dilution par le bruit",
        body:
          "Chaque chunk retourné dans le top_k consomme environ 600 tokens (~2 400 caractères) dans le prompt envoyé à Gemini. Dans eval_v0 avec top_k = 5, le système atteint un Hit Rate@5 de 90.9 % mais une Precision@5 moyenne de 34.5 % : environ 65.5 % des chunks injectés dans le contexte ne proviennent pas de la page attendue. Si une information se trouve au rang 7, augmenter top_k à 10 permet de la récupérer, mais ajoute 5 extraits potentiellement hors-sujet. Au-delà d'un seuil, ce bruit noie les faits utiles (phénomène de distraction et de « lost in the middle ») et alourdit latence et coût.",
        simplificationNote: {
          simplified:
            "Chaque chunk est compté à sa taille nominale de 2 400 caractères (~600 tokens).",
          omitted:
            "Les derniers chunks d'une page sont souvent plus courts (garde de fin dans chunk_pages), ce qui explique une moyenne réelle de 3 126.67 tokens prompt pour 5 chunks + consignes."
        }
      },
      {
        heading: "3. Pourquoi mesurer le retrieval séparément avant le LLM",
        body:
          "Séparer retrieve() dans son propre module permet de diagnostiquer les pannes sans ambiguïté et sans appel génératif coûteux. L'outil visualize_step4() exécute retrieve() sur des questions du Golden Dataset, calcule Hit@k et MRR, puis génère reports/step4_retrieve.html avec la barre de score cosinus de chaque rang. Cette séparation prépare l'architecture modulaire : dans eval_v0, on observe déjà que 5 échecs sur 61 viennent de retrieval_miss, tandis que 2 viennent de generation_error. C'est aussi ce découplage qui permettra plus tard (feuille de route #132) de substituer un retriever hybride ou un reranker sans modifier generate.py."
      }
    ],

    glossary: [
      {
        term: "Distance cosinus (ChromaDB)",
        definition:
          "Mesure égale à 1 - cos(θ), comprise entre 0 (vecteurs colinéaires identiques) et 2 (vecteurs opposés)."
      },
      {
        term: "Score de similarité (1.0 - distance)",
        definition:
          "Conversion opérée dans retrieve.py pour que plus le score est proche de 1.0, plus le chunk est jugé proche sémantiquement de la question."
      },
      {
        term: "top_k (n_results)",
        definition:
          "Nombre maximal de chunks retournés par la base vectorielle pour une requête (5 par défaut dans Settings)."
      },
      {
        term: "Bruit contextuel (1 - Precision@k)",
        definition:
          "Proportion des chunks retournés dans le top-k qui ne proviennent pas des pages cibles attendues (65.5 % en moyenne dans eval_v0)."
      },
      {
        term: "RETRIEVAL_QUERY",
        definition:
          "Mode d'embedding Gemini asymétrique utilisé exclusivement pour encoder la question utilisateur, par opposition à RETRIEVAL_DOCUMENT pour les chunks."
      }
    ],

    analogy: {
      difficultyNote:
        "Il est contre-intuitif que « donner plus de pages pertinentes possibles » puisse dégrader la réponse finale d'un LLM.",
      sourceDomain:
        "Un étudiant en examen à livre ouvert qui dispose de 30 secondes pour répondre en consultant les pages photocopiées qu'on pose sur son bureau.",
      mappings: [
        {
          analogue: "Nombre k de photocopies posées sur le bureau",
          target: "Paramètre top_k dans collection.query(n_results=top_k)"
        },
        {
          analogue: "Proximité thématique estimée par l'index du classeur",
          target: "Score cosinus = 1.0 - distance"
        },
        {
          analogue: "Présence de la bonne page parmi les k feuilles",
          target: "Rappel (Recall@k / Hit@k)"
        },
        {
          analogue: "Feuilles parasites sur le bureau qui parlent d'un sujet voisin",
          target: "Bruit contextuel (1 - Precision@k)"
        }
      ],
      breaksAt: [
        "Un humain feuillette visuellement les titres en 1 seconde et ignore les pages inutiles ; un LLM traite chaque token dans sa fenêtre d'attention, ce qui augmente directement latence, facture et risque de confusion.",
        "L'ordre physique sur le bureau importe peu pour un humain attentif, alors que les LLMs subissent un biais de position (« lost in the middle ») et peuvent rater une information enfouie au milieu d'un long contexte."
      ],
      checkQuestion: {
        question:
          "Dans la réalité du pipeline SC26 (et pas chez l'étudiant), que se passe-t-il si on passe de top_k = 5 à top_k = 20 sans filtrage ?",
        options: [
          {
            id: "A",
            label:
              "Le coût en tokens d'entrée quadruplera approximativement et le LLM risque de diluer sa réponse sur des chunks proches mais hors-cible.",
            isCorrect: true,
            feedback:
              "Exactement : chaque chunk ajouté entre directement dans prompt_tokens et entre en compétition dans l'attention du modèle lors de la génération."
          },
          {
            id: "B",
            label:
              "Le LLM ignore automatiquement les chunks dont le score est inférieur à 0.70 sans coût supplémentaire.",
            isCorrect: false,
            feedback:
              "retrieve.py n'applique aucun seuil de score (cutoff) : tous les top_k chunks sont formatés par format_context() et facturés dans prompt_tokens."
          },
          {
            id: "C",
            label:
              "ChromaDB recalcule des embeddings plus précis pour les 20 chunks afin de compenser le bruit.",
            isCorrect: false,
            feedback:
              "Les vecteurs stockés dans ChromaDB sont figés lors de l'indexation (ingest) ; collection.query ne ré-encode jamais les chunks."
          }
        ]
      }
    },

    boundary: {
      variedExamples: [
        {
          context: "Question mono-page précise (ClusterCockpit)",
          scenario:
            "Question 1 de eval_v0 sur l'authentification des agents cc-metric-collector (cible : p. 8). top_k=5 ramène p. 9, p. 38, p. 8, p. 60, p. 9. La cible est trouvée (Hit=True, Recall=1.0), mais 4 chunks sur 5 sont des voisins lexicaux/thématiques (Precision=0.20).",
          essentialTraits:
            "Ordre décroissant de score cosinus, conversion 1 - distance, compromis direct entre présence de la cible et proportion de bruit.",
          surfaceTraits:
            "Le fait que le sujet soit le JWT ClusterCockpit ou que la cible apparaisse au rang 3."
        },
        {
          context: "Question multi-documents (ClusterCockpit + Hardware Architecture)",
          scenario:
            "Question 10 de eval_v0 demandant l'hôte de cc-backend (ClusterCockpit pp. 6-7) ET son câblage physique (Hardware pp. 1-2). Avec top_k=5, ChromaDB sature les 5 places avec ClusterCockpit (p. 6, 7, 29, 1, 3) : Recall@5 = 0.50 (2 cibles sur 4) et la partie matérielle manque (generation_error).",
          essentialTraits:
            "Un budget fixe k partagé entre toutes les sous-requêtes implicites, où les chunks d'un seul document peuvent évincer le second document.",
          surfaceTraits:
            "Les noms exacts des PDFs ou les 4 pages cibles spécifiques."
        }
      ],
      typicalCase:
        "top_k = 5 sur une question factuelle mono-page : la bonne page apparaît au rang 1 ou 2 avec 3 à 4 chunks voisins du même document en soutien ou bruit modéré.",
      limitCase:
        "top_k = 1 sur une question multi-pages (ex. pages [26, 38]) : même avec un rang 1 parfait, Recall@1 est plafonné à 0.50 car un seul chunk ne peut couvrir deux pages distinctes.",
      closeCounterExample: {
        caseText:
          "Interroger collection.query(..., n_results=5) puis trier manuellement les résultats par numéro de page croissant avant de les tronquer à 5.",
        failedCriterion:
          "Critère de pertinence top-k : le classement doit rester ordonné par similarité sémantique décroissante (distance croissante), pas par ordre numérique de page."
      },
      oneSentenceDefinition:
        "Le retrieval top-k sélectionne les k chunks les plus proches en distance cosinus (score = 1 - distance), arbitrant entre couverture des cibles (rappel) et dilution du prompt par des voisins hors-cible (bruit)."
    },

    misconceptions: [
      {
        myth: "« Un score cosinus de 0.73 prouve que le chunk répond à la question. »",
        whySeductive:
          "Sur une échelle de 0 à 1, 0.73 ressemble à une note de 73 % de pertinence absolue.",
        whereItBreaks:
          "Sur la question hors-corpus 56 de eval_v0 (12 GPU H200), les 5 chunks retournés affichent des scores entre 0.7581 et 0.7749, pourtant aucun ne contient l'information.",
        mechanism:
          "Les embeddings gemini-embedding-001 à 3072 dimensions présentent une forte anisotropie (base ~0.55–0.65) : deux textes du même domaine technique ont naturellement un score > 0.70 même sans répondre à la question."
      },
      {
        myth: "« Plus top_k est grand, meilleure est la réponse du RAG. »",
        whySeductive:
          "En augmentant k, on réduit le risque de retrieval_miss, donc on pense améliorer systématiquement la qualité finale.",
        whereItBreaks:
          "Dans eval_v0, Precision@5 n'est déjà que de 34.5 % (65.5 % de bruit). Passer à k=20 sans reranking injecte ~12 000 tokens de distracteurs et dégrade le rapport signal/bruit.",
        mechanism:
          "Le générateur doit filtrer mentalement chaque chunk ajouté dans format_context() ; au-delà d'un budget limité, les chunks voisins induisent des confusions, des citations d'une mauvaise page et une latence P95 élevée."
      }
    ],

    tradeoffs: {
      lifecycleRole:
        "Brique d'extraction de contexte (Étape 4) entre l'index vectoriel ChromaDB (Étape 3) et la génération ancrée (Étape 5), aussi appelée directement par evaluate.py.",
      gained:
        "Simplicité, latence vectorielle très faible (~quelques dizaines de ms après embedding requête) et découplage complet permettant de mesurer le retriever sans coût LLM.",
      paid:
        "Sensibilité à l'anisotropie des scores, budget k fixe (Settings.top_k = 5) qui peine sur les questions multi-documents (Q10), et 65.5 % de bruit dans le contexte v0.",
      breaksOutsideBounds:
        "Si k dépasse les besoins d'une question mono-fait (k >= 15), la fenêtre prompt explose et dilue la pertinence ; si k est trop petit (k = 1 ou 2) sur du multi-hop, Recall@k chute sous 0.5.",
      repoAnchors: [
        {
          file: "src/rag_sc26/retrieve.py",
          symbol: "retrieve",
          detail: "Embedde la question avec RETRIEVAL_QUERY, interroge ChromaDB et convertit score = 1.0 - dist."
        },
        {
          file: "src/rag_sc26/visualize.py",
          symbol: "visualize_step4",
          detail: "Produit reports/step4_retrieve.html avec Hit@k, MRR et barres de score cosinus."
        },
        {
          file: "src/rag_sc26/config.py",
          symbol: "Settings.top_k",
          detail: "Fixe top_k = 5 par défaut pour la baseline v0."
        }
      ]
    },

    visualization: {
      id: "viz-c06",
      title: "Simulateur Top-k : Bruit vs Rappel & Coût Tokens",
      objective:
        "Observer comment le curseur top_k (1 à 10) fait évoluer Hit@k, Recall@k, Precision@k, le pourcentage de bruit et le volume de tokens prompt lorsque les deux pages cibles sont aux rangs 2 et 6.",
      predictPrompt:
        "Avant de bouger le curseur top_k : à quel rang Precision@k va-t-elle chuter même si Recall@k monte à 100 % ?"
    },

    quiz: {
      hingeQuestion: {
        question:
          "Pour une question nécessitant 2 pages cibles (p. 6 et p. 7), retrieve(..., top_k=5) renvoie les 5 chunks suivants : [p. 9 (dist=0.22), p. 6 (dist=0.25), p. 6 (dist=0.28), p. 12 (dist=0.31), p. 7 (dist=0.33)]. Quelle affirmation est exacte ?",
        options: [
          {
            id: "A",
            label:
              "Le rang 1 a un score de 0.78, Recall@5 vaut 1.00 (2 pages sur 2 trouvées) et Precision@5 vaut 0.60 (3 chunks sur 5 sont pertinents).",
            isCorrect: true,
            misconceptionTag: "maitrise-top-k",
            feedback:
              "Exact : score = 1 - 0.22 = 0.78 ; les deux pages cibles {6, 7} apparaissent dans le top-5 (Recall@5 = 2/2 = 1.0) ; 3 chunks (rangs 2, 3, 5) appartiennent aux pages cibles sur 5 retournés (Precision@5 = 3/5 = 0.60)."
          },
          {
            id: "B",
            label:
              "Precision@5 vaut 0.40 car seules 2 pages distinctes sont couvertes sur 5 chunks.",
            isCorrect: false,
            misconceptionTag: "confusion-precision-recall",
            feedback:
              "Attention : Precision@k compte le nombre de chunks retournés appartenant aux cibles (ici rangs 2, 3 et 5, soit 3 chunks), et non le nombre de pages distinctes (qui sert au numérateur de Recall@k)."
          },
          {
            id: "C",
            label:
              "Recall@5 vaut 0.60 car 3 chunks sur 5 sont pertinents.",
            isCorrect: false,
            misconceptionTag: "inversion-denominateur",
            feedback:
              "Ce ratio 3/5 est Precision@5. Recall@5 divise le nombre de cibles distinctes retrouvées (2 pages : p. 6 et p. 7) par le nombre total de cibles attendues (2), soit 1.0."
          },
          {
            id: "D",
            label:
              "Le rang 1 (dist=0.22) a un score plus faible que le rang 5 (dist=0.33), il devrait donc être rejeté.",
            isCorrect: false,
            misconceptionTag: "confusion-distance-score",
            feedback:
              "ChromaDB retourne des distances cosinus : plus dist est petit (0.22 < 0.33), plus score = 1.0 - dist est élevé (0.78 > 0.67). Le rang 1 reste le chunk le plus proche vectoriellement même s'il est hors-cible."
          }
        ]
      },

      activeExercise: {
        type: "calculation",
        title: "Calculer Precision@5 et Bruit contextuel sur une sortie retrieve()",
        prompt:
          "Estime d'abord l'ordre de grandeur, puis calcule Precision@5 exacte pour cette requête SC26 réelle (Q3 de eval_v0).",
        codeOrSetup:
          "Question Q3 (cibles attendues : DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf pages [26, 38])\ntop_k = 5 chunks retournés par retrieve() :\n  Rang 1 : (DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 26) — distance = 0.2882\n  Rang 2 : (DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 26) — distance = 0.3013\n  Rang 3 : (DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 21) — distance = 0.3256\n  Rang 4 : (DOCUMENTATION-HPC-WORKSPACE.pdf, p. 9)          — distance = 0.3377\n  Rang 5 : (DOCUMENTATION-HPC-WORKSPACE.pdf, p. 9)          — distance = 0.3378",
        magnitudeEstimatePrompt:
          "Avant de calculer le chiffre exact, quel ordre de grandeur attends-tu pour Precision@5 ?",
        magnitudeOptions: [
          {
            id: "M1",
            label: "Entre 0.30 et 0.50 (un peu moins de la moitié des chunks sont sur une page cible)",
            isCorrect: true,
            feedback:
              "Ordre de grandeur cohérent : 2 chunks proviennent de la page cible 26 sur 5 retournés au total, donc le ratio se situe juste en dessous de 0.50."
          },
          {
            id: "M2",
            label: "Proche de 1.0 (la cible p. 26 est au rang 1, donc presque aucune perte)",
            isCorrect: false,
            feedback:
              "Être au rang 1 donne MRR = 1.0, mais les rangs 3, 4 et 5 sont hors-cible (p. 21 et HPC-WORKSPACE p. 9) : ils pèsent dans Precision@5."
          },
          {
            id: "M3",
            label: "Inférieur à 0.15 (car seule 1 page sur les 4 PDF du corpus est trouvée)",
            isCorrect: false,
            feedback:
              "Le dénominateur de Precision@k est k = 5 (le nombre de chunks retournés), pas le nombre total de pages ou de documents du corpus."
          }
        ],
        numericPrompt:
          "Calcule Precision@5 exacte sous forme décimale (entre 0 et 1, par ex. 0.25) :",
        expectedNumber: 0.4,
        tolerance: 0.01,
        unit: "ratio",
        commonMistakes: [
          {
            wrongValue: 0.5,
            tolerance: 0.01,
            feedback:
              "0.50 correspond à Recall@5 (1 page trouvée : p. 26, sur 2 pages cibles attendues : {26, 38}). Pour Precision@5, divise le nombre de chunks pertinents (2) par le nombre de chunks retournés (5)."
          },
          {
            wrongValue: 0.2,
            tolerance: 0.01,
            feedback:
              "0.20 (1/5) oublie le chunk du rang 2 qui provient aussi de DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 26. Les deux chunks (rangs 1 et 2) comptent dans Precision@5."
          },
          {
            wrongValue: 0.6,
            tolerance: 0.01,
            feedback:
              "0.60 est soit le taux de bruit (3/5 chunks non pertinents), soit une inclusion erronée du rang 3 (p. 21). Seules les pages 26 et 38 sont cibles."
          },
          {
            wrongValue: 1.0,
            tolerance: 0.01,
            feedback:
              "1.00 correspond ici à Hit (vrai) et à MRR (1/1). Precision@5 mesure la part des 5 chunks qui sont sur les pages cibles."
          }
        ],
        hints: [
          "Repère d'abord quels rangs de 1 à 5 appartiennent à l'une des cibles (LLAMA2 p. 26 ou p. 38).",
          "Compte le nombre total de chunks pertinents (y compris les doublons de la même page cible) et divise par len(retrieved_chunks) = 5."
        ],
        solutionCommented:
          "Cibles attendues : {(LLAMA2.pdf, 26), (LLAMA2.pdf, 38)}.\nRangs 1 et 2 -> (LLAMA2.pdf, 26) : pertinents (2 chunks).\nRang 3 -> p. 21 (hors-cible). Rangs 4 et 5 -> HPC-WORKSPACE p. 9 (hors-cible).\nPrecision@5 = 2 / 5 = 0.40 (soit 60 % de bruit contextuel).\nAu passage, Recall@5 vaut 1 / 2 = 0.50 (p. 38 manquante) et le score du rang 1 vaut 1.0 - 0.2882 = 0.7118.",
        whyStepQuestion:
          "Pourquoi Precision@5 compte-t-elle les 2 chunks de la page 26 au numérateur alors que Recall@5 ne la compte qu'une seule fois ?"
      },

      spacedRecall: [
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quelle formule convertit la distance retournée par ChromaDB en score dans src/rag_sc26/retrieve.py, et quel task_type est passé à embed_texts ?",
          expectedKeyPoints: [
            "score = 1.0 - distance",
            "task_type = \"RETRIEVAL_QUERY\"",
            "Collection ChromaDB configurée avec hnsw:space = \"cosine\""
          ],
          modelAnswer:
            "retrieve() encode la question avec task_type=\"RETRIEVAL_QUERY\", interroge la collection ChromaDB (hnsw:space=\"cosine\"), puis calcule score = 1.0 - distance pour obtenir une similarité croissante."
        },
        {
          cadence: "J+2",
          isBoundary: true,
          question:
            "Donne une situation limite où augmenter top_k de 5 à 15 fait passer Recall@k à 1.0 mais dégrade malgré tout la réponse du RAG.",
          expectedKeyPoints: [
            "Precision@k chute (forte augmentation du bruit contextuel)",
            "Coût en tokens d'entrée et latence augmentent",
            "Distraction du LLM par des chunks voisins ou contradiction apparente"
          ],
          modelAnswer:
            "Si la cible manquante est au rang 12, passer à top_k=15 fait monter Recall@15 à 1.0, mais injecte 14 chunks hors-cible (~8 400 tokens de bruit) : Precision@15 chute à ~6.7 % et le LLM risque de se laisser distraire ou de citer une page voisine."
        },
        {
          cadence: "J+7",
          isBoundary: false,
          question:
            "Dans eval_v0 (top_k = 5), quels sont environ le Hit Rate@5 et la Precision@5 observés, et que révèle cet écart ?",
          expectedKeyPoints: [
            "Hit Rate@5 = 90.9 %",
            "Precision@5 = 34.5 % (soit 65.5 % de bruit)",
            "Le retriever trouve souvent la bonne page mais envoie majoritairement du bruit au générateur"
          ],
          modelAnswer:
            "Dans eval_v0, Hit Rate@5 atteint 90.9 % mais Precision@5 plafonne à 34.5 %. Le retriever ramène presque toujours la bonne page, mais ~2 chunks sur 3 envoyés au LLM ne sont pas sur la page cible, justifiant un futur reranking (#132)."
        }
      ]
    }
  };

  var C07 = {
    id: "C07",
    theme: "3. Génération & Observabilité",
    title: "Génération Ancrée, Citations, Abstention & Traces",
    status: "implemented",
    statusLabel: "Implémenté (v0)",
    nature: "processus",
    objective:
      "Expliquer comment SYSTEM_PROMPT, format_context() et temperature=0.1 contraignent le LLM à citer ses sources ou à s'abstenir, et exploiter les champs de GenerationTrace pour diagnostiquer un échec.",
    repoFiles: [
      "src/rag_sc26/generate.py",
      "src/rag_sc26/visualize.py",
      "reports/step5_generate.html",
      "tests/test_baseline.py",
      "traces/"
    ],

    diagnosticPrediction: {
      scenario:
        "On envoie au chatbot la question hors-corpus : « Quelle parametre doit ton utiliser pour le training de llama sur 12 GPU H200? ». Le retriever ChromaDB renvoie malgré tout 5 chunks de DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf (pp. 12, 28, 30, 40, 33) avec des scores cosinus entre 0.758 et 0.775, qui décrivent Helma sur 4/8/16 GPU H100.",
      prompt:
        "Que va produire generate_answer() avec SYSTEM_PROMPT et temperature = 0.1 ?",
      options: [
        {
          id: "A",
          label:
            "Le LLM s'abstient explicitement en signalant que les extraits ne couvrent pas une configuration à 12 GPU H200, et une trace JSON est écrite dans traces/.",
          isCorrect: true,
          gapFeedback:
            "Exact : la règle 3 de SYSTEM_PROMPT impose d'avouer l'absence d'information sans extrapoler, et la règle 1 interdit d'utiliser la mémoire paramétrique du LLM pour inventer des réglages H200."
        },
        {
          id: "B",
          label:
            "Comme 5 chunks ont été récupérés avec score > 0.75, generate_answer() extrapole le TP/DP pour 12 GPU H200 et cite la page 33.",
          isCorrect: false,
          gapFeedback:
            "C'est précisément ce que les règles 1 et 3 de SYSTEM_PROMPT empêchent à temperature=0.1. Dans eval_v0, le taux d'abstention sur les 6 questions unanswerable atteint 100.0 %."
        },
        {
          id: "C",
          label:
            "generate_answer() refuse d'appeler l'API Gemini dès qu'une question mentionne un matériel absent du PDF.",
          isCorrect: false,
          gapFeedback:
            "generate_answer() ne fait pas de filtrage lexical avant l'appel API : il formate toujours les retrieved_chunks avec format_context() et délègue la vérification au modèle sous SYSTEM_PROMPT."
        }
      ],
      observationReveal: {
        actualOutcome:
          "Lors de eval_v0 (question 56, catégorie unanswerable), le chatbot reçoit les 5 chunks H100 formatés par format_context(), constate l'absence d'information sur 12 GPU H200 et s'abstient correctement (Judge : correct_abstention = true, faithfulness = 1.0). Une trace JSON complète est enregistrée dans traces/ (69 fichiers au total dans le dépôt).",
        evidenceCodeOrMetric:
          "# src/rag_sc26/generate.py (SYSTEM_PROMPT)\n1. Réponds UNIQUEMENT à partir des extraits fournis dans le contexte.\n2. Cite systématiquement tes sources au format exact [nom_du_fichier.pdf, p. X]...\n3. Si les extraits ne permettent pas de répondre avec certitude, dis-le clairement...\n# eval_v0 : Faithfulness = 100.0 %, Abstention = 100.0 %, 69 fichiers dans traces/",
        coreTakeaway:
          "L'ancrage repose sur la synergie entre un contexte balisé par source/page (format_context), trois règles impératives dans SYSTEM_PROMPT et une basse température (0.1), le tout journalisé dans GenerationTrace."
      }
    },

    coreBlocks: [
      {
        heading: "1. Formatage du contexte et contrat des trois règles",
        body:
          "Avant tout appel au LLM, format_context(retrieved_chunks) transforme chaque RetrievedChunk en bloc structuré : [Source: {source}, p. {page}] suivi du texte, séparés par \\n\\n---\\n\\n. Sans ces en-têtes explicites, le modèle verrait du texte brut et ne pourrait pas attribuer chaque fait à une page. Ce contexte est transmis à gemini-3.8-flash avec temperature = 0.1 et SYSTEM_PROMPT, qui impose trois contraintes : répondre uniquement depuis les extraits, citer au format strict [nom_du_fichier.pdf, p. X], et déclarer explicitement son ignorance si le contexte est insuffisant.",
        simplificationNote: {
          simplified:
            "SYSTEM_PROMPT garantit à lui seul l'absence d'hallucinations.",
          omitted:
            "Un prompt système reste une contrainte probabiliste sur le LLM : il réduit fortement les extrapolations à temperature=0.1, mais doit être vérifié a posteriori par check_citations et un juge."
        }
      },
      {
        heading: "2. Température basse (0.1) et usage_metadata",
        body:
          "Settings fixe temperature = 0.1 pour réduire la variance d'échantillonnage : le modèle privilégie les formulations fidèles au contexte plutôt que des paraphrases créatives. Pendant l'appel client.models.generate_content(...), generate_answer() mesure la durée exacte via time.perf_counter() en millisecondes (latency_ms). Il extrait ensuite les compteurs de facturation et de charge depuis response.usage_metadata : prompt_token_count (tokens du prompt système, du contexte et de la question) et candidates_token_count (tokens générés dans la réponse). Ces signaux opérationnels permettent de repérer les dérives de coût ou de latence.",
        simplificationNote: {
          simplified:
            "Les compteurs de tokens sont traités comme toujours disponibles.",
          omitted:
            "generate_answer() prévoit usage_metadata égal à None (prompt_tokens / output_tokens stockés comme None), géré ensuite par compute_ops_metrics."
        }
      },
      {
        heading: "3. Observabilité par GenerationTrace JSON (traces/)",
        body:
          "Chaque appel à generate_answer() sérialise un objet Pydantic GenerationTrace au format JSON dans traces/trace_<timestamp_ms>.json (69 fichiers de traces présents dans le dépôt). La trace sauvegarde la question, la liste complète des retrieved_chunks avec leurs scores, le system_prompt utilisé, la réponse générée, la latence et les tokens. Cette traçabilité est indispensable pour le débogage : quand une réponse est incomplète, inspecter la trace tranche immédiatement entre un défaut du retriever (l'info manquait dans retrieved_chunks) et un défaut du générateur (l'info était présente mais ignorée ou mal citée)."
      }
    ],

    glossary: [
      {
        term: "Génération ancrée (Grounded generation)",
        definition:
          "Mode de génération contraignant le LLM à n'utiliser que les extraits fournis dans le prompt, en excluant ses connaissances pré-apprises."
      },
      {
        term: "format_context()",
        definition:
          "Fonction de generate.py qui préfixe chaque chunk par [Source: fichier.pdf, p. X] afin que le LLM puisse produire des citations vérifiables."
      },
      {
        term: "Abstention",
        definition:
          "Refus explicite et honnête de répondre lorsque les extraits récupérés ne contiennent pas les faits demandés (règle 3 de SYSTEM_PROMPT)."
      },
      {
        term: "Température (0.1)",
        definition:
          "Paramètre contrôlant l'aléa du décodage : proche de 0, le LLM choisit les tokens les plus probables et reste factuel."
      },
      {
        term: "GenerationTrace",
        definition:
          "Modèle Pydantic enregistré en JSON dans traces/ regroupant question, chunks récupérés, prompt système, réponse, latency_ms et compteurs de tokens."
      }
    ],

    analogy: {
      difficultyNote:
        "On confond souvent la compétence conversationnelle d'un LLM (« il sait tout sur LLaMA 2 ») avec le rôle strict d'un greffier RAG.",
      sourceDomain:
        "Un greffier de tribunal qui rédige un compte-rendu uniquement à partir des pièces numérotées déposées sur son bureau.",
      mappings: [
        {
          analogue: "Pièces tamponnées « Pièce A, folio 8 » sur le bureau",
          target: "Blocs produits par format_context() avec [Source: ..., p. X]"
        },
        {
          analogue: "Serment du greffier de ne rien ajouter de mémoire",
          target: "Règles 1 à 3 de SYSTEM_PROMPT + temperature = 0.1"
        },
        {
          analogue: "Procès-verbal mentionnant « pièce absente du dossier »",
          target: "Abstention explicite sur question unanswerable"
        },
        {
          analogue: "Dossier d'archive complet scellé avec horodatage et durée",
          target: "Fichier JSON GenerationTrace dans traces/"
        }
      ],
      breaksAt: [
        "Un greffier humain sait physiquement distinguer sa mémoire personnelle des pièces papier ; un LLM n'a pas de frontière matérielle entre ses poids pré-entraînés et le contexte, il peut donc fuiter des faits externes si le prompt faiblit.",
        "Le greffier est limité par la lecture séquentielle mais ne facture pas chaque mot des pièces ; le LLM consomme prompt_tokens à chaque requête, même pour des pièces non citées dans la réponse finale."
      ],
      checkQuestion: {
        question:
          "Pourquoi cette analogie du greffier casse-t-elle si l'on retire les en-têtes [Source: ..., p. X] de format_context() ?",
        options: [
          {
            id: "A",
            label:
              "Contrairement à des feuilles papier numérotées physiquement, le LLM ne voit qu'un flux continu de texte et ne peut plus deviner de quel PDF ni de quelle page vient un extrait.",
            isCorrect: true,
            feedback:
              "Exact : sans les balises injectées par format_context(), la provenance source/page n'existe plus dans le prompt et la règle 2 de SYSTEM_PROMPT devient impossible à respecter."
          },
          {
            id: "B",
            label:
              "Le LLM lit directement les métadonnées internes de ChromaDB en arrière-plan même sans format_context().",
            isCorrect: false,
            feedback:
              "L'API generate_content() ne reçoit que la chaîne contents=prompt et system_instruction : le modèle n'a aucun accès à ChromaDB."
          },
          {
            id: "C",
            label:
              "Retirer les en-têtes accélère fortement l'exécution car temperature=0.1 devient inutile.",
            isCorrect: false,
            feedback:
              "Supprimer quelques caractères d'en-tête économise très peu de tokens et détruit la traçabilité des citations, sans rendre temperature inutile."
          }
        ]
      }
    },

    boundary: {
      variedExamples: [
        {
          context: "Question répondable avec citations vérifiables (Q3 — LLAMA2)",
          scenario:
            "format_context() fournit LLAMA2.pdf p. 26 (drop_page_cache.py, posix_fadvise). generate_answer() produit une réponse complète citant [DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf, p. 26] et journalise latency_ms et tokens dans traces/.",
          essentialTraits:
            "Présence des faits dans retrieved_chunks, attribution explicite [fichier.pdf, p. X], persistance de GenerationTrace.",
          surfaceTraits:
            "Le sujet technique (posix_fadvise) et le nombre exact de citations émises (5 citations de la p. 26)."
        },
        {
          context: "Question hors-corpus nécessitant abstention (Q56 — 12 GPU H200)",
          scenario:
            "Malgré 5 chunks retournés sur Helma H100 (scores ~0.77), les extraits ne mentionnent ni 12 GPU ni des H200. Sous la règle 3 de SYSTEM_PROMPT, le modèle s'abstient proprement en 48.5 output_tokens en moyenne (catégorie unanswerable) au lieu d'inventer.",
          essentialTraits:
            "Absence d'information confirmée dans le contexte formaté, déclenchement de la règle 3 d'abstention, faithfulness préservée à 1.0.",
          surfaceTraits:
            "La formulation exacte de la phrase de refus ou la longueur réduite en tokens de sortie."
        }
      ],
      typicalCase:
        "Réponse factuelle à temperature=0.1 où chaque affirmation porte une citation [fichier.pdf, p. X] présente dans retrieved_chunks et une trace JSON écrite dans traces/.",
      limitCase:
        "Réponse fidèle mais incomplète (ex. Q10 ou Q37 dans eval_v0) : le modèle respecte l'ancrage et s'abstient sur la sous-partie absente du contexte, générant un generation_error non pas par hallucination mais par manque d'exhaustivité du contexte reçu.",
      closeCounterExample: {
        caseText:
          "Le LLM répond exactement juste sur l'UID 1551 de hpc-workspace à partir de ses connaissances mémorisées, alors que retrieved_chunks est vide (liste []), sans afficher de citation ni d'aveu d'ignorance.",
        failedCriterion:
          "Critère d'ancrage strict (règles 1 à 3) : même factuellement vraie dans l'absolu, une réponse non soutenue par le contexte fourni et sans citation viole le contrat de génération ancrée."
      },
      oneSentenceDefinition:
        "La génération ancrée contraint un LLM à basse température (0.1) à ne formuler que des faits issus d'extraits balisés [Source: ..., p. X], à citer chaque source ou s'abstenir explicitement, et à journaliser l'exécution complète dans une trace JSON."
    },

    misconceptions: [
      {
        myth: "« Si une réponse du RAG est factuellement vraie dans la réalité, elle est forcément fidèle (grounded). »",
        whySeductive:
          "On évalue naturellement un assistant par la justesse de sa réponse finale par rapport au monde réel.",
        whereItBreaks:
          "Si retrieve() rate la page 1 de Hardware Architecture (comme sur Q4 où les extraits ne mentionnent pas le format mini-PC), un modèle qui complèterait « c'est un mini-PC x86 » depuis sa mémoire aurait raison dans l'absolu mais violerait faithfulness.",
        mechanism:
          "La fidélité (faithfulness) mesure la déductibilité stricte depuis retrieved_chunks uniquement ; toute fuite de connaissance paramétrique est une faille d'ancrage."
      },
      {
        myth: "« Une trace JSON dans traces/ ne sert qu'à compter les tokens facturés. »",
        whySeductive:
          "Les champs prompt_tokens et output_tokens ressemblent à une télémétrie purement financière.",
        whereItBreaks:
          "Dans eval_v0, Q1 cite les pages 38 et 9 au lieu de la page 8 alors que le chunk de p. 8 était bien au rang 3. Sans retrieved_chunks dans la trace, impossible de savoir si l'erreur venait du retriever ou du choix de citation du LLM.",
        mechanism:
          "GenerationTrace couple entrées (retrieved_chunks, system_prompt), sortie (answer) et coûts (latency_ms, tokens), permettant l'imputation exacte des causes racines."
      }
    ],

    tradeoffs: {
      lifecycleRole:
        "Étape 5 du pipeline RAG : transforme les RetrievedChunk en réponse vérifiable pour l'utilisateur (cli ask) et produit la preuve GenerationTrace exploitée par visualize_step5 et evaluate.py.",
      gained:
        "Haute fidélité factuelle (100.0 % de faithfulness et 100.0 % d'abstention dans eval_v0), citations vérifiables par regex et auditabilité totale via 69 traces JSON.",
      paid:
        "Latence générative dominante (P50 = 7 285 ms, P95 = 16 105 ms), verbosité contrainte (83.6 % d'exactitude de citations seulement quand le contexte est dense) et dépendance totale à la qualité du top-k.",
      breaksOutsideBounds:
        "Si format_context() omet source/page, les citations deviennent impossibles ; si temperature monte (> 0.7), le modèle commence à paraphraser au-delà des extraits et à inventer des numéros de page.",
      repoAnchors: [
        {
          file: "src/rag_sc26/generate.py",
          symbol: "SYSTEM_PROMPT, format_context, generate_answer",
          detail: "Assemble [Source: ..., p. X], appelle gemini-3.8-flash à temperature=0.1 et écrit traces/trace_<ms>.json."
        },
        {
          file: "src/rag_sc26/models.py",
          symbol: "GenerationTrace",
          detail: "Contrat Pydantic contenant retrieved_chunks, answer, latency_ms, prompt_tokens, output_tokens."
        },
        {
          file: "tests/test_baseline.py",
          symbol: "test_format_context_includes_source_and_page",
          detail: "Vérifie que format_context() conserve bien le fichier source, la page et le texte."
        }
      ]
    },

    visualization: {
      id: "viz-c07",
      title: "Anatomie du Prompt Ancré, Abstention & Inspecteur GenerationTrace",
      objective:
        "Activer ou désactiver chacune des 3 règles de SYSTEM_PROMPT et faire varier temperature (0.0 à 0.9) sur une question hors-corpus SC26, puis inspecter les champs d'une vraie trace JSON.",
      predictPrompt:
        "Avant de désactiver la règle 3 (abstention) ou de monter la température : quel symptôme apparaît en premier sur une question hors-corpus ?"
    },

    quiz: {
      hingeQuestion: {
        question:
          "Dans reports/eval_v0.json, la question 10 (multi_hop) obtient faithfulness = 1.0 mais answer_relevance = 0.50 (generation_error). En inspectant GenerationTrace, on voit que les 5 chunks venaient uniquement de ClusterCockpit (aucun chunk Hardware Architecture). Que faut-il en déduire ?",
        options: [
          {
            id: "A",
            label:
              "Le module generate_answer() a respecté SYSTEM_PROMPT en ne devinant pas le matériel absent ; le défaut vient du top-5 qui n'a pas ramené le second document.",
            isCorrect: true,
            misconceptionTag: "imputation-correcte",
            feedback:
              "Exact : GenerationTrace montre que le générateur a été 100 % fidèle aux extraits reçus. C'est l'absence des pages Hardware (1, 2) dans retrieved_chunks qui rend la réponse incomplète."
          },
          {
            id: "B",
            label:
              "Il faut passer temperature de 0.1 à 0.8 pour que Gemini complète la partie matérielle manquante.",
            isCorrect: false,
            misconceptionTag: "therapie-hallucination",
            feedback:
              "Monter la température pousse le modèle à extrapoler hors du contexte, ce qui ferait chuter faithfulness et produirait des hallucinations non sourcées."
          },
          {
            id: "C",
            label:
              "format_context() a tronqué les chunks du second PDF avant l'envoi au LLM.",
            isCorrect: false,
            misconceptionTag: "blame-format-context",
            feedback:
              "format_context() itère sur tous les éléments de retrieved_chunks sans jamais en filtrer ou supprimer aucun ; si un PDF est absent de la trace, c'est retrieve() qui ne l'a pas remonté."
          },
          {
            id: "D",
            label:
              "usage_metadata est nul, ce qui empêche le modèle de lire les 5 chunks.",
            isCorrect: false,
            misconceptionTag: "confusion-telemetrie",
            feedback:
              "usage_metadata est une métadonnée retournée après la génération pour compter les tokens ; elle n'influence pas le contenu lu par le LLM."
          }
        ]
      },

      activeExercise: {
        type: "primm",
        title: "PRIMM — Prédire la sortie de format_context() et le comportement d'abstention",
        prompt:
          "Lis l'extrait réel de src/rag_sc26/generate.py ci-dessous et prédis exactement le texte produit par format_context() ainsi que l'effet sur un appel generate_answer() sans info pertinente.",
        codeOrSetup:
          "def format_context(retrieved_chunks: list[RetrievedChunk]) -> str:\n    parts = []\n    for retrieved in retrieved_chunks:\n        formatted_text = f\"[Source: {retrieved.chunk.source}, p. {retrieved.chunk.page}] \\n\\n{retrieved.chunk.text}\"\n        parts.append(formatted_text)\n    return \"\\n\\n---\\n\\n\".join(parts)\n\n# Entrée : 2 chunks -> (docA.pdf, p. 4, \"UID 1551\") et (docB.pdf, p. 12, \"H100\")\n# Question envoyée ensuite avec SYSTEM_PROMPT : \"Quel est le port SSH de Slurm ?\"",
        options: [
          {
            id: "P1",
            label:
              "format_context renvoie les 2 blocs préfixés par [Source: ..., p. ...] séparés par '---', et Gemini doit s'abstenir car aucun des deux textes ne mentionne le port SSH.",
            isCorrect: true,
            feedback:
              "Prédiction exacte : chaque chunk conserve sa source et sa page via format_context(), et comme ni 'UID 1551' ni 'H100' ne répondent sur le port SSH, la règle 3 de SYSTEM_PROMPT déclenche l'aveu d'ignorance."
          },
          {
            id: "P2",
            label:
              "format_context renvoie uniquement le texte brut concaténé sans source, et Gemini répond 'port 22' par défaut.",
            isCorrect: false,
            feedback:
              "La f-string inclut explicitement [Source: {source}, p. {page}] avant le texte, et la règle 1 + 3 interdit d'injecter une valeur par défaut ('port 22') absente du contexte."
          },
          {
            id: "P3",
            label:
              "format_context lève une exception dès que deux chunks viennent de PDFs différents.",
            isCorrect: false,
            feedback:
              "format_context() boucle indépendamment sur chaque RetrievedChunk et les joint avec '\\n\\n---\\n\\n', quel que soit le nombre de PDFs distincts."
          }
        ],
        hints: [
          "Regarde attentivement la f-string dans la boucle for : quels marqueurs encadrent source, page et text ?",
          "Vérifie ensuite si 'port SSH' apparaît dans 'UID 1551' ou 'H100', puis applique la règle 3 de SYSTEM_PROMPT."
        ],
        solutionCommented:
          "Sortie exacte de format_context() :\n[Source: docA.pdf, p. 4] \n\nUID 1551\n\n---\n\n[Source: docB.pdf, p. 12] \n\nH100\n\nRéponse attendue de generate_answer() (temperature=0.1) :\n« Je ne trouve pas cette information dans les documents fournis. »\nTrace écrite dans traces/trace_<timestamp_ms>.json avec prompt_tokens, output_tokens et latency_ms.",
        whyStepQuestion:
          "Pourquoi format_context() insère-t-il [Source: ..., p. X] avant chaque chunk au lieu de simplement joindre les textes par '---' ?",
        modifyVisualPrompt:
          "Dans l'onglet Visualiser (viz-c07), désactive la règle 2 puis la règle 3 de SYSTEM_PROMPT et augmente temperature vers 0.8 pour observer l'apparition de citations manquantes et d'extrapolations."
      },

      spacedRecall: [
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quelles sont les trois règles impératives du SYSTEM_PROMPT dans src/rag_sc26/generate.py ?",
          expectedKeyPoints: [
            "Répondre UNIQUEMENT à partir des extraits du contexte",
            "Citer au format [nom_du_fichier.pdf, p. X] après chaque fait important",
            "Déclarer clairement ne pas trouver l'information sans inventer ni extrapoler"
          ],
          modelAnswer:
            "1) Ancrage exclusif aux extraits fournis ; 2) Citation systématique au format [nom_du_fichier.pdf, p. X] ; 3) Abstention explicite (« Je ne trouve pas cette information dans les documents fournis. ») en cas d'incertitude."
        },
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quels champs d'observabilité sont enregistrés dans chaque fichier JSON de traces/ ?",
          expectedKeyPoints: [
            "question et retrieved_chunks (avec scores)",
            "system_prompt et answer",
            "latency_ms, prompt_tokens et output_tokens (via usage_metadata)"
          ],
          modelAnswer:
            "Chaque fichier GenerationTrace stocke question, retrieved_chunks, system_prompt, answer, latency_ms (mesuré par time.perf_counter) ainsi que prompt_tokens et output_tokens extraits de response.usage_metadata."
        },
        {
          cadence: "J+7",
          isBoundary: true,
          question:
            "Une réponse de Gemini cite [DOCUMENTATION-HPC-WORKSPACE.pdf, p. 9] avec une information vraie, mais la trace montre que la p. 9 n'était pas dans retrieved_chunks. Pourquoi ce cas est-il hors-frontière d'une génération ancrée ?",
          expectedKeyPoints: [
            "Fuite de mémoire paramétrique (non déductible du contexte reçu)",
            "Violation de la règle 1 et de la fidélité (faithfulness)",
            "Citation non ancrée dans les extraits fournis"
          ],
          modelAnswer:
            "Parce que le fait et la citation proviennent de la mémorisation ou d'une devinette du modèle plutôt que des extraits transmis par format_context() : le système devient non vérifiable et risque d'halluciner sur d'autres requêtes."
        }
      ]
    }
  };

  var C08 = {
    id: "C08",
    theme: "4. Évaluation & Roadmap",
    title: "Golden Dataset & Métriques Déterministes",
    status: "implemented",
    statusLabel: "Implémenté (#131)",
    nature: "procédure",
    objective:
      "Calculer à la main Hit, Recall@k, Precision@k, MRR, l'exactitude des citations par regex, les percentiles P50/P95 et appliquer l'arbre déterministe classify_error_bucket sur le Golden Dataset de 61 questions.",
    repoFiles: [
      "src/rag_sc26/eval_models.py",
      "src/rag_sc26/eval_metrics.py",
      "src/rag_sc26/visualize_eval.py",
      "data/golden_dataset.example.json",
      "data/rag-evaluation-dataset.json",
      "reports/step7_eval_metrics.html",
      "reports/eval_v0-no-judge.json",
      "reports/eval_v0-no-judge.md",
      "reports/dashboard_v0-no-judge.html",
      "tests/test_eval.py"
    ],

    diagnosticPrediction: {
      scenario:
        "On lance l'évaluation en mode --no-judge (aucun appel LLM juge) sur un échantillon répondable de eval_models.py. retrieve() retourne Hit=True au rang 2 (MRR=0.5), mais le LLM produit une réponse qui omet toute citation [fichier.pdf, p. X] et n'aborde qu'une moitié de la question.",
      prompt:
        "Que va retourner classify_error_bucket(is_unanswerable=False, retrieval=hit_m, judge=None) ?",
      options: [
        {
          id: "A",
          label:
            "Elle retourne \"ok\", car sans judge (None), l'arbre déterministe ne voit ni unanswerable ni retrieval_miss et ne peut pas encore détecter generation_error.",
          isCorrect: true,
          gapFeedback:
            "Exact : dans eval_metrics.py, classify_error_bucket inspecte d'abord is_unanswerable, puis not retrieval.hit, puis judge (faithfulness / answer_relevance). Sans juge (judge=None), toute question avec Hit=True retombe dans \"ok\"."
        },
        {
          id: "B",
          label:
            "Elle retourne \"generation_error\" grâce à check_citations() qui a détecté has_citations=False.",
          isCorrect: false,
          gapFeedback:
            "classify_error_bucket() ne prend pas CitationCheck en paramètre : citation_match_rate est rapporté séparément, tandis que generation_error exige judge.answer_relevance < 0.7."
        },
        {
          id: "C",
          label:
            "Elle retourne \"retrieval_miss\" parce que le hit est au rang 2 au lieu du rang 1.",
          isCorrect: false,
          gapFeedback:
            "Hit est booléen (True dès qu'au moins 1 chunk du top-k correspond aux cibles). Un hit au rang 2 pénalise MRR (0.5), pas retrieval.hit."
        }
      ],
      observationReveal: {
        actualOutcome:
          "En mode --no-judge (reports/eval_v0-no-judge.json), toutes les métriques IR (Hit Rate@5, Recall@5, Precision@5, MRR), CITATION_PATTERN et Ops (P50/P95, tokens) sont calculées gratuitement à 100 % de reproductibilité, mais les 2 generation_error ne sont identifiés qu'une fois l'Étape 8 (judge_answer) activée.",
        evidenceCodeOrMetric:
          "# src/rag_sc26/eval_metrics.py\ndef classify_error_bucket(is_unanswerable, retrieval, judge, ...):\n    if is_unanswerable: ...\n    if retrieval is not None and not retrieval.hit: return \"retrieval_miss\"\n    if judge is not None: ... # hallucination / generation_error\n    return \"ok\"  # si judge is None et retrieval.hit is True",
        coreTakeaway:
          "Les métriques déterministes séparent gratuitement et reproductiblement la qualité du Retriever, le respect syntaxique des citations et la latence Ops, tout en marquant la limite exacte où un juge sémantique devient nécessaire."
      }
    },

    coreBlocks: [
      {
        heading: "1. Anatomie du Golden Dataset SC26 (61 questions, 6 catégories)",
        body:
          "Le fichier data/rag-evaluation-dataset.json rassemble 61 EvalSample répartis en 6 catégories : factual (15), table_numeric (12), multi_hop (12), field (10), edge_case (6) et unanswerable (6). Chaque échantillon répondable spécifie source_doc et page, mais aussi parfois pages (multi-pages dans un PDF, ex. Q3 avec [26, 38]) et cross_doc_refs (références croisées vers un second PDF, ex. Q10). La méthode _resolve_targets() fusionne ces trois sources en un ensemble unique de paires (source_doc, page). Pour unanswerable, page vaut None et expected_targets est vide : aucune métrique de retrieval n'est calculée.",
        simplificationNote: {
          simplified:
            "Les questions sont présentées avec une granularité uniforme à la page.",
          omitted:
            "Un EvalSample peut aussi porter expected_quote (extrait exact attendu) utilisé pour le diagnostic humain et comme référence dans les rapports visuels."
        }
      },
      {
        heading: "2. Quatre métriques Retrieval + Regex de citations sans LLM",
        body:
          "compute_retrieval_metrics() évalue le top-k face à expected_targets : Hit vaut True si au moins un chunk matche ; Recall@k vaut len(found_targets) / len(targets) (donc 0.50 si 1 page sur 2 attendues est trouvée) ; Precision@k vaut relevant_count / len(retrieved_chunks) ; MRR vaut 1 / first_hit_rank (1.0 au rang 1, 0.5 au rang 2, 0.0 si absent). En parallèle, check_citations() applique CITATION_PATTERN (r\"\\[([^,\\[\\]]+\\.pdf)\\s*,\\s*p(?:age)?\\.?\\s*(\\d+)\\]\") sur la réponse pour vérifier has_citations et matches_expected (vrai s'il existe au moins une citation appartenant à expected_targets)."
      },
      {
        heading: "3. Métriques Ops (P50 / P95) et arbre classify_error_bucket",
        body:
          "Une latence moyenne masque les requêtes extrêmes subies par les utilisateurs : _percentile(sorted_values, p) calcule par interpolation linéaire (idx = (N - 1) * p/100) la médiane P50 et le 95e percentile P95, tandis que compute_ops_metrics() moyenne les tokens non-None. Enfin, classify_error_bucket() classe chaque question dans un ordre strict : 1) si unanswerable : wrong_abstention si correct_abstention is False, sinon ok ; 2) si retrieval.hit est False : retrieval_miss ; 3) si judge présent : hallucination (faithfulness < 0.7) puis generation_error (answer_relevance < 0.7) ; 4) sinon ok."
      }
    ],

    glossary: [
      {
        term: "MRR (Mean Reciprocal Rank)",
        definition:
          "Moyenne de 1 / rang du premier chunk pertinent dans le top-k (1.0 si rang 1, 0.5 si rang 2, 0.333 si rang 3, 0.0 si miss)."
      },
      {
        term: "_resolve_targets()",
        definition:
          "Helper de eval_metrics.py fusionnant (source_doc, page), expected_pages et cross_doc_refs en un ensemble set[tuple[str, int]]."
        },
      {
        term: "CITATION_PATTERN",
        definition:
          "Expression régulière insensible à la casse extrayant les paires (fichier.pdf, numéro_de_page) des crochets [fichier.pdf, p. X]."
      },
      {
        term: "Percentile P95 (interpolation linéaire)",
        definition:
          "Valeur sous laquelle se situent 95 % des latences triées, calculée dans _percentile() via idx = (N - 1) * 0.95."
      },
      {
        term: "ErrorBucket",
        definition:
          "Cause racine unique parmi ok, retrieval_miss, hallucination, wrong_abstention et generation_error, décidée dans cet ordre."
      }
    ],

    workedExample: {
      title: "Évaluer pas à pas une question multi_hop (Q10) avec eval_metrics.py",
      context:
        "Q10 attend ClusterCockpit pp. 6-7 et Hardware Architecture pp. 1-2 (4 cibles). Le retriever renvoie 5 chunks : [CC p. 6, CC p. 7, CC p. 29, CC p. 1, CC p. 3]. La réponse cite [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 7]. Le juge note faithfulness=1.0, answer_relevance=0.5.",
      decisionPoints: [
        {
          step: "1. Résoudre l'ensemble des cibles (_resolve_targets)",
          choice: "Construire targets = {(CC, 6), (CC, 7), (HW, 1), (HW, 2)} de taille 4.",
          rationale:
            "Ici je fusionne page, expected_pages et cross_doc_refs parce qu'une question multi_hop exige des preuves réparties dans deux documents."
        },
        {
          step: "2. Calculer les métriques Retrieval (compute_retrieval_metrics)",
          choice: "Hit=True, first_hit_rank=1 -> MRR=1.0 ; found_targets={(CC,6),(CC,7)} -> Recall@5=2/4=0.50 ; Precision@5=2/5=0.40.",
          rationale:
            "Ici je distingue found_targets (2 cibles distinctes) de relevant_count (2 chunks sur 5) : un Hit au rang 1 donne MRR=1.0 sans garantir Recall@5=1.0."
        },
        {
          step: "3. Vérifier les citations (check_citations)",
          choice: "has_citations=True et matches_expected=True car (CC, 7) appartient à targets.",
          rationale:
            "La regex vérifie si au moins une citation extraite pointe vers une paire valide de targets, même si la seconde source (HW) n'a pas pu être citée."
        },
        {
          step: "4. Appliquer l'arbre classify_error_bucket",
          choice: "Passer unanswerable (False), passer retrieval.hit (True), tester faithfulness >= 0.7 (1.0), puis tomber sur answer_relevance < 0.7 (0.5) -> \"generation_error\".",
          rationale:
            "Ici je dois respecter l'ordre exact de l'arbre : si retrieval.hit avait été False, j'aurais arrêté à \"retrieval_miss\" sans même consulter les scores du juge."
        }
      ]
    },

    analogy: {
      difficultyNote:
        "Il est facile de confondre des métriques de rang (MRR), de couverture (Recall@k), de pureté (Precision@k) et d'ordre de priorité dans l'arbre d'erreurs.",
      sourceDomain:
        "Un triage médical aux urgences combiné à un contrôle qualité en usine avant expertise spécialisée.",
      mappings: [
        {
          analogue: "Tests rapides sans laboratoire externe (température, tension)",
          target: "Métriques déterministes sans LLM (Retrieval, Regex, P50/P95)"
        },
        {
          analogue: "Protocole de triage strict : urgence vitale d'abord, symptôme secondaire ensuite",
          target: "Arbre ordonné de classify_error_bucket (unanswerable -> retrieval_miss -> hallucination -> generation_error)"
        },
        {
          analogue: "Rang d'arrivée du premier bon dossier dans une pile de 5",
          target: "MRR = 1 / first_hit_rank"
        },
        {
          analogue: "Temps d'attente des 5 % de patients les plus lents",
          target: "Latence P95 (_percentile(sorted_latencies, 95))"
        }
      ],
      breaksAt: [
        "La médecine tolère des diagnostics multiples simultanés ; classify_error_bucket force chaque question dans UNE seule case prioritaire (ex. une hallucination sur un retrieval_miss reste classée retrieval_miss).",
        "CITATION_PATTERN est purement syntaxique : comme un contrôleur qui vérifie qu'une référence a le format [fichier.pdf, p. X], il ne vérifie pas si le texte cité soutient vraiment la phrase écrite."
      ],
      checkQuestion: {
        question:
          "Dans eval_metrics.py, que fait classify_error_bucket si une question répondable a à la fois retrieval.hit == False ET judge.faithfulness == 0.2 ?",
        options: [
          {
            id: "A",
            label:
              "Elle renvoie uniquement \"retrieval_miss\" et s'arrête avant d'examiner faithfulness, car on répare d'abord le manque de contexte.",
            isCorrect: true,
            feedback:
              "Exact : le bloc `if retrieval is not None and not retrieval.hit: return \"retrieval_miss\"` précède l'inspection du juge. Si le retriever n'a pas trouvé la bonne page, le levier prioritaire est d'améliorer le retrieval."
          },
          {
            id: "B",
            label:
              "Elle renvoie une liste [\"retrieval_miss\", \"hallucination\"] pour signaler les deux défauts.",
            isCorrect: false,
            feedback:
              "ErrorBucket est un Literal scalaire unique, jamais une liste : la fonction retourne dès le premier critère déclenché."
          },
          {
            id: "C",
            label:
              "Elle privilégie \"hallucination\" car inventer des faits est plus grave que rater une page.",
            isCorrect: false,
            feedback:
              "L'ordre dans eval_metrics.py teste retrieval.hit avant judge.faithfulness : en ingénierie RAG, diagnostiquer l'absence d'évidence dans le contexte précède la correction du générateur."
          }
        ]
      }
    },

    boundary: {
      variedExamples: [
        {
          context: "Question multi-pages dans un même PDF (Q3 — LLAMA2 pp. [26, 38])",
          scenario:
            "retrieve() renvoie p. 26 aux rangs 1 et 2, mais aucune p. 38. compute_retrieval_metrics() calcule Hit=True, MRR=1.0, Precision@5=2/5=0.40 et Recall@5=1/2=0.50.",
          essentialTraits:
            "_resolve_targets() construit un ensemble de taille 2 ; Recall@k reflète la fraction de cibles distinctes trouvées.",
          surfaceTraits:
            "Le fait que les deux pages appartiennent au même fichier DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf."
        },
        {
          context: "Question unanswerable (Q56 — 12 GPU H200)",
          scenario:
            "page=None et expected_targets=set(). evaluate.py met retrieval=None ; check_citations() renvoie matches_expected=False même si le modèle cite une page ; classify_error_bucket() teste uniquement judge.correct_abstention.",
          essentialTraits:
            "Cible vide -> aucune métrique IR calculée, branche 1 de classify_error_bucket prioritaire.",
          surfaceTraits:
            "Les 5 chunks de H100 malgré tout remontés en arrière-plan par ChromaDB."
        }
      ],
      typicalCase:
        "Question répondable mono-page avec Hit au rang 2 et 1 seul chunk pertinent sur 5 : Hit=True, Recall@5=1.0, Precision@5=0.20, MRR=0.50.",
      limitCase:
        "Liste de latences à 1 seul élément [420.0] ou vide [] dans _percentile() : avec 1 élément, idx = 0 * 0.95 = 0, P50 = P95 = 420.0 ; si vide, _percentile() retourne 0.0 sans division par zéro.",
      closeCounterExample: {
        caseText:
          "Une réponse écrit « d'après le fichier DOCUMENTATION-CLUSTERCOCKPIT.pdf page 8 » (sans crochets ni 'p.') et check_citations() retourne has_citations=False.",
        failedCriterion:
          "Critère syntaxique CITATION_PATTERN : la regex exige les crochets [fichier.pdf, p. X] (ou page X) ; sans crochets, la citation n'est pas reconnue de manière déterministe."
      },
      oneSentenceDefinition:
        "La suite déterministe d'évaluation mesure sans LLM la qualité du retrieval (Hit, Recall@k, Precision@k, MRR), le format des citations par regex, les latences P50/P95 par interpolation linéaire et la cause racine prioritaire dans classify_error_bucket()."
    },

    misconceptions: [
      {
        myth: "« MRR vaut la moyenne des inverses de TOUS les chunks pertinents trouvés. »",
        whySeductive:
          "Quand deux chunks pertinents sont aux rangs 1 et 4, on est tenté d'additionner 1/1 + 1/4.",
        whereItBreaks:
          "Dans tests/test_eval.py::test_retrieval_metrics_hit_at_rank_2, la cible est aux rangs 2 ET 4, pourtant assert m.mrr == pytest.approx(0.5).",
        mechanism:
          "MRR ne regarde que first_hit_rank (1 / rang du PREMIER chunk pertinent) ; le nombre total de chunks pertinents est mesuré par Precision@k."
      },
      {
        myth: "« Le percentile P95 d'une liste de 5 valeurs est simplement la plus grande valeur (ou 0.95 × max). »",
        whySeductive:
          "Sur de petits échantillons, la méthode « nearest-rank » prend souvent l'indice arrondi au plafond, donc le maximum.",
        whereItBreaks:
          "Dans tests/test_eval.py::test_compute_ops_metrics sur [100, 200, 300, 400, 500], P95 vaut exactement 480.0 ms et non 500.0 ms (ni 475.0 ms).",
        mechanism:
          "_percentile() utilise une interpolation linéaire sur indices 0..N-1 : idx = (5 - 1) * 0.95 = 3.8, soit 0.2 * 400 + 0.8 * 500 = 480.0."
      }
    ],

    tradeoffs: {
      lifecycleRole:
        "Étape 7 (#131) : socle d'évaluation automatisée exécuté par evaluate.py (avec ou sans juge) et visualisé dans reports/step7_eval_metrics.html.",
      gained:
        "Reproductibilité à 100 %, coût API nul, exécution en millisecondes et tests unitaires stricts (tests/test_eval.py) avant tout appel LLM.",
      paid:
        "Évaluation rigide de la syntaxe des citations (CITATION_PATTERN ignore les citations sans crochets) et incapacité à juger la justesse sémantique d'une paraphrase sans juge LLM.",
      breaksOutsideBounds:
        "Si le Golden Dataset est trop petit (< 20 questions) ou déséquilibré sans cas unanswerable/multi_hop, P95 et les moyennes par catégorie deviennent bruités et masquent les faiblesses réelles.",
      repoAnchors: [
        {
          file: "src/rag_sc26/eval_metrics.py",
          symbol: "compute_retrieval_metrics, check_citations, _percentile, classify_error_bucket",
          detail: "Implémente les 4 fonctions pures d'évaluation déterministe et la regex CITATION_PATTERN."
        },
        {
          file: "data/rag-evaluation-dataset.json",
          symbol: "61 EvalSample",
          detail: "Jeu de vérité terrain SC26 en 6 catégories (15+12+12+10+6+6)."
        },
        {
          file: "tests/test_eval.py",
          symbol: "test_retrieval_metrics_*, test_compute_ops_metrics, test_classify_error_bucket",
          detail: "Valide les formules exactes, les cas multipages/cross-doc et l'ordre des buckets."
        }
      ]
    },

    visualization: {
      id: "viz-c08",
      title: "Calculateur Interactif de Métriques IR, P50/P95 & Arbre ErrorBucket",
      objective:
        "Basculer les hits du top-5, éditer une réponse citée et ajuster faithfulness/relevance pour observer en direct Hit, Recall@5, Precision@5, MRR, CITATION_PATTERN et la branche active de classify_error_bucket.",
      predictPrompt:
        "Avant de cliquer sur un rang du top-5 : si tu déplaces le premier hit du rang 1 au rang 4 sans changer le nombre de hits, quelles métriques bougent et lesquelles restent identiques ?"
    },

    quiz: {
      hingeQuestion: {
        question:
          "Dans check_citations(), une question a pour cibles {(CC.pdf, 6), (CC.pdf, 7), (HW.pdf, 1)}. La réponse générée contient « Voir [CC.pdf, p. 7] et [CC.pdf, p. 99]. ». Que valent has_citations et matches_expected ?",
        options: [
          {
            id: "A",
            label:
              "has_citations = True et matches_expected = True, car la fonction vérifie any(pair in targets for pair in cited_sources).",
            isCorrect: true,
            misconceptionTag: "maitrise-check-citations",
            feedback:
              "Exact : CITATION_PATTERN extrait [('CC.pdf', 7), ('CC.pdf', 99)]. Comme au moins une paire (CC.pdf, 7) figure dans targets, matches_expected retourne True."
          },
          {
            id: "B",
            label:
              "has_citations = True mais matches_expected = False, car la citation erronée [CC.pdf, p. 99] invalide l'ensemble.",
            isCorrect: false,
            misconceptionTag: "confusion-any-all",
            feedback:
              "Dans eval_metrics.py, matches_expected utilise any(...) et non all(...). C'est pourquoi la fidélité des citations additionnelles reste surveillée par faithfulness côté juge."
          },
          {
            id: "C",
            label:
              "has_citations = False, car les deux crochets sur la même ligne empêchent la regex de matcher.",
            isCorrect: false,
            misconceptionTag: "lecture-regex-erronee",
            feedback:
              "CITATION_PATTERN utilise [^,\\[\\]]+ justement pour ne pas franchir les crochets : findall() extrait proprement chaque citation indépendamment."
          },
          {
            id: "D",
            label:
              "matches_expected = False, car la cible (HW.pdf, 1) n'a pas été citée.",
            isCorrect: false,
            misconceptionTag: "exigence-toutes-cibles",
            feedback:
              "check_citations() vérifie la présence d'au moins une paire cible dans les citations extraites (any), sans exiger que toutes les cibles cross-doc soient citées."
          }
        ]
      },

      activeExercise: {
        type: "calculation",
        title: "Calculer le 95e percentile (P95) avec _percentile()",
        prompt:
          "Estime d'abord l'ordre de grandeur, puis calcule la latence P95 exacte produite par _percentile(sorted_values, 95) sur ces 5 requêtes.",
        codeOrSetup:
          "# Extrait réel de src/rag_sc26/eval_metrics.py\ndef _percentile(sorted_values: list[float], p: float) -> float:\n    idx = (len(sorted_values) - 1) * (p / 100.0)\n    lo = int(idx)\n    hi = min(lo + 1, len(sorted_values) - 1)\n    frac = idx - lo\n    return sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac\n\nlatencies_ms = [1000.0, 2000.0, 3000.0, 4000.0, 12000.0]",
        magnitudeEstimatePrompt:
          "Avant de calculer le nombre exact, entre quelles bornes se situe P95 pour ces 5 latences triées ?",
        magnitudeOptions: [
          {
            id: "M1",
            label: "Entre 9 000 ms et 11 500 ms (proche du pic à 12 000 ms par interpolation entre le 4e et le 5e élément)",
            isCorrect: true,
            feedback:
              "Ordre de grandeur cohérent : avec N=5, idx = 4 * 0.95 = 3.8, donc P95 interpole à 80 % du chemin entre 4 000 ms (indice 3) et 12 000 ms (indice 4)."
          },
          {
            id: "M2",
            label: "Autour de 3 000 ms (la valeur centrale de la série)",
            isCorrect: false,
            feedback:
              "3 000 ms est la médiane P50 (idx = 4 * 0.50 = 2). P95 cible la queue lente tout en haut de la distribution triée."
          },
          {
            id: "M3",
            label: "Autour de 4 400 ms (la moyenne arithmétique des 5 requêtes)",
            isCorrect: false,
            feedback:
              "4 400 ms est la moyenne (22 000 / 5), qui dilue le pic à 12 000 ms ; _percentile(..., 95) mesure justement l'extrémité lente sans la diluer."
          }
        ],
        numericPrompt:
          "Calcule la valeur exacte retournée par _percentile([1000.0, 2000.0, 3000.0, 4000.0, 12000.0], 95) en ms :",
        expectedNumber: 10400,
        tolerance: 1,
        unit: "ms",
        commonMistakes: [
          {
            wrongValue: 12000,
            tolerance: 1,
            feedback:
              "12 000 ms correspond à la méthode « nearest-rank » (arrondi au plafond) qui renvoie simplement le maximum sur 5 valeurs. _percentile() interpole linéairement avec idx = 3.8."
          },
          {
            wrongValue: 11400,
            tolerance: 1,
            feedback:
              "11 400 ms vient du calcul 0.95 * 12 000. Un percentile ne multiplie pas la valeur maximale par 0.95 : il interpole entre sorted_values[3] = 4000 et sorted_values[4] = 12000 avec frac = 0.8."
          },
          {
            wrongValue: 4400,
            tolerance: 1,
            feedback:
              "4 400 ms est la moyenne arithmétique. P95 doit rester situé entre le 4e (4 000) et le 5e (12 000) élément."
          },
          {
            wrongValue: 3000,
            tolerance: 1,
            feedback:
              "3 000 ms est la médiane P50 (p=50, idx=2). Pour p=95, idx vaut (5 - 1) * 0.95 = 3.8."
          }
        ],
        hints: [
          "Calcule d'abord idx = (5 - 1) * 0.95 = 3.8, d'où lo = 3, hi = 4 et frac = 0.8.",
          "Applique ensuite 4000 * (1 - 0.8) + 12000 * 0.8."
        ],
        solutionCommented:
          "N = 5 -> idx = (5 - 1) * 0.95 = 3.8\nlo = int(3.8) = 3 -> sorted_values[3] = 4000.0\nhi = min(4, 4) = 4 -> sorted_values[4] = 12000.0\nfrac = 3.8 - 3 = 0.8\nP95 = 4000.0 * 0.2 + 12000.0 * 0.8 = 800.0 + 9600.0 = 10400.0 ms.",
        whyStepQuestion:
          "Pourquoi utilise-t-on P50 et P95 plutôt que la moyenne des latences pour piloter l'exploitation d'un RAG ?"
      },

      spacedRecall: [
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Dans quel ordre strict classify_error_bucket() teste-t-elle les 5 causes racines ?",
          expectedKeyPoints: [
            "1. is_unanswerable -> wrong_abstention ou ok",
            "2. not retrieval.hit -> retrieval_miss",
            "3. judge.faithfulness < 0.7 -> hallucination",
            "4. judge.answer_relevance < 0.7 -> generation_error, sinon ok"
          ],
          modelAnswer:
            "1) is_unanswerable (wrong_abstention si correct_abstention=False, sinon ok) ; 2) not retrieval.hit -> retrieval_miss ; 3) faithfulness < 0.7 -> hallucination ; 4) answer_relevance < 0.7 -> generation_error ; 5) sinon ok."
        },
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Comment _resolve_targets() gère-t-elle les questions multi-pages et multi-documents du Golden Dataset ?",
          expectedKeyPoints: [
            "Fusionne (source_doc, expected_page), expected_pages et cross_doc_refs",
            "Retourne un set[tuple[str, int]] unique",
            "Reste vide pour les questions unanswerable (page=None)"
          ],
          modelAnswer:
            "_resolve_targets() agrège la page principale, la liste expected_pages et toutes les paires (ref.source_doc, p) issues de cross_doc_refs dans un seul set[tuple[str, int]]."
        },
        {
          cadence: "J+7",
          isBoundary: true,
          question:
            "Une réponse cite exactement [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 8] mais sa syntaxe est écrite (DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 8) avec des parenthèses. Que renvoie check_citations() et pourquoi ?",
          expectedKeyPoints: [
            "has_citations = False et matches_expected = False",
            "CITATION_PATTERN exige des crochets [ ... ]",
            "Limite d'une vérification purement déterministe par regex"
          ],
          modelAnswer:
            "check_citations() renvoie has_citations=False et matches_expected=False car CITATION_PATTERN recherche littéralement des crochets [...]; c'est la frontière entre contrôle syntaxique déterministe et évaluation sémantique."
        }
      ]
    }
  };

  var C09 = {
    id: "C09",
    theme: "4. Évaluation & Roadmap",
    title: "LLM-as-a-Judge, Résilience & Analyse v0",
    status: "implemented",
    statusLabel: "Implémenté (#131)",
    nature: "processus",
    objective:
      "Expliquer pourquoi l'évaluation sémantique exige un LLM juge à sortie structurée (JudgeResult, temperature=0.0), comment _call_with_retry résiste aux erreurs transitoires, comment eval_dashboard.py reste sûr contre le XSS, et lire le diagnostic réel eval_v0.",
    repoFiles: [
      "src/rag_sc26/eval_models.py",
      "src/rag_sc26/eval_judge.py",
      "src/rag_sc26/evaluate.py",
      "src/rag_sc26/eval_dashboard.py",
      "reports/eval_v0.json",
      "reports/eval_v0.md",
      "reports/dashboard_v0.html",
      "tests/test_eval.py",
      "src/rag_sc26/cli.py"
    ],

    diagnosticPrediction: {
      scenario:
        "Lors de la campagne complète eval_v0 sur 61 questions (retrieval + génération + juge = ~183 appels API Gemini en rafale), l'API renvoie une erreur HTTP 429 RESOURCE_EXHAUSTED à la 28e question. Sans protection, la boucle run_evaluation() perdrait toute la campagne.",
      prompt:
        "Comment réagit _call_with_retry(fn, max_retries=4, base_delay=4.0) face à cette erreur 429 vs face à une ValueError de schéma JSON invalide ?",
      options: [
        {
          id: "A",
          label:
            "Sur 429, _is_transient_error retourne True et _call_with_retry attend 4s, 8s, 16s, 32s ; sur ValueError, elle relance l'exception immédiatement sans attendre.",
          isCorrect: true,
          gapFeedback:
            "Exact : 429 et RESOURCE_EXHAUSTED figurent dans _TRANSIENT_MARKERS, déclenchant un backoff exponentiel base_delay * (2**attempt). Une erreur logique locale (ValueError) n'est pas transitoire et échoue tout de suite."
        },
        {
          id: "B",
          label:
            "Sur toute exception, _call_with_retry réessaie 4 fois toutes les 4 secondes fixes avant d'ignorer la question.",
          isCorrect: false,
          gapFeedback:
            "Le délai n'est ni fixe (c'est 4 * 2^attempt = 4s, 8s, 16s, 32s) ni appliqué aveuglément à toutes les exceptions, et après max_retries la fonction fait `raise` au lieu d'ignorer silencieusement."
        },
        {
          id: "C",
          label:
            "Elle sauvegarde un score par défaut de 0.5 et passe à la question suivante.",
          isCorrect: false,
          gapFeedback:
            "Inventer un score par défaut fausserait EvalReport ; _call_with_retry ne fabrique jamais de faux résultat."
        }
      ],
      observationReveal: {
        actualOutcome:
          "Grâce au backoff exponentiel et à la séparation en deux temps (judge_existing_report permet de re-juger un JSON déjà généré sans repayer retrieval+génération), la campagne eval_v0 complète sur 61 questions aboutit proprement : Faithfulness 100.0 %, Relevance 94.0 %, Abstention 100.0 %, ok=54, retrieval_miss=5, generation_error=2.",
        evidenceCodeOrMetric:
          "# src/rag_sc26/evaluate.py\n_TRANSIENT_MARKERS = (\"429\", \"503\", \"RESOURCE_EXHAUSTED\", \"UNAVAILABLE\", \"TIMEOUT\", \"CONNECTION\")\ndelay = base_delay * (2**attempt)  # 4s -> 8s -> 16s -> 32s\n# eval_v0 (61 Q) : Hit@5=90.9%, Recall@5=80.5%, Prec@5=34.5%, MRR=0.798, Cit=83.6%\n# Judge : Faithfulness=100.0%, Relevance=94.0%, Abstention=100.0%, P50=7285ms, P95=16105ms",
        coreTakeaway:
          "Une suite d'évaluation fiable combine un juge déterministe à schéma JSON contraint (temperature=0.0, JudgeResult), une résilience ciblée aux pannes transitoires et une génération de rapports sûre contre le XSS."
      }
    },

    coreBlocks: [
      {
        heading: "1. LLM-as-a-Judge structuré (JudgeResult, temperature=0.0)",
        body:
          "Deux bonnes réponses peuvent être formulées différemment, ce qui met en échec une comparaison exacte. judge_answer() confie donc l'évaluation sémantique à gemini-3.8-flash à temperature = 0.0, contraint par response_mime_type=\"application/json\" et response_schema=JudgeResult. Le juge note deux axes orthogonaux entre 0.0 et 1.0 : faithfulness (toutes les affirmations sont-elles soutenues par le contexte formaté ?) et answer_relevance (la réponse couvre-t-elle expected_answer ?), plus le booléen correct_abstention (uniquement pour unanswerable, sinon null). L'utilitaire judge_existing_report() permet en plus de re-juger un rapport --no-judge sauvegardé sans relancer le pipeline.",
        simplificationNote: {
          simplified:
            "Le LLM-as-a-Judge est présenté comme reproductible grâce à temperature=0.0 et au schéma Pydantic.",
          omitted:
            "Même à temperature=0.0, un modèle hébergé peut présenter une légère non-déterminisme matériel et reste sensible à la formulation de JUDGE_SYSTEM_PROMPT ou à des biais de longueur."
        }
      },
      {
        heading: "2. Résilience API et rendu HTML sûr contre les injections (XSS)",
        body:
          "L'orchestrateur evaluate.py protège chaque appel réseau (retrieve, generate_answer, judge_answer) via _call_with_retry(), qui distingue les pannes transitoires (_is_transient_error : TimeoutError, ConnectionError, OSError ou marqueurs 429, 503, RESOURCE_EXHAUSTED, UNAVAILABLE, TIMEOUT) des bugs de code locaux et applique un backoff exponentiel (4s, 8s, 16s, 32s). Côté restitution, eval_dashboard.py embarque les traces brutes dans un bloc JSON en neutralisant <, >, &, U+2028 et U+2029 (_safe_json_for_html), puis construit tout le DOM uniquement avec document.createElement, createElementNS et .textContent, sans jamais interpréter de balisage HTML brut issu des données."
      },
      {
        heading: "3. Lecture diagnostique complète de la campagne eval_v0 (61 Q)",
        body:
          "Les résultats de reports/eval_v0.json révèlent un profil très clair : sur 61 questions, 54 sont ok, 5 sont retrieval_miss (Q4, Q18, Q22, Q28, Q42) et 2 sont generation_error (Q10, Q37), avec 0 hallucination et 0 wrong_abstention. Les scores globaux affichent Faithfulness = 100.0 %, Abstention = 100.0 % et Answer Relevance = 94.0 %. Le maillon faible n'est donc pas la loyauté du générateur, mais le retrieval : Hit Rate@5 = 90.9 %, Recall@5 = 80.5 %, MRR = 0.798, Precision@5 = 34.5 % (65.5 % de bruit), Citations = 83.6 % (surtout 60.0 % en factual), et latence P50 = 7 285 ms / P95 = 16 105 ms."
      }
    ],

    glossary: [
      {
        term: "JudgeResult",
        definition:
          "Modèle Pydantic contraignant la sortie JSON du LLM juge : faithfulness (0..1), answer_relevance (0..1), correct_abstention (bool|None) et reasoning."
      },
      {
        term: "Orthogonalité Faithfulness / Relevance",
        definition:
          "Propriété permettant à une réponse d'être 100 % fidèle au contexte (faithfulness=1.0) tout en étant incomplète par rapport à la question (relevance=0.5, ex. Q10)."
      },
      {
        term: "Backoff exponentiel (_call_with_retry)",
        definition:
          "Stratégie d'attente doublant après chaque échec transitoire (4s, 8s, 16s, 32s) pour absorber un quota 429 sans saturer l'API."
      },
      {
        term: "Neutralisation JSON + Safe DOM (_safe_json_for_html)",
        definition:
          "Échappement de <, >, & en \\u003c/\\u003e/\\u0026 dans le JSON embarqué, combiné à un rendu exclusivement via .textContent pour bloquer toute injection XSS."
      },
      {
        term: "judge_existing_report()",
        definition:
          "Fonction de evaluate.py qui applique le LLM juge a posteriori sur un rapport eval_<version>-no-judge.json déjà collecté."
      }
    ],

    analogy: {
      difficultyNote:
        "Il est difficile de concevoir qu'un second LLM puisse évaluer objectivement le premier, et de comprendre pourquoi faithfulness=100 % coexiste avec des réponses incomplètes.",
      sourceDomain:
        "Un auditeur externe indépendant qui note une copie d'examen à livre ouvert selon une grille à deux colonnes séparées.",
      mappings: [
        {
          analogue: "Grille officielle imposée à l'auditeur (cases numériques + commentaire)",
          target: "response_schema=JudgeResult et temperature=0.0"
        },
        {
          analogue: "Colonne 1 : « L'élève n'a rien inventé hors des feuilles fournies »",
          target: "faithfulness (0.0 à 1.0)"
        },
        {
          analogue: "Colonne 2 : « L'élève a couvert toute la question posée »",
          target: "answer_relevance (0.0 à 1.0)"
        },
        {
          analogue: "Enveloppe scellée + copie lue comme texte brut sans exécuter de macros",
          target: "_safe_json_for_html() + rendu DOM par .textContent"
        }
      ],
      breaksAt: [
        "L'auditeur humain ne peut pas être re-convoqué gratuitement uniquement sur la copie archivée avec la même grille sans biais de fatigue ; judge_existing_report() rejoue instantanément la phase de notation sur eval_v0-no-judge.json.",
        "L'auditeur humain fait confiance à sa lecture, alors qu'un dashboard web ouvert avec des traces contenant des extraits PDF bruts pourrait exécuter un script malveillant (XSS) sans _safe_json_for_html() et .textContent."
      ],
      checkQuestion: {
        question:
          "Dans eval_v0, pourquoi Faithfulness vaut-elle 100.0 % alors que Answer Relevance vaut 94.0 % et qu'il y a 2 generation_error ?",
        options: [
          {
            id: "A",
            label:
              "Parce que sur Q10 et Q37 le chatbot est resté 100 % fidèle aux chunks fournis (sans halluciner), mais ces chunks ne contenaient qu'une partie de la réponse attendue.",
            isCorrect: true,
            feedback:
              "Exact : Faithfulness et Answer Relevance sont deux axes orthogonaux. Ne pas inventer maintient faithfulness=1.0, tandis que la réponse partielle fait baisser answer_relevance sous 0.7."
          },
          {
            id: "B",
            label:
              "Parce que le juge n'a pas évalué les questions multi_hop dans Faithfulness.",
            isCorrect: false,
            feedback:
              "Le juge note faithfulness sur les 61 questions (y compris les 12 multi_hop qui obtiennent toutes 100.0 % de faithfulness dans eval_v0)."
          },
          {
            id: "C",
            label:
              "Parce que generation_error correspond à des réponses contenant des fautes d'orthographe.",
            isCorrect: false,
            feedback:
              "generation_error est déclenché strictement par judge.answer_relevance < 0.7 après Hit=True et faithfulness >= 0.7."
          }
        ]
      }
    },

    boundary: {
      variedExamples: [
        {
          context: "Diagnostic de panne réseau vs panne logique dans evaluate.py",
          scenario:
            "Une erreur 503 UNAVAILABLE déclenche _call_with_retry() (attente 4s, puis 8s) et réussit au 3e essai ; en revanche, un fichier golden_dataset.json mal typé lève immédiatement ValidationError sans retry.",
          essentialTraits:
            "Filtrage par _is_transient_error(), backoff exponentiel, propagation immédiate des erreurs non transitoires.",
          surfaceTraits:
            "Le code exact 503 vs 429 ou le nombre précis de tentatives avant succès."
        },
        {
          context: "Protection XSS dans eval_dashboard.py (test_eval_dashboard_xss_escaping_and_safe_dom)",
          scenario:
            "Une trace contenant la charge « </script><img src=x onerror=alert(1)> » est injectée dans un EvalReport. _safe_json_for_html() encode < et > en \\u003c / \\u003e et le script client affiche la chaîne littéralement via .textContent.",
          essentialTraits:
            "Double défense : neutralisation de fermeture de balise dans le JSON embarqué + création de nœuds DOM via createElement/textContent.",
          surfaceTraits:
            "La forme précise du payload XSS utilisé dans le test unitaire."
        }
      ],
      typicalCase:
        "Campagne eval_v0 complète : 61 questions jugées, 54 ok, 5 retrieval_miss, 2 generation_error, Faithfulness 100.0 %, dashboard HTML généré sans alerte XSS.",
      limitCase:
        "Re-notation sur traces existantes via judge_existing_report() : permet de passer de eval_v0-no-judge.json à eval_v0.json en recalculant error_breakdown et summary sans ré-exécuter retrieve() ni generate_answer().",
      closeCounterExample: {
        caseText:
          "Utiliser _safe_json_for_html() sur le JSON embarqué, puis injecter ensuite item.answer dans le DOM par concatenation de chaîne HTML non échappée.",
        failedCriterion:
          "Critère Safe DOM de eval_dashboard.py : échapper le JSON protège la balise <script id=\"eval-data\">, mais si le code JS ré-interprète ensuite la chaîne comme du HTML au lieu d'utiliser .textContent, la vulnérabilité XSS réapparaît à l'affichage."
      },
      oneSentenceDefinition:
        "L'évaluation complète couple un LLM juge structuré à température nulle (JudgeResult), un retry exponentiel sur pannes transitoires et un dashboard DOM sûr contre le XSS pour imputer précisément les échecs de v0."
    },

    misconceptions: [
      {
        myth: "« Avec 100.0 % de Faithfulness et 100.0 % d'Abstention dans eval_v0, le RAG v0 est déjà optimal. »",
        whySeductive:
          "Trois indicateurs clés affichent 100 % ou 94 % : aucune hallucination n'a été détectée sur 61 questions.",
        whereItBreaks:
          "Dans reports/eval_v0.md, Hit Rate@5 n'est que de 90.9 % (5 retrieval_miss), Precision@5 vaut 34.5 % (65.5 % de bruit), Citations en factual chutent à 60.0 % et la latence P95 atteint 16.1 secondes.",
        mechanism:
          "La fidélité élevée prouve que le prompt système contient bien les hallucinations, mais elle ne compense ni les pages manquées par le retriever ni le bruit envoyé dans le contexte."
      },
      {
        myth: "« Il suffit de mettre temperature = 0.0 pour qu'un LLM juge renvoie toujours du JSON valide sans response_schema. »",
        whySeductive:
          "temperature=0.0 rend le modèle déterministe, donc on pense qu'il suivra docilement une consigne « réponds en JSON ».",
        whereItBreaks:
          "Sans response_mime_type=\"application/json\" et response_schema=JudgeResult, les LLMs encadrent souvent le JSON de balises Markdown ```json ... ``` ou renomment un champ, faisant échouer JudgeResult.model_validate_json().",
        mechanism:
          "Le paramètre response_schema active le décodage contraint côté API Gemini, garantissant les clés et bornes (0.0..1.0) attendues par Pydantic."
      }
    ],

    tradeoffs: {
      lifecycleRole:
        "Étape 8 (#131) : ferme la boucle d'évaluation sur 61 questions et produit reports/eval_v0.{json,md} et reports/dashboard_v0.html qui pilotent la feuille de route #132.",
      gained:
        "Mesure sémantique (Faithfulness, Relevance, Abstention), séparation nette des 5 causes racines, résilience aux quotas 429/503 et rapports interactifs hors-ligne sûrs (XSS-safe).",
      paid:
        "Coût et durée d'un appel juge supplémentaire par question (~61 appels JSON), sensibilité potentielle aux formulations de JUDGE_SYSTEM_PROMPT et dépendance aux clés API pour relancer le juge.",
      breaksOutsideBounds:
        "Si une question génère un quota 429 persistant au-delà de 4 retries (60s cumulées), l'évaluation s'arrête ; si un seul bucket est lu sans regarder Precision@5 (34.5 %) ni MRR (0.798), on sous-estime le potentiel de gain du reranking.",
      repoAnchors: [
        {
          file: "src/rag_sc26/eval_judge.py",
          symbol: "judge_answer, JUDGE_SYSTEM_PROMPT",
          detail: "Appelle gemini-3.8-flash à temperature=0.0 avec response_schema=JudgeResult."
        },
        {
          file: "src/rag_sc26/evaluate.py",
          symbol: "_is_transient_error, _call_with_retry, judge_existing_report",
          detail: "Backoff exponentiel (4s..32s) et re-notation sur JSON existant."
        },
        {
          file: "src/rag_sc26/eval_dashboard.py",
          symbol: "_safe_json_for_html, render_dashboard_html",
          detail: "Échappe le JSON et construit tout le DOM via createElement/textContent."
        }
      ]
    },

    visualization: {
      id: "viz-c09",
      title: "Explorateur eval_v0 (61 Q), Backoff Exponentiel & Sûreté XSS",
      objective:
        "Filtrer les résultats réels de eval_v0 par catégorie (factual..unanswerable) et par error_bucket (ok:54, retrieval_miss:5, generation_error:2), simuler une rafale 429 (4s->8s->16s->32s) et comparer l'échappement sûr vs non sûr.",
      predictPrompt:
        "Avant de filtrer sur la catégorie factual dans eval_v0 : quelle métrique y est nettement plus basse que dans field ou multi_hop ?"
    },

    quiz: {
      hingeQuestion: {
        question:
          "En observant le tableau de bord eval_v0 (61 questions : Faithfulness 100.0 %, Abstention 100.0 %, Hit@5 90.9 %, Precision@5 34.5 %, Citations 83.6 %, 5 retrieval_miss, 2 generation_error), quelle conclusion d'ingénierie est exacte ?",
        options: [
          {
            id: "A",
            label:
              "Le générateur est déjà fidèle et sait s'abstenir ; la priorité est de corriger les 5 retrieval_miss, remonter MRR (0.798) et réduire les 65.5 % de bruit.",
            isCorrect: true,
            misconceptionTag: "diagnostic-juste-v0",
            feedback:
              "Exact : 0 hallucination et 0 wrong_abstention montrent que le prompt d'ancrage fonctionne. Les pertes viennent du retrieval (5 misses, Precision@5=34.5 %, Q10/Q37 incomplets) et du format de citation en factual (60 %)."
          },
          {
            id: "B",
            label:
              "Il faut avant tout réduire les hallucinations en baissant temperature de 0.1 à 0.0.",
            isCorrect: false,
            misconceptionTag: "optimisation-fausse-cible",
            feedback:
              "Faithfulness vaut déjà 100.0 % et error_breakdown compte 0 hallucination. Baisser temperature de 0.1 à 0.0 ne résoudra aucun des 5 retrieval_miss."
          },
          {
            id: "C",
            label:
              "L'abstention à 100.0 % prouve que le modèle refuse trop souvent de répondre aux questions répondables.",
            isCorrect: false,
            misconceptionTag: "confusion-abstention",
            feedback:
              "abstention_accuracy n'est agrégée que sur les 6 questions unanswerable (où l'abstention est attendue), et Answer Relevance atteint 94.0 % sur l'ensemble."
          },
          {
            id: "D",
            label:
              "Precision@5 à 34.5 % signifie que 65.5 % des réponses finales sont fausses.",
            isCorrect: false,
            misconceptionTag: "confusion-precision-accuracy",
            feedback:
              "Precision@5 mesure la part des 5 chunks du contexte qui viennent de la page cible (bruit d'entrée), et non la justesse des réponses finales (54/61 ok)."
          }
        ]
      },

      activeExercise: {
        type: "primm",
        title: "PRIMM — Prédire le comportement de _call_with_retry() et _safe_json_for_html()",
        prompt:
          "Observe l'extrait réel de src/rag_sc26/evaluate.py ci-dessous et prédis ce que va faire _call_with_retry lors de deux exceptions successives.",
        codeOrSetup:
          "_TRANSIENT_MARKERS = (\"429\", \"503\", \"RESOURCE_EXHAUSTED\", \"UNAVAILABLE\", \"TIMEOUT\", \"CONNECTION\")\n\ndef _is_transient_error(exc: Exception) -> bool:\n    if isinstance(exc, (TimeoutError, ConnectionError, OSError)):\n        return True\n    return any(m in str(exc).upper() for m in _TRANSIENT_MARKERS)\n\n# Appel : _call_with_retry(fn, max_retries=4, base_delay=4.0)\n# Essai 0 -> lève RuntimeError(\"API 429 RESOURCE_EXHAUSTED\")\n# Essai 1 -> lève ValidationError(\"bad field\")",
        options: [
          {
            id: "R1",
            label:
              "Après l'essai 0, la boucle attend 4.0s puis lance l'essai 1 ; à l'essai 1, ValidationError n'est pas transitoire et est immédiatement relancée sans nouveau sleep.",
            isCorrect: true,
            feedback:
              "Prédiction exacte : '429' matche _TRANSIENT_MARKERS donc attempt=0 dort 4.0 * 2^0 = 4.0s. À attempt=1, ValidationError ne matche ni les types réseau ni les marqueurs, donc `not _is_transient_error(exc)` provoque un `raise` immédiat."
          },
          {
            id: "R2",
            label:
              "La boucle attend 4.0s après l'essai 0, puis 8.0s après l'essai 1 car max_retries=4 n'est pas encore atteint.",
            isCorrect: false,
            feedback:
              "La condition d'arrêt dans evaluate.py est `if attempt >= max_retries or not _is_transient_error(exc): raise`. Une erreur non transitoire interrompt immédiatement les retries."
          },
          {
            id: "R3",
            label:
              "Dès l'essai 0, RuntimeError n'est pas dans (TimeoutError, ConnectionError, OSError), donc aucune attente n'a lieu.",
            isCorrect: false,
            feedback:
              "Après le test isinstance, _is_transient_error inspecte str(exc).upper() contre _TRANSIENT_MARKERS : '429' et 'RESOURCE_EXHAUSTED' sont bien détectés."
          }
        ],
        hints: [
          "Vérifie les deux conditions de _is_transient_error() : type d'exception OU présence d'un marqueur dans str(exc).upper().",
          "Regarde ensuite la condition de sortie dans _call_with_retry : `if attempt >= max_retries or not _is_transient_error(exc): raise`."
        ],
        solutionCommented:
          "Trace exacte :\n1) attempt=0 : fn() lève RuntimeError('API 429 RESOURCE_EXHAUSTED'). _is_transient_error -> True. attempt < 4 -> delay = 4.0 * (2**0) = 4.0s -> time.sleep(4.0).\n2) attempt=1 : fn() lève ValidationError('bad field'). _is_transient_error -> False. La condition `not _is_transient_error(exc)` est vraie -> `raise` immédiat.\nTotal dormi : 4.0 secondes (jamais 8s/16s/32s pour une erreur de schéma).",
        whyStepQuestion:
          "Pourquoi ne faut-il PAS relancer avec backoff une erreur de validation Pydantic (ValidationError) ou de syntaxe alors qu'on relance une erreur 429 ?",
        modifyVisualPrompt:
          "Dans l'onglet Visualiser (viz-c09), déclenche la simulation de rafale 429 pour voir la chronologie 4s -> 8s -> 16s -> 32s et filtre les résultats eval_v0 sur factual."
      },

      spacedRecall: [
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quels sont les 3 champs de score dans JudgeResult et pourquoi le juge utilise-t-il temperature = 0.0 ?",
          expectedKeyPoints: [
            "faithfulness (0..1), answer_relevance (0..1), correct_abstention (bool|None)",
            "temperature = 0.0 pour maximiser la reproductibilité de la notation",
            "response_schema = JudgeResult pour garantir un JSON valide"
          ],
          modelAnswer:
            "JudgeResult contient faithfulness, answer_relevance et correct_abstention (plus reasoning). temperature=0.0 et response_schema=JudgeResult assurent une notation JSON stricte et reproductible."
        },
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quels sont les chiffres clés de reports/eval_v0.json sur 61 questions (Hit@5, Recall@5, Precision@5, MRR, Faithfulness, Abstention, P95, buckets) ?",
          expectedKeyPoints: [
            "Hit@5 90.9 %, Recall@5 80.5 %, Precision@5 34.5 %, MRR 0.798",
            "Faithfulness 100.0 %, Relevance 94.0 %, Abstention 100.0 %",
            "P95 = 16 105 ms ; buckets : ok=54, retrieval_miss=5, generation_error=2"
          ],
          modelAnswer:
            "Sur 61 questions : Hit@5 90.9 %, Recall@5 80.5 %, Precision@5 34.5 %, MRR 0.798, Citations 83.6 %, Faithfulness 100.0 %, Relevance 94.0 %, Abstention 100.0 %, P50 7285 ms / P95 16105 ms, avec 54 ok, 5 retrieval_miss et 2 generation_error."
        },
        {
          cadence: "J+7",
          isBoundary: true,
          question:
            "Pourquoi _safe_json_for_html() seul ne suffit-il pas à garantir la sûreté XSS si le script client affiche les réponses de traces dans le navigateur ?",
          expectedKeyPoints: [
            "_safe_json_for_html empêche l'évasion hors de la balise <script type='application/json'>",
            "L'affichage dans le DOM doit aussi utiliser document.createElement et .textContent",
            "Éviter toute insertion HTML brute à partir des données JSON parsées"
          ],
          modelAnswer:
            "_safe_json_for_html() neutralise </script> dans le JSON brut embarqué, mais une fois JSON.parse() exécuté, la chaîne redevient '<img...>' : il faut donc imperativement l'assigner via .textContent et jamais comme balisage HTML."
        }
      ]
    }
  };

  var C10 = {
    id: "C10",
    theme: "4. Évaluation & Roadmap",
    title: "Axes d'Optimisation A/B & Agent IA Outillé",
    status: "roadmap",
    statusLabel: "Challenge / Feuille de route (#132–#133)",
    nature: "arbitrage",
    objective:
      "Arbitrer quels axes de la feuille de route #132 (Docling, embeddings GPU, Contextual Retrieval, BM25+RRF, Cross-Encoder) et #133 (Agent outillé) ciblent réellement les défauts mesurés dans eval_v0, sans confondre ces pistes futures avec le code déjà implémenté.",
    repoFiles: [
      "colab/CHALLENGES.md",
      "README.md",
      "src/rag_sc26/eval_dashboard.py",
      "reports/dashboard_v0.html"
    ],

    diagnosticPrediction: {
      scenario:
        "Attention à l'état réel du dépôt : les défis de colab/CHALLENGES.md et les tâches #132–#133 du README (Docling, BAAI/bge-m3, BM25+RRF, BAAI/bge-reranker-v2-m3, Agent outillé) sont une FEUILLE DE ROUTE non encore implémentée dans src/rag_sc26/. Dans eval_v0, on observe : 5 retrieval_miss (dont Q28 sur un tableau de seuils et Q4/Q22 sur Hardware p. 1-2), Precision@5 = 34.5 %, MRR = 0.798, et 2 generation_error sur des questions multi_hop.",
      prompt:
        "Quel levier cible directement le problème « Precision@5 = 34.5 % et bons chunks enfouis aux rangs 2–5 (MRR = 0.798) » sans remplacer le parseur PDF ?",
      options: [
        {
          id: "A",
          label:
            "Le Challenge 3 / Axe 4 (#132, non implémenté) : récupérer un top-20 large puis le réordonner en top-5 avec un Cross-Encoder (ex. BAAI/bge-reranker-v2-m3).",
          isCorrect: true,
          gapFeedback:
            "Exact : un Cross-Encoder évalue conjointement chaque paire (question, chunk) pour remonter les vrais hits au rang 1 (gain direct sur MRR et Precision@5), au prix d'une latence GPU/inférence additionnelle."
        },
        {
          id: "B",
          label:
            "Le passage à Docling (Challenge 2, déjà implémenté dans src/rag_sc26/ingest.py) pour réordonner les top-5 existants.",
          isCorrect: false,
          gapFeedback:
            "Double erreur : 1) Docling n'est PAS implémenté dans src/rag_sc26/ (c'est PyMuPDF qui tourne en v0) ; 2) Docling améliore le parsing amont des tableaux/titres (ex. Q28), il ne réordonne pas un top-20."
        },
        {
          id: "C",
          label:
            "Remplacer SYSTEM_PROMPT par un agent autonome #133 qui exécute du code Python, car le générateur v0 hallucine trop.",
          isCorrect: false,
          gapFeedback:
            "eval_v0 affiche 0 hallucination (Faithfulness = 100.0 %). Un agent outillé (#133, feuille de route) répond à des requêtes multi-étapes/calcul, pas au bruit d'un classement top-5."
        }
      ],
      observationReveal: {
        actualOutcome:
          "Dans src/rag_sc26/eval_dashboard.py (_build_recommendations), le dashboard v0 génère déjà automatiquement des recommandations à partir des chiffres réels : Axe 4 Reranking pour les 65.5 % de bruit et les hits hors rang 1, Axes 1–3 (Docling + BM25+RRF) pour les 5 retrieval_miss. Tout #132 et #133 reste à implémenter et à valider en A/B test isolé.",
        evidenceCodeOrMetric:
          "# Etat réel dans src/rag_sc26/ : v0 + #131 implémentés.\n# Feuille de route NON implémentée dans src/ :\n# - colab/CHALLENGES.md : GPU T4 (BAAI/bge-m3, intfloat/multilingual-e5-base), Docling, BAAI/bge-reranker-v2-m3\n# - README.md #132 : Optimisation A/B v0 -> v5 (Docling, Contextual Retrieval, BM25+RRF, Reranking)\n# - README.md #133 : Couche Agent IA outillé + tests de robustesse",
        coreTakeaway:
          "Optimiser un RAG consiste à mapper chaque symptôme mesuré (eval_v0) vers un seul axe hypothétique (#132 ou #133), puis à prouver le gain A/B sur le Golden Dataset en acceptant son coût en latence et complexité."
      }
    },

    coreBlocks: [
      {
        heading: "1. Statut réel du dépôt : distinguer v0/#131 de la feuille de route #132–#133",
        body:
          "Règle d'honnêteté technique absolue : seuls le pipeline baseline v0 (#130) et la suite d'évaluation (#131) sont implémentés dans src/rag_sc26/. Les améliorations décrites dans colab/CHALLENGES.md et README.md (#132 : Docling, Contextual Retrieval, recherche hybride BM25+RRF, Cross-Encoder BAAI/bge-reranker-v2-m3, embeddings GPU T4 BAAI/bge-m3 ou intfloat/multilingual-e5-base ; et #133 : couche Agent IA outillé et tests de robustesse) sont des chantiers futurs non présents dans src/. La fonction _build_recommendations() de eval_dashboard.py ne les exécute pas : elle lit les métriques v0 pour orienter l'expérimentation."
      },
      {
        heading: "2. Arbitrer les 4 axes d'optimisation A/B (#132) face aux faiblesses de v0",
        body:
          "Chaque axe de #132 cible un défaut précis de eval_v0 avec un coût propre. Challenge 2 (Docling vs PyMuPDF) préserve tableaux Markdown et hiérarchie des titres : il cible les retrieval_miss de table_numeric (Q28) au prix d'une ingestion lourde sur GPU. Contextual Retrieval et BM25+RRF ciblent les 5 retrieval_miss et les termes exacts (ex. hpc-workspace, mini-PC, noms de métriques) que l'embedding dense dilue, en ajoutant un index lexical. Enfin, le Cross-Encoder (Challenge 3 : BAAI/bge-reranker-v2-m3 de top-20 vers top-5) attaque Precision@5 (34.5 %) et MRR (0.798), en payant une inférence par paire.",
        simplificationNote: {
          simplified:
            "Chaque axe #132 est associé à un symptôme principal de eval_v0.",
          omitted:
            "En pratique, les axes interagissent (ex. un meilleur parsing Docling modifie la taille des chunks et donc aussi le comportement du reranker), d'où la règle A/B d'une seule variable changée par version v1..v5."
        }
      },
      {
        heading: "3. Quand passer du RAG statique à l'Agent IA outillé (#133)",
        body:
          "Le pipeline v0 suit un graphe fixe en une passe : retrieve(k=5) puis generate_answer(). Sur les questions multi_hop comme Q10 (qui exige ClusterCockpit pp. 6-7 ET Hardware Architecture pp. 1-2), un seul appel top-5 peut être saturé par le premier PDF et échouer sur le second (generation_error). La future couche Agent IA (#133, non implémentée) remplace cette passe unique par une boucle outillée (rechercher, inspecter une page précise, reformuler une sous-requête manquante). Le gain en complétude se paie en latence multipliée, budget tokens imprévisible, risques de boucle infinie et besoin de tests de robustesse."
      }
    ],

    glossary: [
      {
        term: "Protocole A/B isolé (v0 -> v5)",
        definition:
          "Méthode consistant à modifier un seul axe dans Settings/pipeline, ré-exécuter le Golden Dataset (61 Q) et comparer les métriques à eval_v0."
      },
      {
        term: "Docling (Roadmap #132, non implémenté)",
        definition:
          "Parseur structuré envisagé dans Challenge 2 pour exporter tableaux et titres en Markdown, en remplacement ou comparaison de PyMuPDF."
      },
      {
        term: "BM25 + RRF (Roadmap #132, non implémenté)",
        definition:
          "Combinaison d'une recherche lexicale exacte (BM25) et dense (cosinus) fusionnée par Reciprocal Rank Fusion."
      },
      {
        term: "Cross-Encoder Reranker (Roadmap #132, non implémenté)",
        definition:
          "Modèle (ex. BAAI/bge-reranker-v2-m3) encodant conjointement (question, chunk) pour réordonner top-20 vers top-5, plus précis mais plus lent qu'un bi-encoder."
      },
      {
        term: "Agent IA outillé (Roadmap #133, non implémenté)",
        definition:
          "Architecture itérative où le LLM appelle des outils de recherche/lecture en plusieurs tours jusqu'à réunir toutes les preuves."
      }
    ],

    analogy: {
      difficultyNote:
        "Face à une liste de techniques modernes (Docling, BGE-M3, BM25, Reranker, Agent), la tentation est grande d'empiler toutes les briques d'un coup.",
      sourceDomain:
        "La mise au point d'une voiture de course sur circuit à partir des relevés de télémétrie d'un tour de référence (v0).",
      mappings: [
        {
          analogue: "Tour de référence chronométré avec capteurs sur chaque virage",
          target: "Campagne eval_v0 (61 Q) + error_breakdown + rangs"
        },
        {
          analogue: "Changer uniquement les pneus avant puis re-chronométrer le même circuit",
          target: "Test A/B d'un seul axe (#132 v0 -> v1) sur le Golden Dataset"
        },
        {
          analogue: "Boîte à outils du pilote pouvant s'arrêter ajuster ses réglages en course",
          target: "Boucle itérative d'un Agent IA outillé (#133)"
        },
        {
          analogue: "Poids supplémentaire ou temps d'arrêt au stand",
          target: "Surcoût de latence (ms), VRAM GPU T4 et complexité opérationnelle"
        }
      ],
      breaksAt: [
        "Sur un circuit réel, changer les pneus et le moteur ensemble empêche juste de mesurer l'effet séparé ; dans un RAG, changer simultanément parseur et taille de chunk rend l'index ChromaDB (sc26_v0) incompatible et fausse même les comparaisons de métriques.",
        "Une voiture suit un tracé déterministe ; un Agent IA (#133) décide lui-même du nombre d'appels d'outils, introduisant une variabilité non bornée de latence P95 et de coût tokens."
      ],
      checkQuestion: {
        question:
          "Pourquoi est-il indispensable d'avoir d'abord figé eval_v0 (#131) avant d'implémenter un seul axe de colab/CHALLENGES.md (#132) ?",
        options: [
          {
            id: "A",
            label:
              "Sans baseline mesurée et sans modification d'un seul facteur à la fois, impossible de prouver qu'un axe (ex. Docling ou Reranker) améliore réellement Recall@5 ou MRR plutôt que de masquer une régression.",
            isCorrect: true,
            feedback:
              "Exact : Settings centralisé (config.py) et eval_v0 forment le témoin A de l'expérience A/B. Chaque nouvelle version v1..v5 doit démontrer un gain mesurable face au surcoût payé."
          },
          {
            id: "B",
            label:
              "Parce que Docling et BAAI/bge-reranker-v2-m3 exigent eval_v0.json en entrée pour s'exécuter.",
            isCorrect: false,
            feedback:
              "eval_v0.json est un rapport de sortie d'évaluation, pas une donnée d'entrée de Docling ou d'un Cross-Encoder."
          },
          {
            id: "C",
            label:
              "Parce que si eval_v0 dépasse 90 % de Hit Rate, la feuille de route #132 devient automatiquement inutile.",
            isCorrect: false,
            feedback:
              "Même avec 90.9 % de Hit Rate@5, eval_v0 montre 65.5 % de bruit (Precision@5=34.5 %), 5 retrieval_miss et un P95 à 16.1 s — d'où l'utilité ciblée des axes #132."
          }
        ]
      }
    },

    boundary: {
      variedExamples: [
        {
          context: "Arbitrage sur retrieval_miss de tableau (Q28 — ClusterCockpit p. 13)",
          scenario:
            "Q28 demande 3 seuils d'occupation disque (normal, caution, alerte) issus d'un tableau ; PyMuPDF casse l'alignement tabulaire et seul 680 Go est retrouvé. L'axe ciblé est Challenge 2 (#132 : Docling Markdown), au coût d'une extraction plus lente sur GPU.",
          essentialTraits:
            "Lien causal diagnostic (perte structure tableau) -> hypothèse ciblée (parseur structuré) -> coût assumé (temps d'ingestion).",
          surfaceTraits:
            "Les valeurs numériques 680 Go / 755 Go ou le nom du fichier ClusterCockpit."
        },
        {
          context: "Arbitrage sur requête multi_hop cross-doc (Q10 — CC + Hardware)",
          scenario:
            "Un seul retrieve(k=5) est saturé par ClusterCockpit et ne ramène aucune page de Hardware Architecture (generation_error). Un futur Agent outillé (#133) pourrait lancer une seconde recherche ciblée sur l'architecture matérielle après avoir trouvé router.segfault.",
          essentialTraits:
            "Limitation intrinsèque d'une requête vectorielle unique (single-shot) vs boucle adaptative multi-tours avec outils, au coût de la latence et du contrôle.",
          surfaceTraits:
            "L'exemple spécifique du routeur router.segfault et des 2 interfaces LAN."
        }
      ],
      typicalCase:
        "Tester isolément Challenge 3 (Cross-Encoder BAAI/bge-reranker-v2-m3 top-20 -> top-5) sur GPU T4 Colab, puis mesurer l'évolution de Precision@5 (vs 34.5 %), MRR (vs 0.798) et latence P95 (vs 16 105 ms).",
      limitCase:
        "Changer en même temps Docling + bge-m3 + BM25+RRF + Reranker + prompt dans une seule « v1 » : même si le score global monte, il devient impossible de savoir quel composant apporte le gain et lequel ne fait qu'ajouter de la latence.",
      closeCounterExample: {
        caseText:
          "Présenter Docling, BM25+RRF ou l'Agent outillé (#132/#133) comme des fonctionnalités déjà actives dans src/rag_sc26/ lors d'une revue d'architecture.",
        failedCriterion:
          "Critère de fidélité au dépôt : dans src/rag_sc26/, seuls PyMuPDF (ingest.py), gemini-embedding-001 (index.py), ChromaDB cosinus (retrieve.py) et le pipeline single-shot (generate.py) sont implémentés."
      },
      oneSentenceDefinition:
        "L'optimisation A/B (#132–#133, feuille de route non encore implémentée) consiste à arbitrer un unique changement ciblé sur un bucket d'erreur de eval_v0 — parseur, hybride, reranker ou boucle agentique — et à vérifier son rapport gain/coût sur le Golden Dataset."
    },

    misconceptions: [
      {
        myth: "« Un Cross-Encoder peut remplacer l'index vectoriel ChromaDB sur tous les chunks pour obtenir un classement parfait. »",
        whySeductive:
          "Puisqu'un Cross-Encoder est plus précis qu'un bi-encoder sur des paires (question, chunk), il semble logique de l'appliquer à toute la base.",
        whereItBreaks:
          "Avec 270 chunks en v0 (et des milliers sur un vrai corpus), passer 270 paires dans BAAI/bge-reranker-v2-m3 à chaque question exploserait la latence requête.",
        mechanism:
          "Un bi-encoder pré-calcule les vecteurs des chunks une seule fois (index.py) pour filtrer en O(log N) via HNSW vers un top-20 ; le Cross-Encoder ne s'applique ensuite qu'aux 20 candidats retenus (architecture Retrieve & Rerank en deux étages)."
      },
      {
        myth: "« Un Agent IA outillé (#133) est toujours supérieur à un pipeline RAG linéaire (#130). »",
        whySeductive:
          "Les agents peuvent planifier et enchaîner plusieurs recherches, donc ils paraissent universellement meilleurs.",
        whereItBreaks:
          "Sur les 54 questions déjà « ok » en v0 (ex. Q1, Q3, ou les questions field à 100 % Hit Rate), un agent multi-tours multiplierait les appels LLM et ferait passer P50 bien au-delà de 7.3 s sans améliorer l'exactitude.",
        mechanism:
          "L'architecture agentique apporte de la flexibilité pour du multi_hop ou du calcul dynamique, au prix d'une hausse de latence, de coût tokens et de nouveaux modes d'échec (boucles, mauvais choix d'outil) nécessitant des tests de robustesse."
      }
    ],

    tradeoffs: {
      lifecycleRole:
        "Phase d'évolution continue post-#131 : s'appuie sur les recommandations de eval_dashboard.py et les spécifications de colab/CHALLENGES.md et README.md (#132–#133, non implémentés dans src/).",
      gained:
        "Feuille de route priorisée par preuve empirique : Docling/BM25 contre les 5 retrieval_miss, Cross-Encoder contre les 65.5 % de bruit et MRR=0.798, Agent outillé contre le multi_hop bloqué en single-shot.",
      paid:
        "Infra GPU Colab/locale (bge-m3, Docling, bge-reranker-v2-m3), latence de reranking ou multi-tours agentiques, et complexité de maintenance accrue par rapport à la baseline v0 légère.",
      breaksOutsideBounds:
        "Si on empile plusieurs axes sans protocole A/B isolé ou si on déploie un agent sans garde-fous (max_steps, tests de robustesse #133), la latence et la facture explosent sans garantie de progrès sur le Golden Dataset.",
      repoAnchors: [
        {
          file: "colab/CHALLENGES.md",
          symbol: "Challenge 1, Challenge 2 (Docling), Challenge 3 (bge-reranker-v2-m3)",
          detail: "Cahier des charges Colab GPU T4 non implémenté dans src/rag_sc26/."
        },
        {
          file: "README.md",
          symbol: "Feuille de route #132 & #133",
          detail: "Définit l'optimisation A/B v0->v5 et la couche Agent IA outillé comme étapes futures."
        },
        {
          file: "src/rag_sc26/eval_dashboard.py",
          symbol: "_build_recommendations, _compute_rank_distribution, _compute_source_breakdown",
          detail: "Génère automatiquement les pistes d'action chiffrées à partir des rapports eval_<version>.json."
        }
      ]
    },

    visualization: {
      id: "viz-c10",
      title: "Simulateur d'Arbitrage A/B (#132) & Trace Agent Outillé (#133 — Roadmap)",
      objective:
        "Activer les axes proposés (Docling, Contextual Retrieval, BM25+RRF, Cross-Encoder top-20->5) pour visualiser quels symptômes v0 chacun cible et quel coût il paie, puis comparer une trace single-shot v0 à une boucle Agent #133.",
      predictPrompt:
        "Avant d'activer un axe roadmap : lequel attaque les 65.5 % de bruit sans toucher à l'étape d'ingestion PDF ?"
    },

    quiz: {
      hingeQuestion: {
        question:
          "Un ingénieur veut améliorer la baseline v0 (Hit@5=90.9 %, Precision@5=34.5 %, MRR=0.798, Faithfulness=100.0 %, 5 retrieval_miss dont Q28 sur un tableau). Quelle décision respecte un véritable arbitrage A/B selon #132 ?",
        options: [
          {
            id: "A",
            label:
              "Conserver v0 comme témoin, n'activer qu'un seul axe (ex. Challenge 3 Cross-Encoder top-20->top-5 pour Precision@5/MRR, ou Challenge 2 Docling pour les tableaux), puis mesurer le delta sur les 61 questions.",
            isCorrect: true,
            misconceptionTag: "arbitrage-ab-rigoureux",
            feedback:
              "Exact : isoler un levier ciblé sur un symptôme mesuré et comparer au témoin eval_v0 permet d'attribuer causalement le gain et de vérifier le surcoût en latence P95."
          },
          {
            id: "B",
            label:
              "Implémenter d'un seul coup Docling, BAAI/bge-m3, BM25+RRF, le Cross-Encoder et un Agent outillé puis lancer 5 questions manuelles pour vérifier.",
            isCorrect: false,
            misconceptionTag: "big-bang-non-mesure",
            feedback:
              "Empiler 5 changements simultanés rend impossible d'identifier ce qui aide ou nuit, et 5 questions manuelles n'ont aucune valeur face aux 61 questions du Golden Dataset."
          },
          {
            id: "C",
            label:
              "Activer directement Docling dans src/rag_sc26/ car le README indique qu'il fait partie du système.",
            isCorrect: false,
            misconceptionTag: "confusion-implemented-roadmap",
            feedback:
              "Dans README.md et colab/CHALLENGES.md, Docling et #132/#133 sont explicitement listés comme feuille de route / challenge, pas comme code déjà intégré dans src/rag_sc26/."
          },
          {
            id: "D",
            label:
              "Réduire top_k de 5 à 1 afin de faire monter Precision@k à ~90 %.",
            isCorrect: false,
            misconceptionTag: "optimisation-locale-destructrice",
            feedback:
              "Passer à top_k=1 gonflerait Precision@1 sur quelques hits, mais ferait chuter Recall@1 sur toutes les questions multi_hop et multi-pages (ex. Q3, Q10) et augmenterait fortement retrieval_miss."
          }
        ]
      },

      activeExercise: {
        type: "parsons",
        title: "Parsons — Ordonner un protocole d'optimisation A/B (#132) sans étape piège",
        prompt:
          "Construis à droite la séquence valide d'une itération A/B rigoureuse (v0 -> v1) selon config.py, eval_dashboard.py et colab/CHALLENGES.md, en laissant l'étape piège dans la réserve.",
        codeOrSetup:
          "# Contexte : eval_v0 (61 Q) est disponible dans reports/eval_v0.json.\n# Objectif : tester un seul axe (ex. Challenge 3 Cross-Encoder top-20 -> top-5) proprement.",
        items: [
          {
            id: "P_DIAG",
            text: "1. Diagnostiquer les causes racines et rangs dans eval_v0 (ex. Precision@5=34.5 %, 5 retrieval_miss)."
          },
          {
            id: "P_HYP",
            text: "2. Isoler une seule hypothèse et un unique axe #132 ciblant ce défaut (ex. Cross-Encoder top-20 -> top-5)."
          },
          {
            id: "P_IMPL",
            text: "3. Prototyper l'axe isolé (ex. dans un notebook Colab ou une variante dédiée sans modifier le reste du pipeline)."
          },
          {
            id: "P_EVAL",
            text: "4. Exécuter la suite complète sur les 61 questions du Golden Dataset et calculer les métriques + P95."
          },
          {
            id: "P_COMPARE",
            text: "5. Arbitrer v1 vs v0 sur le compromis gain (MRR, Precision@5, Recall@5) / coût (latence P95, complexité)."
          },
          {
            id: "P_TRAP",
            text: "Changer simultanément chunk_size, Docling, le modèle d'embedding et SYSTEM_PROMPT avant de re-mesurer pour gagner du temps."
          }
        ],
        correctOrder: ["P_DIAG", "P_HYP", "P_IMPL", "P_EVAL", "P_COMPARE"],
        distractorId: "P_TRAP",
        hints: [
          "Une démarche A/B part toujours d'un diagnostic mesuré (eval_v0) avant de formuler une hypothèse unique.",
          "L'étape piège viole la règle fondamentale de config.py : « pouvoir changer un seul paramètre/axe sans toucher au reste »."
        ],
        solutionCommented:
          "Séquence valide : P_DIAG -> P_HYP -> P_IMPL -> P_EVAL -> P_COMPARE.\nLe distracteur P_TRAP est exclu : modifier quatre facteurs à la fois détruit la comparabilité causale et empêche de savoir quel axe justifie son coût de latence ou d'infrastructure.",
        whyStepQuestion:
          "Pourquoi l'étape P_COMPARE doit-elle évaluer simultanément le gain de métriques (Recall/MRR) et la latence P95 / complexité au lieu de ne garder que le score le plus haut ?"
      },

      spacedRecall: [
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quels sont les trois challenges décrits dans colab/CHALLENGES.md et sont-ils implémentés dans src/rag_sc26/ ?",
          expectedKeyPoints: [
            "Challenge 1 : embeddings locaux GPU T4 (BAAI/bge-m3, multilingual-e5-base) vs Gemini",
            "Challenge 2 : parsing avancé Docling vs PyMuPDF",
            "Challenge 3 : Reranking Cross-Encoder BAAI/bge-reranker-v2-m3 top-20 -> top-5",
            "Aucun des trois n'est implémenté dans src/rag_sc26/ (feuille de route #132)"
          ],
          modelAnswer:
            "Challenge 1 (embeddings locaux GPU T4), Challenge 2 (Docling vs PyMuPDF) et Challenge 3 (Cross-Encoder BAAI/bge-reranker-v2-m3 top-20->top-5) forment le cahier des charges roadmap #132 ; ils ne sont pas implémentés dans src/rag_sc26/."
        },
        {
          cadence: "J+2",
          isBoundary: false,
          question:
            "Quel défaut précis de eval_v0 motive chacun des trois groupes d'axes : Docling/BM25+RRF, Cross-Encoder Reranking et Agent outillé (#133) ?",
          expectedKeyPoints: [
            "Docling / BM25+RRF -> 5 retrieval_miss (tableaux et termes exacts)",
            "Cross-Encoder -> Precision@5=34.5 % (65.5 % bruit) et MRR=0.798",
            "Agent outillé (#133) -> questions multi_hop bloquées par une passe unique (ex. Q10)"
          ],
          modelAnswer:
            "Docling et BM25+RRF visent les 5 retrieval_miss (tableaux, termes exacts) ; le Cross-Encoder vise les 65.5 % de bruit et MRR=0.798 ; l'Agent outillé (#133) vise les requêtes multi_hop nécessitant plusieurs recherches ciblées."
        },
        {
          cadence: "J+7",
          isBoundary: true,
          question:
            "Pourquoi ne faut-il pas appliquer un Cross-Encoder sur l'intégralité des chunks de la base, et pourquoi un Agent outillé n'est-il pas souhaitable pour une question factuelle simple ?",
          expectedKeyPoints: [
            "Cross-Encoder sur toute la base = coût O(N) prohibitif à chaque requête (architecture en 2 étages nécessaire)",
            "Agent sur question simple = latence et tokens multipliés inutilement vs pipeline v0 déjà à 100 % faithfulness"
          ],
          modelAnswer:
            "Un Cross-Encoder évalue chaque paire (question, chunk) en temps réel : il doit suivre un filtrage HNSW top-20. De même, un Agent multi-tours dégraderait la latence sur les 54 questions déjà résolues en une passe par v0."
        }
      ]
    }
  };

  dashboard.registerConcepts([C06, C07, C08, C09, C10]);
})(typeof window !== "undefined" ? window : globalThis);
