(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard) {
    throw new Error("RAGDashboard must be initialized before concepts_part1.js");
  }

  var conceptsPart1 = [
    {
      id: "C01",
      theme: "1. Architecture & Ingestion",
      title: "Architecture RAG, Configuration & Contrats Typés",
      status: "implemented",
      statusLabel: "Implémenté (v0)",
      nature: "concept",
      objective:
        "Distinguer le pipeline d'indexation hors-ligne du pipeline de requête en ligne, situer la configuration centralisée Settings et tracer le passage des contrats Pydantic entre chaque module.",
      repoFiles: [
        "README.md",
        "pyproject.toml",
        "uv.lock",
        ".env.example",
        ".gitignore",
        "data/pdfs/.gitkeep",
        "src/rag_sc26/__init__.py",
        "src/rag_sc26/config.py",
        "src/rag_sc26/models.py",
        "src/rag_sc26/cli.py"
      ],

      diagnosticPrediction: {
        scenario:
          "Dans src/rag_sc26/config.py, tu modifies chunk_size_chars de 2400 à 1200 et chunk_overlap_chars de 360 à 180. Sans relancer la sous-commande ingest, tu exécutes immédiatement : uv run python -m rag_sc26.cli ask \"Quel compte système verrouille hpc-workspace ?\".",
        prompt:
          "Que va-t-il se passer sur les chunks récupérés et dans la GenerationTrace produite ?",
        options: [
          {
            id: "A",
            label:
              "La commande ask re-découpe automatiquement les PDF à 1200 caractères avant d'interroger ChromaDB.",
            isCorrect: false,
            gapFeedback:
              "La sous-commande ask dans cli.py n'appelle jamais load_pdfs ni chunk_pages : elle exécute uniquement retrieve() puis generate_answer(). Modifier Settings en mémoire ne recalcule pas les vecteurs déjà persistés dans chroma_db/."
          },
          {
            id: "B",
            label:
              "La requête récupère toujours les anciens chunks de ~2400 caractères déjà stockés dans sc26_v0, car Settings ne gouverne le chunking que lors de l'étape ingest.",
            isCorrect: true,
            gapFeedback:
              "Exact : le pipeline est scindé en deux phases disjointes. Le chunking et l'indexation vivent dans ingest ; ask lit uniquement la collection sc26_v0 persistée et applique uniquement top_k, embedding_model et generation_model."
          },
          {
            id: "C",
            label:
              "Pydantic lève une ValidationError dans RetrievedChunk car la longueur des textes stockés ne correspond plus à Settings.chunk_size_chars.",
            isCorrect: false,
            gapFeedback:
              "RetrievedChunk valide le typage structurel (chunk: Chunk, score: float), pas la cohérence historique avec Settings.chunk_size_chars. Une dérive silencieuse entre config.py et chroma_db/ reste donc possible sans ré-ingestion."
          }
        ],
        observationReveal: {
          actualOutcome:
            "cli.py ask appelle retrieve(args.question, settings, top_k=args.top_k) qui interroge sc26_v0 sur disque : les RetrievedChunk retournés conservent les textes et chunk_id issus du dernier ingest (270 chunks à 2400 caractères max).",
          evidenceCodeOrMetric:
            "cli.py :: elif args.command == 'ask':\n  chunks = retrieve(args.question, settings, top_k=args.top_k)\n  trace = generate_answer(args.question, chunks, settings)",
          coreTakeaway:
            "Un système RAG sépare l'ingestion hors-ligne (ingest) de l'inférence en ligne (ask/eval), reliées par des contrats Pydantic typés (models.py) et une configuration unique (Settings) pour rendre les campagnes A/B comparables."
        }
      },

      coreBlocks: [
        {
          heading: "Séparation ingest / ask et configuration centralisée (Settings)",
          body:
            "Dans rag_sc26, cli.py orchestre trois commandes distinctes : ingest (hors-ligne : load_pdfs, chunk_pages, index_chunks), ask (en ligne : retrieve, generate_answer) et eval (campagne complète sur le jeu de test). Toutes lisent une instance de Settings définie dans config.py. Centraliser ici les chemins (pdfs_dir, chroma_dir, traces_dir), les modèles (gemini-embedding-001, gemini-3.8-flash), les bornes de découpage (chunk_size_chars=2400, chunk_overlap_chars=360) et les paramètres d'inférence (top_k=5, temperature=0.1) permet de faire varier un seul levier entre v0 et les versions futures (#132) sans modifier la logique métier. L'environnement reproductible repose aussi sur pyproject.toml, uv.lock et .env.example (qui déclare uniquement le nom GEMINI_API_KEY, tandis que .gitignore exclut .env, chroma_db/ et les PDF bruts).",
          simplificationNote: {
            simplified:
              "Settings est présentée ici comme une source statique unique de paramètres.",
            omitted:
              "En CLI, --top-k sur ask ou eval et --version sur eval surchargent localement certains champs à l'exécution sans réécrire config.py."
          }
        },
        {
          heading: "Contrats typés Pydantic entre les briques (models.py)",
          body:
            "Chaque module échange des objets Pydantic validés au lieu de dictionnaires anonymes : DocumentPage(source, page, text) sort de l'ingestion, Chunk(chunk_id, source, page, chunk_index, text) sort du chunking, RetrievedChunk(chunk, score) sort du retrieval, et GenerationTrace(question, retrieved_chunks, system_prompt, answer, latency_ms, prompt_tokens, output_tokens) journalise la génération. Ce contrat garantit à la compilation logique et à l'exécution qu'aucun morceau ne perd sa source ni son numéro de page en traversant le pipeline. Si une étape produit un champ manquant ou d'un mauvais type, Pydantic échoue immédiatement à la frontière du module fautif au lieu de propager une erreur obscure jusqu'au prompt ou au calcul des citations.",
          simplificationNote: {
            simplified:
              "On décrit le flux linéaire des 4 modèles de models.py pour la baseline v0.",
            omitted:
              "La couche d'évaluation #131 ajoute un second jeu de contrats dédiés dans eval_models.py (EvalSample, JudgeResult, EvalReport)."
          }
        }
      ],

      glossary: [
        {
          term: "Settings (config.py)",
          definition:
            "Modèle Pydantic regroupant chemins, noms de modèles Gemini, hyperparamètres de chunking et paramètres de retrieval/génération de la baseline v0."
        },
        {
          term: "Pydantic BaseModel",
          definition:
            "Classe Python qui valide et convertit automatiquement les types des champs à l'instanciation (contrairement à un dict non vérifié)."
        },
        {
          term: "DocumentPage",
          definition:
            "Contrat d'une page extraite d'un PDF : nom du fichier source, numéro de page imprimée et texte brut."
        },
        {
          term: "Chunk / RetrievedChunk",
          definition:
            "Un Chunk porte un identifiant déterministe (chunk_id) et un extrait de texte ; RetrievedChunk lui associe son score de similarité cosinus."
        },
        {
          term: "GenerationTrace",
          definition:
            "Enregistrement JSON complet d'une réponse (question, chunks récupérés, prompt système, réponse, latence en ms et compteurs de tokens)."
        },
        {
          term: "uv.lock / .env.example",
          definition:
            "uv.lock fige les versions exactes des paquets de pyproject.toml ; .env.example documente GEMINI_API_KEY sans exposer de secret dans Git."
        }
      ],

      analogy: {
        difficultyNote:
          "On confond souvent la configuration (les règles de fabrication), la tuyauterie de données (contrats Pydantic) et l'entrepôt persistant (ChromaDB).",
        sourceDomain:
          "Une chaîne d'emballage de laboratoire et son guichet de délivrance : des boîtes normalisées avec étiquette obligatoire circulent de poste en poste selon une fiche de réglage.",
        mappings: [
          {
            analogue: "Fiche de réglage affichée sur la ligne (dimensions de boîte, température)",
            target: "Settings dans config.py (chunk_size_chars, top_k, temperature, modèles)"
          },
          {
            analogue: "Gabarits rigides des caisses (petit colis, colis scellé avec code-barres)",
            target: "Modèles Pydantic (DocumentPage, Chunk, RetrievedChunk, GenerationTrace)"
          },
          {
            analogue: "Atelier d'emballage en arrière-plan qui remplit l'entrepôt",
            target: "Commande cli.py ingest (load_pdfs -> chunk_pages -> index_chunks)"
          },
          {
            analogue: "Guichet qui sert uniquement les boîtes déjà présentes en stock",
            target: "Commande cli.py ask (retrieve -> generate_answer)"
          }
        ],
        breaksAt: [
          "Changer la fiche de réglage d'un entrepôt physique ne ré-emballe pas les palettes déjà stockées : dans rag_sc26 aussi, changer chunk_size_chars sans relancer ingest laisse les anciens chunks en base, mais la fiche Settings devient mensongère par rapport au stock réel.",
          "Un gabarit en carton vérifie seulement le volume extérieur ; Pydantic vérifie les types à l'entrée (int, str, float) mais ne garantit ni que le texte extrait est lisible ni que le numéro de page correspond au compteur imprimé."
        ],
        checkQuestion: {
          question:
            "En te méfiant de l'analogie du colis scellé, qu'est-ce que DocumentPage(source='doc.pdf', page=1, text='...') ne garantit PAS automatiquement à lui seul ?",
          options: [
            {
              id: "A",
              label: "Que le champ page soit bien un entier (int).",
              isCorrect: false,
              feedback:
                "Ceci relève bien de la validation de type assurée par Pydantic BaseModel à la construction de DocumentPage."
            },
            {
              id: "B",
              label:
                "Que le numéro page=1 corresponde au numéro imprimé sur la page du document plutôt qu'à un décalage de couverture.",
              isCorrect: true,
              feedback:
                "Exact : Pydantic vérifie la structure et les types (page est un int), mais la justesse sémantique de cette valeur dépend de l'algorithme d'ingestion (detect_printed_page_offset)."
            },
            {
              id: "C",
              label: "Que l'attribut text soit accessible en Python par page.text.",
              isCorrect: false,
              feedback:
                "La présence et le nom des attributs sont garantis par le schéma Pydantic."
            }
          ]
        }
      },

      boundary: {
        variedExamples: [
          {
            context: "Pipeline hors-ligne (cli.py ingest)",
            scenario:
              "Lecture des 4 PDF de data/pdfs/ vers 176 DocumentPage, découpage en 270 Chunk et écriture dans chroma_db/sc26_v0.",
            essentialTraits:
              "Chaque étape consomme et produit un contrat Pydantic explicite gouverné par Settings (pdfs_dir, chunk_size_chars, collection_name).",
            surfaceTraits:
              "Exécution lente/coûteuse une seule fois par changement de corpus ou de chunking, appelant l'API d'embeddings en lots."
          },
          {
            context: "Pipeline en ligne (cli.py ask --top-k 5)",
            scenario:
              "Une question utilisateur passe dans retrieve() qui produit 5 RetrievedChunk, puis dans generate_answer() qui produit une GenerationTrace sauvée dans traces/.",
            essentialTraits:
              "Flux typé strict (RetrievedChunk -> GenerationTrace) guidé par Settings (top_k, generation_model, temperature).",
            surfaceTraits:
              "Exécution rapide à la demande, pouvant surcharger top_k via la CLI sans toucher au stockage ni aux fichiers PDF."
          }
        ],
        typicalCase:
          "Lancer uv run python -m rag_sc26.cli ingest puis ask : Settings fournit les mêmes noms de collection et d'embedding aux deux phases, et chaque module échange des instances DocumentPage, Chunk, RetrievedChunk et GenerationTrace.",
        limitCase:
          "Exécuter ask avec --top-k 8 (surcharge CLI temporaire) : l'architecture reste saine car seul un paramètre de requête varie, tandis que la collection indexée et les contrats Pydantic restent compatibles.",
        closeCounterExample: {
          caseText:
            "Remplacer DocumentPage et Chunk par des dictionnaires Python libres {'file': ..., 'p': ...} et dupliquer top_k=5 en dur dans retrieve.py et cli.py.",
          failedCriterion:
            "Absence de contrat typé validé à la frontière des modules et rupture de la source unique de configuration pour les comparaisons A/B."
        },
        oneSentenceDefinition:
          "L'architecture rag_sc26 couple une configuration unique (Settings) à des contrats Pydantic stricts pour séparer l'indexation hors-ligne de la requête en ligne tout en assurant la comparabilité entre versions."
      },

      misconceptions: [
        {
          myth: "Modifier Settings.chunk_size_chars dans config.py met immédiatement à jour la taille des passages retournés par cli.py ask.",
          whySeductive:
            "Comme config.py est importé par toute l'application et lu au démarrage de cli.py, on imagine que tous ses paramètres agissent en temps réel sur la requête.",
          whereItBreaks:
            "Si tu passes chunk_size_chars à 1200 sans relancer ingest, chroma_db/sc26_v0 contient toujours les 270 vecteurs générés à 2400 caractères ; ask continue de renvoyer des extraits jusqu'à 2400 caractères.",
          mechanism:
            "Les paramètres de chunking et de collection sont matérialisés sur disque au moment d'ingest. Seuls top_k, generation_model et temperature agissent au moment de ask."
        },
        {
          myth: "Les classes de models.py (DocumentPage, Chunk) sont de simples annotations de style qui ne changent rien à l'exécution.",
          whySeductive:
            "Les annotations de type natives Python (list[str], int) ne sont pas vérifiées à l'exécution par Python lui-même.",
          whereItBreaks:
            "Si format_context ou index_chunks reçoit un objet sans champ page entier ou avec score manquant, un dict silencieux provoque un KeyError tardif ou une citation corrompue [source, p. None].",
          mechanism:
            "DocumentPage, Chunk, RetrievedChunk et GenerationTrace héritent de pydantic.BaseModel, qui exécute une validation active des champs et types à chaque instanciation et facilite la sérialisation JSON (model_dump_json)."
        }
      ],

      tradeoffs: {
        lifecycleRole:
          "Fondation structurelle du cycle de vie (#130 à #133) : garantit que l'on peut échanger une brique (#132 : Docling, BM25, Reranker) sans casser les briques voisines.",
        gained:
          "Reproductibilité des expériences (uv.lock + Settings), détection précoce des erreurs de schéma (Pydantic), et séparation claire entre coût d'indexation et latence de requête.",
        paid:
          "Verbosité initiale supérieure à un script unique et nécessité de ré-exécuter manuellement ingest dès qu'un paramètre d'indexation (chunking, embedding_model) change.",
        breaksOutsideBounds:
          "Si on modifie chunk_size_chars ou embedding_model dans Settings sans changer collection_name ou relancer ingest, les requêtes mélangent ou interrogent un index obsolète.",
        repoAnchors: [
          {
            file: "src/rag_sc26/config.py",
            symbol: "Settings",
            detail: "chunk_size_chars=2400, chunk_overlap_chars=360, top_k=5, temperature=0.1, collection_name='sc26_v0'"
          },
          {
            file: "src/rag_sc26/models.py",
            symbol: "DocumentPage / Chunk / RetrievedChunk / GenerationTrace",
            detail: "Contrats Pydantic partagés de l'extraction jusqu'à la trace JSON"
          },
          {
            file: "src/rag_sc26/cli.py",
            symbol: "main",
            detail: "Point d'entrée unifié exposant ingest, ask et eval"
          }
        ]
      },

      visualization: {
        id: "viz-c01",
        title: "Chaîne des contrats typés & impact des paramètres Settings",
        objective:
          "Visualiser quels paramètres de Settings agissent lors d'ingest vs lors d'ask, et observer les contrats Pydantic échangés à chaque flèche.",
        predictPrompt:
          "Avant de bouger un curseur, prédis : si tu modifies chunk_size_chars dans Settings, quels modules en aval changent et quelles commandes doivent être relancées ?"
      },

      quiz: {
        hingeQuestion: {
          question:
            "Un développeur remplace dans config.py `embedding_model = \"gemini-embedding-001\"` par un modèle produisant des vecteurs de dimension 768 au lieu de 3072, puis lance directement `cli.py ask \"Qu'est-ce que ClusterCockpit ?\"` sans relancer `ingest`. Quel symptôme précis révèle la rupture d'invariant ?",
          options: [
            {
              id: "A",
              label:
                "ChromaDB échoue lors de collection.query car la dimension du vecteur requête (768) diffère de celle des vecteurs stockés dans sc26_v0 (3072).",
              isCorrect: true,
              misconceptionTag: "Maitrise_Separation_Ingest_Ask",
              feedback:
                "Exact : retrieve() calcule l'embedding de la question avec le nouveau Settings.embedding_model (768-D), alors que sc26_v0 contient toujours les vecteurs 3072-D de l'ingestion précédente. L'espace vectoriel devient incompatible."
            },
            {
              id: "B",
              label:
                "Pydantic rejette Settings dès le démarrage car embedding_model est verrouillé à gemini-embedding-001 dans models.py.",
              isCorrect: false,
              misconceptionTag: "Confusion_Pydantic_Valeur_Metier",
              feedback:
                "Settings vérifie que embedding_model est une chaîne de caractères (str), pas qu'elle correspond à la collection existante sur disque. L'erreur survient donc plus tard lors de la requête vectorielle."
            },
            {
              id: "C",
              label:
                "cli.py détecte automatiquement le changement de modèle et ré-indexe les 4 PDF à la volée pendant ask.",
              isCorrect: false,
              misconceptionTag: "Mythe_Reindexation_Automatique",
              feedback:
                "cli.py ne maintient aucun suivi d'état sur config.py entre deux exécutions : la branche ask ne déclenche jamais load_pdfs ni index_chunks."
            },
            {
              id: "D",
              label:
                "La réponse reste identique mais la température passe automatiquement à 0.0 par sécurité.",
              isCorrect: false,
              misconceptionTag: "Confusion_Parametres_Settings",
              feedback:
                "embedding_model et temperature sont indépendants dans Settings, et un vecteur de dimension 768 ne peut pas être comparé par cosinus à un index de dimension 3072."
            }
          ]
        },

        activeExercise: {
          type: "parsons",
          title: "Reconstruire le flux exact de cli.py (ingest -> ask) sans étape piège",
          prompt:
            "Ordonne les 5 étapes réelles du pipeline v0 (de la lecture des PDF jusqu'à la trace finale d'une requête ask) et laisse l'étape incompatible dans la réserve.",
          codeOrSetup:
            "# Extrait simplifié de cli.py\n# Phase 1 : command == 'ingest'\n# Phase 2 : command == 'ask'",
          items: [
            {
              id: "s1",
              text: "load_pdfs(settings.pdfs_dir) -> list[DocumentPage]"
            },
            {
              id: "s2",
              text: "chunk_pages(pages, chunk_size_chars, chunk_overlap_chars) -> list[Chunk]"
            },
            {
              id: "s3",
              text: "index_chunks(chunks, settings) -> écriture vecteurs + métadonnées dans ChromaDB"
            },
            {
              id: "s4",
              text: "retrieve(question, settings, top_k) -> list[RetrievedChunk]"
            },
            {
              id: "s5",
              text: "generate_answer(question, chunks, settings) -> GenerationTrace"
            },
            {
              id: "d1",
              text: "chunk_pages(retrieved_chunks, settings.top_k) -> re-découper les chunks à chaque ask"
            }
          ],
          correctOrder: ["s1", "s2", "s3", "s4", "s5"],
          distractorId: "d1",
          hints: [
            "Identifie d'abord la phase hors-ligne qui peuple ChromaDB : elle part des fichiers PDF pour produire des DocumentPage, puis des Chunk, puis les indexe.",
            "L'étape piège tente d'appliquer chunk_pages pendant la phase ask sur des RetrievedChunk : dans rag_sc26, le découpage n'a lieu qu'une seule fois pendant ingest."
          ],
          solutionCommented:
            "1. load_pdfs(settings.pdfs_dir) -> list[DocumentPage]\n2. chunk_pages(pages, 2400, 360) -> list[Chunk]\n3. index_chunks(chunks, settings) -> collection sc26_v0\n4. retrieve(question, settings, top_k=5) -> list[RetrievedChunk]\n5. generate_answer(question, chunks, settings) -> GenerationTrace\n(Distracteur écarté : re-découper à chaque ask casserait les chunk_id indexés et n'existe pas dans cli.py.)",
          whyStepQuestion:
            "Pourquoi index_chunks doit-il impérativement s'exécuter avant retrieve, et pourquoi Settings doit-il partager collection_name et embedding_model entre les deux ?"
        },

        spacedRecall: [
          {
            cadence: "J+2",
            isBoundary: false,
            question:
              "Quels sont les 4 modèles Pydantic de src/rag_sc26/models.py dans l'ordre du flux de données, et quel identifiant clé transporte Chunk jusqu'à GenerationTrace ?",
            expectedKeyPoints: [
              "DocumentPage -> Chunk -> RetrievedChunk -> GenerationTrace",
              "source et page (plus chunk_id déterministe) sont préservés de bout en bout",
              "GenerationTrace enregistre question, retrieved_chunks, system_prompt, answer, latency_ms et tokens"
            ],
            modelAnswer:
              "Le flux traverse DocumentPage, Chunk, RetrievedChunk et GenerationTrace. Chaque brique conserve source, page et chunk_id, permettant au générateur de produire des citations [fichier, p. X] et à la trace JSON d'auditer exactement quels chunks ont servi."
          },
          {
            cadence: "J+2",
            isBoundary: true,
            question:
              "Cas frontière : si l'on change top_k dans Settings vs chunk_size_chars dans Settings, lequel prend effet immédiatement sur cli.py ask sans relancer ingest, et pourquoi ?",
            expectedKeyPoints: [
              "top_k prend effet immédiatement car il paramètre collection.query au moment de ask",
              "chunk_size_chars ne prend effet qu'après ré-exécution d'ingest car les chunks et embeddings sont figés sur disque dans chroma_db/"
            ],
            modelAnswer:
              "Seul top_k agit immédiatement sur cli.py ask, car il contrôle uniquement le nombre de résultats lus dans ChromaDB. chunk_size_chars n'est lu que lors d'ingest pour découper les pages et calculer leurs embeddings."
          },
          {
            cadence: "J+7",
            isBoundary: false,
            question:
              "Pourquoi le dépôt sépare-t-il .env.example et .gitignore, et quel rôle joue uv.lock à côté de pyproject.toml ?",
            expectedKeyPoints: [
              ".env.example documente GEMINI_API_KEY sans jamais commiter de secret (.env est ignoré par .gitignore)",
              ".gitignore exclut aussi chroma_db/, traces/, reports/ et les PDF bruts",
              "uv.lock fige les versions exactes des dépendances déclarées dans pyproject.toml"
            ],
            modelAnswer:
              ".env.example indique les variables attendues (GEMINI_API_KEY) tout en laissant .env, les bases locales et les artefacts générés hors de Git via .gitignore. uv.lock verrouille l'arbre exact des dépendances de pyproject.toml pour garantir des exécutions reproductibles."
          }
        ]
      }
    },

    {
      id: "C02",
      theme: "1. Architecture & Ingestion",
      title: "Ingestion PDF & Alignement des Pages Imprimées",
      status: "implemented",
      statusLabel: "Implémenté (v0)",
      nature: "procédure",
      objective:
        "Extraire le texte PDF par page avec PyMuPDF en filtrant les pages vides et en calculant l'offset entre numérotation physique et numérotation imprimée pour garantir des citations exactes.",
      repoFiles: [
        "src/rag_sc26/ingest.py",
        "src/rag_sc26/visualize.py",
        "tests/test_baseline.py",
        "data/pdfs/.gitkeep",
        "data/pdfs/DOCUMENTATION-CLUSTERCOCKPIT.pdf",
        "data/pdfs/DOCUMENTATION-HPC-WORKSPACE.pdf",
        "data/pdfs/DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf",
        "data/pdfs/SCC26_Final_Hardware_Architecture__Edit_.pdf",
        "reports/pages/",
        "reports/step1_ingest.html"
      ],

      diagnosticPrediction: {
        scenario:
          "Le fichier réel data/pdfs/DOCUMENTATION-HPC-WORKSPACE.pdf contient 59 pages physiques dans PyMuPDF : la page physique 1 est une couverture non numérotée, la page physique 2 affiche le pied de page « 1 / 58 », et la page physique 59 affiche « 58 / 58 ».",
        prompt:
          "Si load_pdfs() numérotait simplement avec page = page_number + 1 (sans detect_printed_page_offset), quel problème apparaîtrait lors de l'évaluation des citations sur la page imprimée 15 ?",
        options: [
          {
            id: "A",
            label:
              "Aucun problème : les lecteurs PDF et le Golden Dataset utilisent toujours l'index physique 1..59.",
            isCorrect: false,
            gapFeedback:
              "Un humain (et les références du Golden Dataset) lit le numéro imprimé en bas de page (« 15 / 58 »). Avec l'index physique, ce contenu porterait page=16, créant un décalage systématique de +1."
          },
          {
            id: "B",
            label:
              "Le contenu imprimé « 15 / 58 » serait stocké avec page=16 : le chatbot citerait [DOCUMENTATION-HPC-WORKSPACE.pdf, p. 16] et échouerait face à la page attendue 15.",
            isCorrect: true,
            gapFeedback:
              "Exact : sans correction d'offset (-1), chaque page après la couverture est décalée de +1. detect_printed_page_offset calcule printed - physical = -1 pour aligner p. 0 (couverture) et p. 1..58."
          },
          {
            id: "C",
            label:
              "PyMuPDF refuserait d'ouvrir la page de couverture car elle ne contient pas de compteur X / N.",
            isCorrect: false,
            gapFeedback:
              "PyMuPDF extrait le texte de toutes les pages non vides sans exiger de compteur. L'absence de compteur sur la couverture l'exclut simplement du vote d'offset."
          }
        ],
        observationReveal: {
          actualOutcome:
            "Sur les 4 PDF réels SC26 (176 pages au total), detect_printed_page_offset trouve offset = -1 sur DOCUMENTATION-HPC-WORKSPACE.pdf (donc pages 0..58) et offset = 0 sur les trois autres PDF (ClusterCockpit 1..71, Llama2 Helma 1..44, Hardware 1..2).",
          evidenceCodeOrMetric:
            "tests/test_baseline.py :: test_load_pdfs_real_corpus_printed_pages:\n  assert sorted(by_source['DOCUMENTATION-HPC-WORKSPACE.pdf']) == list(range(0, 59))\n  assert '1 / 58' in by_source['DOCUMENTATION-HPC-WORKSPACE.pdf'][1]",
          coreTakeaway:
            "L'alignement de pagination par vote majoritaire (printed - physical) empêche qu'une page de garde non numérotée décale toutes les citations [fichier, p. X] du document."
        }
      },

      coreBlocks: [
        {
          heading: "Extraction triée, filtrage des pages vides et ordre de lecture PyMuPDF",
          body:
            "load_pdfs(pdfs_dir) parcourt sorted(pdfs_dir.glob('*.pdf')) pour garantir un ordre déterministe sur les 4 documents SC26. Pour chaque page physique, page.get_text('text').strip() extrait le texte brut selon l'ordre interne des blocs PDF. Si la chaîne nettoyée est vide, la page est ignorée afin de ne pas indexer du bruit vide ; sinon, DocumentPage reçoit page_number + 1 + offset. PyMuPDF présente un compromis assumé en v0 : rapide et sans GPU, il peut toutefois entrelacer des colonnes ou aplatir des tableaux complexes (comme les tableaux numériques de Llama2 Helma ou SCC26 Hardware), limite mesurée en #132 face à Docling.",
          simplificationNote: {
            simplified:
              "On résume l'extraction à get_text('text').strip() sur des pages textuelles.",
            omitted:
              "PyMuPDF n'exécute pas d'OCR sur des pages purement scannées en image ; le cache PNG dans reports/pages/ (via _render_pdf_pages_cached) sert uniquement à inspecter visuellement les écarts dans reports/step1_ingest.html."
          }
        },
        {
          heading: "Détection robuste de l'offset imprimé (_PAGE_COUNTER_RE)",
          body:
            "detect_printed_page_offset(doc) inspecte uniquement les 3 premières et 3 dernières lignes non vides de chaque page physique (là où figurent en-têtes et pieds de page). L'expression régulière _PAGE_COUNTER_RE reconnaît les motifs 'X / N' ou 'page X / N'. Un compteur n'est retenu comme vote que si 1 <= printed <= total <= total_pages, ce qui élimine les faux positifs comme une fraction '3 / 4' dans du texte courant si elle violait l'ordre, ou les compteurs hors plage. Si au moins 2 votes existent et qu'un même décalage (printed - physical) atteint la majorité absolue (count * 2 >= len(offsets)), cet offset est appliqué ; sinon la fonction retombe prudemment sur 0."
        }
      ],

      glossary: [
        {
          term: "Page physique vs page imprimée",
          definition:
            "La page physique est la position 1-indexée dans le fichier PDF ; la page imprimée est le numéro affiché pour le lecteur (ex: 1 / 58)."
        },
        {
          term: "_PAGE_COUNTER_RE",
          definition:
            "Regex ^(?:page\\s+)?(\\d+)\\s*/\\s*(\\d+)$ (insensible à la casse) capturant le numéro imprimé et le total de pages."
        },
        {
          term: "Offset de pagination",
          definition:
            "Décalage entier constant (printed - physical) ajouté à l'index physique 1-indexé ; vaut -1 quand une page de couverture précède la page 1."
        },
        {
          term: "Vote majoritaire strict",
          definition:
            "Règle exigeant au moins 2 détections (len(offsets) >= 2) et une fréquence majoritaire (count * 2 >= len(offsets)) avant d'appliquer un offset."
        },
        {
          term: "Ordre de lecture (reading order)",
          definition:
            "Séquence dans laquelle PyMuPDF concatène les blocs de texte d'une page ; sensible aux mises en page multi-colonnes ou tableaux."
        }
      ],

      workedExample: {
        title: "Appliquer detect_printed_page_offset et load_pdfs sur un PDF avec couverture et page vide",
        context:
          "Soit un PDF de 5 pages physiques : phys.1 = Couverture sans compteur ; phys.2 = page totalement blanche ; phys.3 = texte + '1 / 3' ; phys.4 = texte + '2 / 3' ; phys.5 = texte + '3 / 3'.",
        decisionPoints: [
          {
            step: "1. Scanner les bords de chaque page (3 premières + 3 dernières lignes)",
            choice:
              "Je n'inspecte que lines[:3] + lines[-3:] et pas tout le corps du texte.",
            rationale:
              "Un texte technique HPC contient des ratios (ex. '1 / 2' GPU) au milieu d'un paragraphe ; restreindre aux marges haute et basse évite d'en faire des votes de pagination."
          },
          {
            step: "2. Filtrer les candidats avec 1 <= printed <= total <= total_pages",
            choice:
              "Sur phys.3 ('1 / 3'), je vérifie 1 <= 1 <= 3 <= 5 (valide), donc offset = 1 - 3 = -2. Même calcul sur phys.4 (2 - 4 = -2) et phys.5 (3 - 5 = -2).",
            rationale:
              "Cette borne rejette les dates ou fractions incohérentes (ex. '8 / 3' où printed > total ou total > total_pages)."
          },
          {
            step: "3. Valider le quorum et la majorité",
            choice:
              "len(offsets) = 3 (>= 2) et count(-2) = 3, donc 3 * 2 >= 3 : je retourne offset = -2.",
            rationale:
              "Une détection isolée sur une seule page (len < 2) ou une égalité (count * 2 < len) est trop fragile pour décaler tout le document."
          },
          {
            step: "4. Construire les DocumentPage en sautant les pages vides",
            choice:
              "Je saute phys.2 (texte vide après .strip()) et j'assigne page = page_number + 1 + (-2) aux pages non vides : phys.1 -> p.-1 (ou p.0 s'il n'y a pas de page vide avant), phys.3 -> p.1, phys.4 -> p.2, phys.5 -> p.3.",
            rationale:
              "Utiliser page_number (index physique) au lieu d'un compteur de pages non vides garantit que sauter une page vide ne décale pas les pages suivantes."
          }
        ]
      },

      analogy: {
        difficultyNote:
          "On croit souvent que la numérotation d'un PDF est une métadonnée fiable indépendante du texte visible sur la page.",
        sourceDomain:
          "Un livre imprimé où la couverture et la préface précèdent le folio « Page 1 », et où certaines pages de séparation sont restées blanches.",
        mappings: [
          {
            analogue: "Compter les feuillets physiques depuis la couverture cartonnée",
            target: "Index physique PyMuPDF (page_number + 1)"
          },
          {
            analogue: "Numéro imprimé au bas de chaque page de chapitre (« 1 / 58 »)",
            target: "Compteur capturé par _PAGE_COUNTER_RE"
          },
          {
            analogue: "Retirer le nombre de pages liminaires pour retrouver la page citée en bibliographie",
            target: "detect_printed_page_offset retournant offset = -1"
          },
          {
            analogue: "Ignorer un feuillet blanc sans renuméroter les chapitres qui suivent",
            target: "if text: DocumentPage(page=page_number + 1 + offset)"
          }
        ],
        breaksAt: [
          "Un lecteur humain lit aussi les chiffres romains (i, ii, iv) ou des sauts de numérotation entre chapitres ; _PAGE_COUNTER_RE suppose un format décimal unique 'X / N' et un offset constant sur tout le PDF.",
          "Un livre imprimé garantit visuellement l'ordre gauche-droite des colonnes ; PyMuPDF suit l'ordre des flux d'objets internes du PDF, qui peut mélanger deux colonnes ou éclater les cellules d'un tableau."
        ],
        checkQuestion: {
          question:
            "Où l'analogie du livre imprimé cesse-t-elle d'être fidèle si un document SC26 contient une préface numérotée en chiffres romains (i, ii) suivie de '1 / 50' ?",
          options: [
            {
              id: "A",
              label:
                "detect_printed_page_offset ne reconnaît que les entiers décimaux X / N et applique un décalage constant à tout le PDF, donnant des numéros <= 0 à la préface.",
              isCorrect: true,
              feedback:
                "Exact : la regex attend \\d+ / \\d+ et un offset unique sur tout le document, contrairement à un humain qui gère plusieurs systèmes de numérotation dans un même ouvrage."
            },
            {
              id: "B",
              label:
                "PyMuPDF convertit automatiquement les chiffres romains en entiers négatifs dans get_text().",
              isCorrect: false,
              feedback:
                "get_text() renvoie simplement les caractères présents ('i', 'ii') sans aucune conversion numérique."
            },
            {
              id: "C",
              label:
                "load_pdfs() supprime automatiquement toutes les pages dont le numéro imprimé est inférieur à 1.",
              isCorrect: false,
              feedback:
                "load_pdfs() ne filtre que les pages dont text.strip() est vide ; ainsi la couverture de DOCUMENTATION-HPC-WORKSPACE.pdf est bien conservée avec page=0."
            }
          ]
        }
      },

      boundary: {
        variedExamples: [
          {
            context: "DOCUMENTATION-HPC-WORKSPACE.pdf (couverture non numérotée)",
            scenario:
              "59 pages physiques : couverture sans compteur en phys.1, puis '1 / 58' en phys.2 jusqu'à '58 / 58' en phys.59.",
            essentialTraits:
              "Un compteur X / N constant dans les marges produit 58 votes unanimes offset = -1 ; les DocumentPage couvrent exactement [0..58].",
            surfaceTraits:
              "Le motif est en pied de page et le document compte 59 pages physiques."
          },
          {
            context: "test_load_pdfs_extracts_pages_and_skips_empty (page vide interne)",
            scenario:
              "3 pages physiques sans compteur X / N : phys.1 a du texte, phys.2 est vide, phys.3 a du texte.",
            essentialTraits:
              "len(offsets) = 0 (< 2) donc offset = 0 ; phys.2 est ignorée, et phys.3 conserve page = 3 (pas 2).",
            surfaceTraits:
              "PDF synthétique minimal sans pied de page ni couverture dédiée."
          }
        ],
        typicalCase:
          "DOCUMENTATION-CLUSTERCOCKPIT.pdf : 71 pages physiques toutes non vides avec compteurs '1 / 71' .. '71 / 71' en en-tête -> offset = 0, pages [1..71].",
        limitCase:
          "Un PDF dont une seule page contient un compteur '1 / 4' : len(offsets) = 1 (< 2), donc detect_printed_page_offset refuse de conclure et retourne prudemment 0.",
        closeCounterExample: {
          caseText:
            "Une page d'un PDF de 10 pages porte en pied de page la mention isolée '12 / 10' (printed > total).",
          failedCriterion:
            "Échec de la garde 1 <= printed <= total <= total_pages : ce texte est rejeté comme faux positif et n'entre pas dans le vote d'offset."
        },
        oneSentenceDefinition:
          "L'ingestion PDF extrait le texte non vide page par page dans un ordre trié et aligne chaque numéro de page sur le compteur imprimé majoritaire (printed - physical) afin que les citations correspondent aux pages lues."
      },

      misconceptions: [
        {
          myth: "Ignorer une page vide (ex. phys.2 vide) décale le numéro de page attribué à la page suivante (phys.3 deviendrait page 2).",
          whySeductive:
            "Si on incrémentait un compteur `num_page += 1` uniquement à chaque `pages.append(...)`, sauter une page vide renuméroterait effectivement la suite.",
          whereItBreaks:
            "Dans test_load_pdfs_extracts_pages_and_skips_empty, phys.2 est vide et phys.3 reçoit bien page == 3, pas 2.",
          mechanism:
            "load_pdfs calcule `page = page_number + 1 + offset` directement à partir de l'indice de boucle physique `page_number`, indépendamment du nombre de pages sautées."
        },
        {
          myth: "PyMuPDF extrait toujours le texte d'une page multi-colonnes ou d'un tableau dans l'ordre visuel exact d'un lecteur humain.",
          whySeductive:
            "Sur des documents simple colonne (comme HPC Workspace), la sortie de get_text('text') paraît propre et fidèle.",
          whereItBreaks:
            "Sur les tableaux denses de DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf ou le format 2 colonnes de SCC26_Final_Hardware_Architecture__Edit_.pdf, certaines cellules ou colonnes peuvent être linéarisées dans le désordre.",
          mechanism:
            "get_text('text') suit l'ordre des flux graphiques du PDF sans modèle de segmentation de mise en page ; c'est pourquoi le Challenge 2 (#132) propose de comparer PyMuPDF à Docling."
        }
      ],

      tradeoffs: {
        lifecycleRole:
          "Première brique du pipeline (Étape 1) : toute erreur de numéro de page ou de texte corrompu ici se propage aux chunk_id, aux embeddings et aux citations finales.",
        gained:
          "Vitesse quasi instantanée sans GPU (176 pages extraites en quelques millisecondes), zéro dépendance lourde, et alignement fiable sur les compteurs X / N.",
        paid:
          "Aucune reconstruction structurelle des tableaux ni OCR sur images ; sensible aux PDF ayant plusieurs schémas de pagination successifs.",
        breaksOutsideBounds:
          "Si un PDF est scanné (images sans couche texte), get_text('text') renvoie '' sur toutes les pages et load_pdfs retourne 0 DocumentPage.",
        repoAnchors: [
          {
            file: "src/rag_sc26/ingest.py",
            symbol: "_PAGE_COUNTER_RE / detect_printed_page_offset / load_pdfs",
            detail: "Extraction triée, filtrage pages vides et vote majoritaire sur les 3 premières/dernières lignes"
          },
          {
            file: "src/rag_sc26/visualize.py",
            symbol: "_render_pdf_pages_cached / visualize_step1",
            detail: "Génère reports/pages/*.png et reports/step1_ingest.html pour comparer image PDF et texte extrait"
          },
          {
            file: "tests/test_baseline.py",
            symbol: "test_load_pdfs_printed_page_offset_with_cover",
            detail: "Vérifie les pages [0, 1, 2, 3] sur un PDF synthétique avec page de garde"
          }
        ]
      },

      visualization: {
        id: "viz-c02",
        title: "Simulateur d'alignement des pages imprimées (detect_printed_page_offset)",
        objective:
          "Tester comment la page de couverture, les pages vides et les compteurs X / N modifient les numéros de DocumentPage et repérer les limites de lecture PyMuPDF.",
        predictPrompt:
          "Avant de basculer de PDF ou d'activer la couverture, prédis : quel offset sera voté et quel numéro portera la dernière page extraite ?"
      },

      quiz: {
        hingeQuestion: {
          question:
            "On exécute `load_pdfs` sur un PDF de 6 pages physiques : phys.1 est blanche (aucun caractère), phys.2 est une couverture avec titre sans compteur, phys.3 à phys.6 affichent respectivement `1 / 4` à `4 / 4` en pied de page. Quelle liste de numéros `page` contient la sortie `list[DocumentPage]` ?",
          options: [
            {
              id: "A",
              label: "[0, 1, 2, 3, 4]",
              isCorrect: true,
              misconceptionTag: "Maitrise_Offset_Et_Page_Vide",
              feedback:
                "Exact : phys.1 (blanche) est ignorée ; phys.3 ('1 / 4') donne offset = 1 - 3 = -2 (4 votes unanimes). Donc phys.2 donne 2 + (-2) = 0 (couverture), et phys.3..6 donnent 1, 2, 3, 4."
            },
            {
              id: "B",
              label: "[1, 2, 3, 4, 5]",
              isCorrect: false,
              misconceptionTag: "Oubli_Offset_Pagination",
              feedback:
                "Cette sortie correspond à un offset nul (0) : les compteurs '1 / 4'..'4 / 4' en phys.3..6 déclenchent pourtant un vote unanime pour offset = -2."
            },
            {
              id: "C",
              label: "[0, 0, 1, 2, 3, 4]",
              isCorrect: false,
              misconceptionTag: "Oubli_Filtrage_Page_Vide",
              feedback:
                "phys.1 est vide après .strip() : `if text:` l'exclut de la liste retournée (et son numéro calculé aurait d'ailleurs été 1 + (-2) = -1, pas 0)."
            },
            {
              id: "D",
              label: "[1, 2, 3, 4]",
              isCorrect: false,
              misconceptionTag: "Mythe_Couverture_Ignoree",
              feedback:
                "La couverture (phys.2) contient du texte (le titre) : elle n'est donc pas vide et est bien conservée avec page = 0."
            }
          ]
        },

        activeExercise: {
          type: "primm",
          title: "Prédire la sortie de load_pdfs sur un PDF mixte (couverture + page vide + compteurs)",
          prompt:
            "Lis cet extrait de test inspiré de tests/test_baseline.py et prédis exactement le contenu de `[p.page for p in pages]` ainsi que la valeur retournée par `detect_printed_page_offset`.",
          codeOrSetup:
            "doc = fitz.open()\ndoc.new_page().insert_text((72, 72), 'Couverture SC26')\ndoc.new_page()  # page physique 2 vide\nfor n in (1, 2):\n    doc.new_page().insert_text((72, 72), f'Section {n}\\n{n} / 2')\n# total_pages = 4",
          options: [
            {
              id: "A",
              label: "offset = -1, et [p.page for p in pages] == [0, 2, 3]",
              isCorrect: false,
              feedback:
                "En phys.3 ('1 / 2') et phys.4 ('2 / 2'), printed - physical vaut 1 - 3 = -2 et 2 - 4 = -2 (pas -1) car la page vide intercalée décale aussi les pages physiques suivantes."
            },
            {
              id: "B",
              label: "offset = -2, et [p.page for p in pages] == [-1, 1, 2]",
              isCorrect: true,
              feedback:
                "Exact : phys.3 donne 1 - 3 = -2, phys.4 donne 2 - 4 = -2 (2 votes unanimes >= 2 -> offset = -2). phys.2 vide est sautée ; phys.1 -> 1 + (-2) = -1, phys.3 -> 1, phys.4 -> 2."
            },
            {
              id: "C",
              label: "offset = 0, et [p.page for p in pages] == [1, 3, 4]",
              isCorrect: false,
              feedback:
                "Il y a exactement 2 pages avec compteur valide (len(offsets) == 2), ce qui satisfait le seuil `len(offsets) < 2` (faux) et la majorité 2*2 >= 2."
            }
          ],
          hints: [
            "Calcule `printed - physical` sur la page physique 3 ('1 / 2') et sur la page physique 4 ('2 / 2').",
            "N'oublie pas que `load_pdfs` ignore phys.2 (vide), puis applique `page_number + 1 + offset` à phys.1 (`page_number=0`), phys.3 (`page_number=2`) et phys.4 (`page_number=3`)."
          ],
          solutionCommented:
            "Trace pas à pas :\n- total_pages = 4\n- phys.1 ('Couverture SC26') : pas de compteur X / N\n- phys.2 (vide) : pas de compteur\n- phys.3 ('1 / 2') : 1 <= 1 <= 2 <= 4 -> offset = 1 - 3 = -2\n- phys.4 ('2 / 2') : 1 <= 2 <= 2 <= 4 -> offset = 2 - 4 = -2\n- Quorum : len(offsets)=2 (>=2), count(-2)=2 -> detect_printed_page_offset retourne -2\n- load_pdfs saute phys.2 et retourne pages = [-1, 1, 2].",
          whyStepQuestion:
            "Pourquoi le résultat `-1` sur phys.1 montre-t-il l'effet combiné d'une couverture ET d'une page blanche avant le début du comptage imprimé (et pourquoi visualize.py vérifie `p.page >= 0` sur le corpus réel) ?",
          modifyVisualPrompt:
            "Ouvre ensuite l'onglet Visualiser (viz-c02), active à la fois la couverture et une page blanche interne pour observer la bascule d'offset et le marquage des pages suspectes."
        },

        spacedRecall: [
          {
            cadence: "J+2",
            isBoundary: false,
            question:
              "Quelles sont les deux conditions vérifiées par detect_printed_page_offset avant d'appliquer un décalage non nul ?",
            expectedKeyPoints: [
              "Chaque compteur candidat doit être en début/fin de page (3 premières ou 3 dernières lignes) et vérifier 1 <= printed <= total <= total_pages",
              "Au moins 2 pages doivent avoir voté (len(offsets) >= 2)",
              "Le décalage le plus fréquent doit atteindre la majorité absolue (count * 2 >= len(offsets))"
            ],
            modelAnswer:
              "Il faut d'abord que le motif _PAGE_COUNTER_RE apparaisse dans les 3 premières ou 3 dernières lignes avec 1 <= printed <= total <= total_pages, puis qu'au moins 2 votes existent et que l'offset majoritaire vérifie count * 2 >= len(offsets)."
          },
          {
            cadence: "J+2",
            isBoundary: true,
            question:
              "Cas frontière : dans un PDF de 20 pages, une seule page mentionne « 1 / 19 » en pied de page et aucune autre n'a de compteur. Que retourne detect_printed_page_offset ?",
            expectedKeyPoints: [
              "Retourne 0 (pas de décalage appliqué)",
              "Raison : len(offsets) == 1 < 2, insuffisant pour éviter un faux positif isolé"
            ],
            modelAnswer:
              "Elle retourne 0, car la garde `if len(offsets) < 2: return 0` empêche qu'un compteur isolé ou accidentel ne décale l'ensemble du document."
          },
          {
            cadence: "J+7",
            isBoundary: false,
            question:
              "Quelle limite structurelle de PyMuPDF motive l'expérimentation future de Docling (#132) sur le corpus SC26 ?",
            expectedKeyPoints: [
              "get_text('text') extrait le texte brut sans reconstruire les tableaux complexes ni l'ordre des multi-colonnes",
              "Cela affecte particulièrement les benchmarks tabulaires (Llama2 Helma) et les schémas multi-colonnes (SCC26 Hardware)"
            ],
            modelAnswer:
              "PyMuPDF lit les flux textuels sans comprendre la géométrie des tableaux ni séparer proprement les colonnes, ce qui dégrade l'extraction des données tabulaires et justifie le test A/B avec Docling en #132."
          }
        ]
      }
    },

    {
      id: "C03",
      theme: "1. Architecture & Ingestion",
      title: "Chunking par Fenêtre Glissante & Overlap",
      status: "implemented",
      statusLabel: "Implémenté (v0)",
      nature: "procédure",
      objective:
        "Calculer le pas de découpage, le nombre exact de chunks produits sur une page et comprendre le rôle de l'overlap (15 %) et de la garde de fin sur les identifiants chunk_id.",
      repoFiles: [
        "src/rag_sc26/chunking.py",
        "src/rag_sc26/visualize.py",
        "reports/step2_chunking.html",
        "tests/test_baseline.py"
      ],

      diagnosticPrediction: {
        scenario:
          "La page 14 de DOCUMENTATION-CLUSTERCOCKPIT.pdf contient 4746 caractères. On appelle chunk_pages(pages, chunk_size=2400, overlap=360) avec step = 2400 - 360 = 2040.",
        prompt:
          "Combien de chunks sont générés pour cette page, à quels indices démarrent-ils, et pourquoi le découpage s'arrête-t-il là ?",
        options: [
          {
            id: "A",
            label:
              "2 chunks (indices 0 et 2400) : il suffit de diviser 4746 par 2400 et d'arrondir au supérieur.",
            isCorrect: false,
            gapFeedback:
              "Ce calcul ignore l'overlap de 360 caractères : la fenêtre n'avance pas de 2400, mais de step = 2400 - 360 = 2040. Le 2e chunk finit donc à 2040 + 2400 = 4440 (< 4746), laissant 306 caractères non couverts !"
          },
          {
            id: "B",
            label:
              "3 chunks (c0 à idx=0, c1 à idx=2040, c2 à idx=4080), puis la boucle s'arrête car 4080 + 2400 >= 4746.",
            isCorrect: true,
            gapFeedback:
              "Exact : c0 couvre [0:2400], c1 couvre [2040:4440], c2 couvre [4080:4746]. Comme idx + chunk_size = 6480 >= 4746, la garde de fin coupe la boucle dès que la fin de la page est atteinte."
          },
          {
            id: "C",
            label:
              "4 chunks (indices 0, 2040, 4080, 6120) car range(0, 4746, 2040) s'arrête à 4080... ou 3 chunks seulement si on ajoute un filtre.",
            isCorrect: false,
            gapFeedback:
              "6120 dépasse 4746 et ne peut pas démarrer dans range(0, 4746, 2040). Sur d'autres tailles où idx + step < L et idx + chunk_size >= L, sans la garde `break` on créerait un micro-chunk redondant en fin de page."
          }
        ],
        observationReveal: {
          actualOutcome:
            "Sur les 176 pages SC26 (max 4950 car.), chunk_pages(2400, 360) génère exactement 270 chunks (ClusterCockpit: 113, HPC Workspace: 90, Llama2 Helma: 63, Hardware: 4).",
          evidenceCodeOrMetric:
            "chunking.py :: step = chunk_size - overlap  # 2400 - 360 = 2040\n  chunk_id = f'{page.source}::p{page.page}::c{idx // step}'\n  if idx + chunk_size >= len(page.text): break",
          coreTakeaway:
            "La fenêtre glissante avance de step = chunk_size - overlap (15 % de recouvrement) et s'arrête dès que la fenêtre courante atteint la fin du texte, évitant à la fois les coupures sèches et les micro-chunks redondants."
        }
      },

      coreBlocks: [
        {
          heading: "Fenêtre glissante et compromis taille / overlap (2400 / 360)",
          body:
            "Découper une page entière pose un double écueil : un bloc trop long dilue plusieurs sujets dans un même embedding, tandis qu'un bloc trop court tronque le contexte d'une réponse. La baseline v0 fixe chunk_size_chars = 2400 (~600 tokens) et chunk_overlap_chars = 360 (15 %). La fenêtre avance donc d'un pas step = chunk_size - overlap = 2040 caractères. Grâce à ce recouvrement, les 360 derniers caractères d'un chunk réapparaissent au début du suivant : une valeur clé ou une phrase située à cheval sur la frontière à l'index 2400 reste intacte à l'intérieur du second chunk.",
          simplificationNote: {
            simplified:
              "On approxime 1 token ≈ 4 caractères pour estimer la taille en tokens (~600 tokens pour 2400 caractères).",
            omitted:
              "Le découpage en caractères coupe parfois en plein milieu d'un mot ou d'un tableau, contrairement à un découpage conscient des phrases ou des tokens BPE."
          }
        },
        {
          heading: "Identifiant déterministe chunk_id et garde de fin de page",
          body:
            "Chaque morceau non vide après .strip() reçoit un identifiant déterministe chunk_id = f\"{page.source}::p{page.page}::c{idx // step}\" (par exemple DOCUMENTATION-CLUSTERCOCKPIT.pdf::p14::c2). Utiliser idx // step garantit un index séquentiel c0, c1, c2 stable d'une exécution à l'autre, condition indispensable pour l'upsert idempotent dans ChromaDB. Enfin, la ligne `if idx + chunk_size >= len(page.text): break` vérifie si la fenêtre courante a déjà atteint ou dépassé la fin de la page. Sans cette garde, lorsque step < len(text) - idx <= chunk_size, la boucle démarrerait un chunk supplémentaire contenant uniquement une queue déjà incluse dans le chunk précédent."
        }
      ],

      glossary: [
        {
          term: "Pas (step)",
          definition:
            "Avance entre deux débuts de fenêtre consécutifs : step = chunk_size - overlap (2040 caractères en v0)."
        },
        {
          term: "Overlap (recouvrement)",
          definition:
            "Nombre de caractères partagés entre la fin du chunk c_k et le début du chunk c_{k+1} (360 car. soit 15 % en v0)."
        },
        {
          term: "Garde de fin (tail guard)",
          definition:
            "Condition `if idx + chunk_size >= len(page.text): break` stoppant l'itération dès que la fin de la page est couverte."
        },
        {
          term: "chunk_id déterministe",
          definition:
            "Clé unique `{source}::p{page}::c{chunk_index}` permettant de retrouver l'origine exacte et de ré-indexer sans doublon."
        }
      ],

      workedExample: {
        title: "Tracer chunk_pages sur test_chunk_pages_with_overlap (30 car., taille 12, overlap 2)",
        context:
          "Dans tests/test_baseline.py, page.text = '0123456789' * 3 (longueur L = 30), chunk_size = 12, overlap = 2.",
        decisionPoints: [
          {
            step: "1. Calculer le pas d'avancement step",
            choice:
              "Je calcule step = 12 - 2 = 10 (et non 12).",
            rationale:
              "Reculer de 2 caractères par rapport à la fin du chunk précédent impose d'avancer de chunk_size - overlap."
          },
          {
            step: "2. Générer c0 (idx = 0) et tester la garde",
            choice:
              "text[0:12] = '012345678901' -> chunk_id = 'a.pdf::p2::c0'. Test : 0 + 12 = 12 < 30 -> on continue.",
            rationale:
              "Tant que idx + chunk_size < 30, il reste au moins un caractère non encore inclus dans aucun chunk."
          },
          {
            step: "3. Générer c1 (idx = 10) et c2 (idx = 20)",
            choice:
              "idx=10 : text[10:22] = '012345678901' (commence bien par '01', les 2 derniers car. de c0) -> 22 < 30. idx=20 : text[20:32] = '0123456789' -> 20 + 12 = 32 >= 30 -> break !",
            rationale:
              "À idx = 20, tout le reste du texte jusqu'au 30e caractère est couvert : la boucle s'arrête proprement avec 3 chunks exactement."
          }
        ]
      },

      analogy: {
        difficultyNote:
          "On a tendance à imaginer le découpage d'un texte comme le tranchage d'un pain en parts disjointes, ce qui fait oublier l'overlap et la condition d'arrêt.",
        sourceDomain:
          "Photographier une longue fresque murale par clichés successifs qui se chevauchent de 15 % sur les bords pour pouvoir les raccorder.",
        mappings: [
          {
            analogue: "Largeur du cadre de l'appareil photo",
            target: "chunk_size (2400 caractères)"
          },
          {
            analogue: "Bande de décor reprise sur deux photos voisines",
            target: "overlap (360 caractères partagés entre c_k et c_{k+1})"
          },
          {
            analogue: "Pas de déplacement latéral du photographe entre deux clichés",
            target: "step = chunk_size - overlap (2040 caractères)"
          },
          {
            analogue: "S'arrêter dès que le bord droit du cadre atteint la fin du mur",
            target: "Garde `if idx + chunk_size >= len(page.text): break`"
          }
        ],
        breaksAt: [
          "Si le photographe coupe au milieu d'un visage, un humain reconstitue la scène ; pour un modèle d'embedding, couper un nombre ou un mot clé exactement entre deux phrases peut quand même dégrader le vecteur s'il n'est pas dans la bande d'overlap.",
          "Les clichés de fresque couvrent un mur continu d'un seul tenant ; chunk_pages s'arrête aux frontières de chaque DocumentPage et ne crée pas d'overlap entre la fin de la page p et le début de la page p+1."
        ],
        checkQuestion: {
          question:
            "D'après la deuxième limite de l'analogie, que fait chunk_pages lorsqu'une phrase cruciale commence au bas de la page 6 et se termine en haut de la page 7 ?",
          options: [
            {
              id: "A",
              label:
                "Il prolonge la fenêtre de 360 caractères sur la page 7 pour garantir la continuité inter-pages.",
              isCorrect: false,
              feedback:
                "La boucle `for page in pages:` traite chaque DocumentPage isolément : `page.text` ne contient jamais le texte de la page suivante."
            },
            {
              id: "B",
              label:
                "Aucun overlap n'est créé entre page 6 et page 7 : chaque page est découpée indépendamment pour garder un champ `page` unique par Chunk.",
              isCorrect: true,
              feedback:
                "Exact : comme Chunk porte un unique entier `page: int`, chunk_pages isole chaque page afin de préserver la traçabilité exacte [fichier, p. X]."
            },
            {
              id: "C",
              label:
                "Il fusionne automatiquement la page 6 et la page 7 dès que la page 6 dépasse 2400 caractères.",
              isCorrect: false,
              feedback:
                "chunk_pages ne fusionne jamais deux pages : au contraire, il subdivise une page longue en plusieurs Chunk."
            }
          ]
        }
      },

      boundary: {
        variedExamples: [
          {
            context: "Page courte (DOCUMENTATION-HPC-WORKSPACE.pdf p. 1, 1632 car.)",
            scenario:
              "1632 < 2400 : à idx=0, 0 + 2400 >= 1632 déclenche immédiatement break.",
            essentialTraits:
              "Un seul chunk c0 créé sans duplication, quel que soit l'overlap configuré.",
            surfaceTraits:
              "Longueur inférieure à chunk_size, aucun chevauchement observable."
          },
          {
            context: "Page longue multi-chunks (SCC26_Final_Hardware_Architecture__Edit_.pdf p. 1, 4950 car.)",
            scenario:
              "4950 > 2400 avec step=2040 : c0 [0:2400], c1 [2040:4440], c2 [4080:4950].",
            essentialTraits:
              "step = chunk_size - overlap régit les départs (0, 2040, 4080) et la garde coupe dès que 4080 + 2400 >= 4950.",
            surfaceTraits:
              "Document de 2 pages seulement en anglais sur le matériel SCC26, produisant 3 chunks sur sa p. 1."
          }
        ],
        typicalCase:
          "DOCUMENTATION-CLUSTERCOCKPIT.pdf p. 14 (4746 car.) avec (2400, 360) -> 3 chunks c0, c1, c2 partageant 360 caractères à chaque jonction.",
        limitCase:
          "Page de longueur exacte L = 2400 caractères : à idx=0, 0 + 2400 >= 2400 est vrai, donc 1 seul chunk c0 est produit (pas de c1 commençant à 2040).",
        closeCounterExample: {
          caseText:
            "Une variante de chunk_pages qui utilise `for idx in range(0, len(page.text), chunk_size - overlap)` SANS la garde `if idx + chunk_size >= len(page.text): break`, sur L = 4746, chunk_size = 1200, overlap = 300.",
          failedCriterion:
            "Violation de la garde de fin : elle produit un 6e chunk c5 (idx=4500, 246 car.) dont 100 % du texte était déjà contenu dans c4 (idx=3600..4746)."
        },
        oneSentenceDefinition:
          "Le chunking par fenêtre glissante avance d'un pas (chunk_size - overlap) sur chaque page jusqu'à ce que la fenêtre atteigne la fin du texte, garantissant continuité contextuelle et identifiants déterministes sans queue redondante."
      },

      misconceptions: [
        {
          myth: "La garde `if idx + chunk_size >= len(page.text): break` risque d'oublier les derniers caractères de la page.",
          whySeductive:
            "Voir un `break` au milieu d'une boucle `for` donne l'impression qu'on interrompt la lecture avant la fin.",
          whereItBreaks:
            "Dans c2 de DOCUMENTATION-CLUSTERCOCKPIT.pdf p. 14 (idx=4080, len=4746), la tranche Python `page.text[4080:6480]` a déjà été extraite et ajoutée à `chunks` AVANT le test `break`.",
          mechanism:
            "En Python, `text[idx : idx + chunk_size]` borne automatiquement la tranche à `len(text)`. Quand `idx + chunk_size >= len(text)`, le chunk courant vient déjà de consommer tout le reste jusqu'au dernier caractère."
        },
        {
          myth: "Doubler chunk_overlap_chars (de 360 à 720) ne change pas le nombre total de chunks générés.",
          whySeductive:
            "On perçoit l'overlap comme une simple marge décorative ajoutée autour de chunks déjà fixés.",
          whereItBreaks:
            "Sur une page de 4746 caractères avec chunk_size=2400 : à overlap=360 (step=2040) on a 3 chunks ; si overlap=1200 (step=1200) on obtient 3 chunks aussi, mais à overlap=1800 (step=600) on passe à 5 chunks — plus d'overlap réduit step et multiplie les appels d'embeddings.",
          mechanism:
            "Comme step = chunk_size - overlap, augmenter l'overlap diminue le pas d'avancement et augmente directement le nombre de fenêtres nécessaires pour parcourir la page."
        }
      ],

      tradeoffs: {
        lifecycleRole:
          "Étape 2 : conditionne la granularité de toute l'indexation ChromaDB, le coût d'embedding et la précision du retrieval (Precision@5 vs Recall@5).",
        gained:
          "Simplicité O(N) déterministe, zéro dépendance NLP externe, et récupération des informations situées près des coupures grâce aux 15 % d'overlap.",
        paid:
          "Coupures aveugles au milieu des phrases ou lignes de tableaux et surcoût d'indexation proportionnel à 1 / (1 - overlap/chunk_size) (~+17.6 % de texte indexé à 15 % d'overlap).",
        breaksOutsideBounds:
          "Si overlap >= chunk_size, step <= 0 provoque une ValueError / boucle infinie dans range() ; si chunk_size est trop grand (> 6000 car.), le signal sémantique de plusieurs sections se dilue.",
        repoAnchors: [
          {
            file: "src/rag_sc26/chunking.py",
            symbol: "chunk_pages",
            detail: "step = chunk_size - overlap, chunk_id '{source}::p{page}::c{idx // step}', garde idx + chunk_size >= len(page.text)"
          },
          {
            file: "src/rag_sc26/visualize.py",
            symbol: "visualize_step2 / _compute_overlap_len",
            detail: "Génère reports/step2_chunking.html avec surlignage visuel des zones de chevauchement"
          },
          {
            file: "tests/test_baseline.py",
            symbol: "test_chunk_pages_with_overlap",
            detail: "Teste chunk_size=12, overlap=2 sur 30 caractères et vérifie chunk_id et préfixe '01'"
          }
        ]
      },

      visualization: {
        id: "viz-c03",
        title: "Laboratoire interactif : Fenêtre glissante, Step & Overlap",
        objective:
          "Manipuler chunk_size et overlap sur un extrait réel SC26 pour voir évoluer step, le nombre de chunks c0..ck, la bande d'overlap et le sauvetage d'une phrase coupée.",
        predictPrompt:
          "Avant de déplacer les curseurs, prédis : si tu passes overlap de 0 à 360 sur un texte de 3000 caractères (chunk_size=1200), combien de chunks seront créés ?"
      },

      quiz: {
        hingeQuestion: {
          question:
            "Dans `chunk_pages`, un étudiant écrit `chunk_id=f\"{page.source}::p{page.page}::c{idx}\"` au lieu de `c{idx // step}` (avec `chunk_size=2400`, `overlap=360`). Quelle conséquence directe observe-t-on ?",
          options: [
            {
              id: "A",
              label:
                "Les identifiants restent uniques mais affichent c0, c2040, c4080 (décalage de caractère) au lieu de c0, c1, c2 (rang du chunk), brisant la correspondance directe avec `chunk_index`.",
              isCorrect: true,
              misconceptionTag: "Maitrise_Index_Vs_Offset",
              feedback:
                "Exact : `idx` est un décalage en caractères (0, 2040, 4080), tandis que `idx // step` donne le rang ordinal 0, 1, 2 stocké aussi dans `chunk_index`."
            },
            {
              id: "B",
              label:
                "Deux chunks de la même page reçoivent le même chunk_id et s'écrasent mutuellement dans ChromaDB.",
              isCorrect: false,
              misconceptionTag: "Confusion_Unicite_ID",
              feedback:
                "Tant que step > 0, `idx` est strictement croissant donc unique ; le défaut porte sur la sémantique de numérotation (`c2040` au lieu de `c1`), pas sur une collision d'ID."
            },
            {
              id: "C",
              label:
                "La longueur de l'overlap entre c0 et c1 passe automatiquement à 0 caractère.",
              isCorrect: false,
              misconceptionTag: "Confusion_ID_Et_Slice",
              feedback:
                "Le découpage `page.text[idx:idx + chunk_size]` ne dépend pas de la chaîne `chunk_id`."
            },
            {
              id: "D",
              label:
                "Pydantic refuse le Chunk car chunk_id exige uniquement un entier après `::c`.",
              isCorrect: false,
              misconceptionTag: "Confusion_Validation_Regex_Pydantic",
              feedback:
                "`Chunk.chunk_id` est typé `str` sans regex imposée dans models.py ; l'erreur ne serait détectée qu'à l'inspection ou dans `test_chunk_pages_with_overlap`."
            }
          ]
        },

        activeExercise: {
          type: "calculation",
          title: "Calculer le nombre exact de chunks produits par chunk_pages()",
          prompt:
            "Estime d'abord l'ordre de grandeur, puis calcule le nombre exact de chunks générés par chunk_pages() sur la page 14 de ClusterCockpit avec ces paramètres de test.",
          codeOrSetup:
            "# Page réelle : DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 14\nL = 4746  # len(page.text)\nchunk_size = 1200\noverlap = 300\n# Algorithme exact de src/rag_sc26/chunking.py :\n# step = chunk_size - overlap\n# for idx in range(0, L, step):\n#     ...\n#     if idx + chunk_size >= L: break",
          magnitudeEstimatePrompt:
            "Avant de dérouler les indices, quel est l'ordre de grandeur du nombre de chunks pour couvrir 4746 caractères avec des fenêtres de 1200 et un overlap de 300 ?",
          magnitudeOptions: [
            {
              id: "M1",
              label: "2 chunks (entre 1 et 2)",
              isCorrect: false,
              feedback:
                "Avec chunk_size = 1200, 2 chunks couvrent au plus 2400 caractères (< 4746)."
            },
            {
              id: "M2",
              label: "Autour de 5 chunks (entre 4 et 7)",
              isCorrect: true,
              feedback:
                "Ordre de grandeur cohérent : step vaut 900, donc ~4746 / 900 donne autour de 5 fenêtres."
            },
            {
              id: "M3",
              label: "Plus de 15 chunks",
              isCorrect: false,
              feedback:
                "15 fenêtres de pas 900 couvriraient plus de 13 000 caractères, bien au-delà de 4746."
            }
          ],
          numericPrompt:
            "Calcule maintenant le nombre exact de chunks produits par chunk_pages() pour L = 4746, chunk_size = 1200, overlap = 300 (en appliquant la garde `if idx + chunk_size >= L: break`).",
          expectedNumber: 5,
          tolerance: 0,
          unit: "chunks",
          commonMistakes: [
            {
              wrongValue: 6,
              tolerance: 0,
              feedback:
                "6 chunks correspond à `range(0, 4746, 900)` SANS la garde de fin `break` : à idx=3600, `3600 + 1200 = 4800 >= 4746` stoppe la boucle et évite un 6e chunk redondant à idx=4500."
            },
            {
              wrongValue: 4,
              tolerance: 0,
              feedback:
                "4 chunks correspond soit à un oubli de l'overlap (`step = 1200` : 0, 1200, 2400, 3600), soit à une troncature entière `4746 // 1200 + 1`. Avec overlap=300, le pas est `step = 1200 - 300 = 900`."
            },
            {
              wrongValue: 3,
              tolerance: 0,
              feedback:
                "3 chunks (3 × 1200 = 3600) ne couvrent même pas les 4746 caractères de la page."
            }
          ],
          hints: [
            "Calcule d'abord step = 1200 - 300 = 900, puis liste les départs idx = 0, 900, 1800...",
            "À chaque départ idx, vérifie si `idx + 1200 >= 4746` : dès que cette inégalité est vraie après avoir émis le chunk courant, la boucle s'arrête."
          ],
          solutionCommented:
            "step = 1200 - 300 = 900\n- c0 : idx = 0    -> [0:1200],    0 + 1200 = 1200 < 4746\n- c1 : idx = 900  -> [900:2100],  900 + 1200 = 2100 < 4746\n- c2 : idx = 1800 -> [1800:3000], 1800 + 1200 = 3000 < 4746\n- c3 : idx = 2700 -> [2700:3900], 2700 + 1200 = 3900 < 4746\n- c4 : idx = 3600 -> [3600:4746], 3600 + 1200 = 4800 >= 4746 -> break !\nTotal = 5 chunks.",
          whyStepQuestion:
            "Pourquoi c4 [3600:4746] rend-il inutile un chunk à idx=4500, et que se passerait-il pour l'overlap avec c4 si on conservait ce 6e chunk ?"
        },

        spacedRecall: [
          {
            cadence: "J+2",
            isBoundary: false,
            question:
              "Comment chunk_pages calcule-t-il le pas d'avancement et le format exact de chunk_id ?",
            expectedKeyPoints: [
              "step = chunk_size - overlap (2400 - 360 = 2040 en v0)",
              "chunk_id = f\"{page.source}::p{page.page}::c{idx // step}\""
            ],
            modelAnswer:
              "Le pas vaut step = chunk_size - overlap (2040 en v0) et l'identifiant vaut `{source}::p{page}::c{idx // step}`, donnant un numéro de chunk séquentiel c0, c1, c2..."
          },
          {
            cadence: "J+2",
            isBoundary: true,
            question:
              "Cas frontière : pour une page de L = 2400 caractères exactement avec (chunk_size=2400, overlap=360), combien de chunks sont produits et pourquoi ?",
            expectedKeyPoints: [
              "1 seul chunk (c0)",
              "À idx = 0, idx + chunk_size = 2400 >= 2400 déclenche break immédiatement après c0"
            ],
            modelAnswer:
              "Un seul chunk c0 est produit : la garde `if idx + chunk_size >= len(page.text): break` s'active dès idx=0 car 2400 >= 2400, empêchant la création d'un second morceau superflu à idx=2040."
          },
          {
            cadence: "J+7",
            isBoundary: false,
            question:
              "Quel double compromis fixe la taille d'un chunk (2400 car. / ~600 tokens) et le taux d'overlap (15 %) ?",
            expectedKeyPoints: [
              "Trop grand : dilue plusieurs sujets dans un seul vecteur et consomme du contexte inutile",
              "Trop petit : coupe les phrases et perd le contexte environnant",
              "Overlap trop grand : multiplie les chunks et le coût d'indexation sans gain Proportionnel"
            ],
            modelAnswer:
              "Un chunk trop grand dilue le vecteur d'embedding ; trop petit, il fragmente les idées. L'overlap à 15 % protège les phrases aux frontières moyennant ~17,6 % de texte indexé en plus."
          }
        ]
      }
    },

    {
      id: "C04",
      theme: "2. Espace Vectoriel & Retrieval",
      title: "Embeddings Vectoriels, Asymétrie & PCA",
      status: "implemented",
      statusLabel: "Implémenté (v0 + Explorer)",
      nature: "processus",
      objective:
        "Expliquer comment gemini-embedding-001 projette texte et requête de façon asymétrique dans un espace normalisé à 3072 dimensions, interpréter l'anisotropie des scores cosinus et situer les limites d'une projection PCA 3D.",
      repoFiles: [
        "src/rag_sc26/index.py",
        "src/rag_sc26/retrieve.py",
        "src/rag_sc26/explore_embeddings.py",
        "reports/embeddings_explorer.html"
      ],

      diagnosticPrediction: {
        scenario:
          "Dans reports/embeddings_explorer.html, tu compares deux chunks qui ne parlent pas du tout du même sujet (un extrait sur ClusterCockpit et un extrait sur le benchmark Llama2 Helma). Tu t'attends peut-être à ce que deux vecteurs indépendants aient un cosinus proche de 0.0.",
        prompt:
          "Dans la collection sc26_v0 (3072 dimensions), autour de quelle valeur se situent réellement les similarités cosinus entre paires de PDF différents, et pourquoi ?",
        options: [
          {
            id: "A",
            label:
              "Autour de 0.0 (entre -0.05 et +0.05), car deux textes sans lien sont géométriquement orthogonaux.",
            isCorrect: false,
            gapFeedback:
              "Cela vaut pour des vecteurs aléatoires isotropes, pas pour les embeddings denses d'un LLM : dans sc26_v0, aucune des 36 315 paires n'est proche de 0 (le minimum absolu est 0.6272 !)."
          },
          {
            id: "B",
            label:
              "Nettement au-dessus de 0 (zone de fond ~0.55–0.65, et moyenne mesurée de 0.7351 entre PDF différents sur SC26), à cause de l'anisotropie de l'espace d'embedding.",
            isCorrect: true,
            gapFeedback:
              "Exact : les vecteurs occupent un cône étroit de l'espace 3072-D (anisotropie), auquel s'ajoute ici un vocabulaire HPC partagé ; l'écart utile se lit donc entre ~0.73 (PDF différents) et ~0.82 (même PDF) ou > 0.85, pas par rapport à 0."
          },
          {
            id: "C",
            label:
              "Toujours négative (environ -0.50) car ChromaDB inverse le signe des vecteurs d'un autre document.",
            isCorrect: false,
            gapFeedback:
              "ChromaDB n'inverse aucun signe ; la similarité cosinus entre vecteurs de texte de gemini-embedding-001 reste positive sur tout le corpus SC26 (min 0.6272, max 0.9561)."
          }
        ],
        observationReveal: {
          actualOutcome:
            "Sur les 36 315 paires de sc26_v0 (270 vecteurs × 3072-D), le cosinus minimal vaut 0.6272, la médiane 0.7524, la moyenne inter-PDF 0.7351 et la moyenne intra-PDF 0.8186.",
          evidenceCodeOrMetric:
            "explore_embeddings.py :: global_stats sc26_v0 :\n  min=0.6272 | p10=0.7032 | median=0.7524 | p90=0.8446 | max=0.9561\n  mean_diff_pdf=0.7351 vs mean_same_pdf=0.8186",
          coreTakeaway:
            "À cause de l'anisotropie en 3072-D, un cosinus de 0.63–0.70 ne signifie pas une forte pertinence : il faut toujours calibrer un seuil par rapport à la distribution réelle du corpus."
        }
      },

      coreBlocks: [
        {
          heading: "Vecteurs normalisés 3072-D, produit scalaire et asymétrie RETRIEVAL_*",
          body:
            "embed_texts() appelle gemini-embedding-001 par lots de 50 (batch_size=50) pour transformer chaque texte en vecteur de 3072 flottants de norme unitaire (||v|| = 1, écart-type par composante ≈ 1/√3072 ≈ 0.018). Comme ||A|| = ||B|| = 1, la similarité cosinus se réduit au produit scalaire ∑(a_i × b_i). Point critique du RAG : index.py encode les passages avec task_type='RETRIEVAL_DOCUMENT' tandis que retrieve.py encode la question avec task_type='RETRIEVAL_QUERY'. Cette asymétrie apprend au modèle à rapprocher une question courte d'un paragraphe long qui contient la réponse, plutôt que deux phrases de même style syntaxique.",
          simplificationNote: {
            simplified:
              "On identifie similarité cosinus et produit scalaire car gemini-embedding-001 renvoie des vecteurs déjà normalisés à norme 1.0.",
            omitted:
              "Pour des modèles d'embeddings non normalisés, il faut explicitement diviser le produit scalaire par ||A|| × ||B||."
          }
        },
        {
          heading: "Anisotropie, projection PCA (_pca_3d) et encodage Float32 / Int16",
          body:
            "Dans explore_embeddings.py, _pca_3d(matrix) centre les 270 vecteurs puis applique une décomposition SVD NumPy (np.linalg.svd) pour projeter les 3072 axes sur les 3 directions de variance maximale. Sur sc26_v0, ces 3 composantes capturent 16.04 %, 10.95 % et 3.80 % de la variance, soit 30.79 % au total : près de 70 % de l'information reste donc invisible sur la carte 3D ! Enfin, pour embarquer toutes les données hors-ligne dans embeddings_explorer.html, les vecteurs complets utilisent Float32 (4 octets/dim = 12 288 octets/vecteur) afin de garder des produits scalaires exacts, tandis que la matrice de similarité 270×270 est quantifiée en Int16 (sim × 10000, 2 octets/paire) pour diviser son volume par deux."
        }
      ],

      glossary: [
        {
          term: "Similarité cosinus",
          definition:
            "Cosinus de l'angle θ entre deux vecteurs : cos(θ) = (A · B) / (||A|| ||B||), égal à A · B quand les vecteurs sont unitaires."
        },
        {
          term: "Asymétrie RETRIEVAL_DOCUMENT / RETRIEVAL_QUERY",
          definition:
            "Mode d'embedding Gemini adaptant la projection selon que le texte est un passage stocké ou une question courte."
        },
        {
          term: "Anisotropie",
          definition:
            "Propriété géométrique des embeddings où la majorité des vecteurs pointent dans un même cône étroit, élevant le plancher des cosinus autour de 0.55–0.65+."
        },
        {
          term: "PCA (_pca_3d via SVD)",
          definition:
            "Analyse en Composantes Principales réduisant 3072 dimensions à 3 axes orthogonaux capturant le plus de variance (30.79 % sur sc26_v0)."
        },
        {
          term: "Quantification Float32 vs Int16",
          definition:
            "Stockage sur 4 octets/valeur (précision pleine pour les vecteurs) contre 2 octets/valeur (entiers signés mis à l'échelle ×10000 pour la heatmap)."
        }
      ],

      analogy: {
        difficultyNote:
          "Un espace à 3072 dimensions est impossible à visualiser mentalement, et ses angles suivent des lois contre-intuitives par rapport à la géométrie 2D.",
        sourceDomain:
          "Projeter les ombres de 270 sculptures d'une salle sur un mur plat (PCA) tout en mesurant leurs vrais écarts au laser dans la pièce entière (cosinus 3072-D).",
        mappings: [
          {
            analogue: "Position et orientation exacte de chaque sculpture dans l'espace complet",
            target: "Vecteur normalisé de 3072 dimensions dans sc26_v0"
          },
          {
            analogue: "Ombre projetée sur le mur sous l'angle le plus étalé",
            target: "Projection PCA 2D/3D (_pca_3d) expliquant 30.79 % de la variance"
          },
          {
            analogue: "Mesure au laser de l'angle réel entre deux sculptures",
            target: "Similarité cosinus calculée sur les 3072 composantes Float32"
          }
        ],
        breaksAt: [
          "Dans une salle 3D, deux objets éloignés au hasard peuvent pointer dans des directions opposées (cosinus négatif) ; en 3072-D anisotrope, presque tous les textes pointent dans un cône restreint (min 0.6272 sur SC26).",
          "L'ombre 2D d'une sculpture n'a pas de notion d'asymétrie entre une 'question' et une 'réponse' ; avec Gemini, inverser RETRIEVAL_QUERY et RETRIEVAL_DOCUMENT déplace géométriquement les vecteurs dans des sous-espaces mal alignés."
        ],
        checkQuestion: {
          question:
            "Si deux chunks apparaissent presque superposés sur la carte PCA 3D d'embeddings_explorer.html, que peux-tu conclure avec certitude ?",
          options: [
            {
              id: "A",
              label:
                "Leur similarité cosinus en 3072-D est obligatoirement supérieure à 0.95.",
              isCorrect: false,
              feedback:
                "Deux points peuvent avoir les mêmes coordonnées sur les 3 premiers axes (30.79 % de variance) tout en divergeant fortement sur les 3069 dimensions orthogonales (~69 % de variance restante)."
            },
            {
              id: "B",
              label:
                "Ils partagent des coordonnées proches sur les 3 axes principaux (30.79 % de variance), mais seul le produit scalaire en 3072-D donne leur vraie proximité cosinus.",
              isCorrect: true,
              feedback:
                "Exact : la PCA sert à explorer visuellement la structure globale ; les voisins exacts dans explore_embeddings.py et ChromaDB sont toujours calculés dans l'espace complet à 3072 dimensions."
            },
            {
              id: "C",
              label:
                "Ils proviennent forcément du même document PDF.",
              isCorrect: false,
              feedback:
                "Deux passages techniques de PDF différents peuvent se projeter près l'un de l'autre en PCA, d'autant plus que la projection écrase 69 % de la variance."
            }
          ]
        }
      },

      boundary: {
        variedExamples: [
          {
            context: "Indexation par lots (index.py :: embed_texts)",
            scenario:
              "Envoi des 270 chunks par tranches de 50 avec task_type='RETRIEVAL_DOCUMENT', puis stockage Float32 dans ChromaDB.",
            essentialTraits:
              "Orientation sémantique 'passage documentaire' + normalisation à 3072 dimensions.",
            surfaceTraits:
              "Traitement batch hors-ligne sans contrainte de latence interactive par requête."
          },
          {
            context: "Requête interactive (retrieve.py :: retrieve)",
            scenario:
              "Une question courte (ex. 12 mots) est vectorisée seule avec task_type='RETRIEVAL_QUERY' avant le calcul de distance dans ChromaDB.",
            essentialTraits:
              "Orientation sémantique 'requête' projetée dans le même espace 3072-D de gemini-embedding-001.",
            surfaceTraits:
              "Un seul texte vectorisé par appel, sous contrainte de latence en ligne."
          }
        ],
        typicalCase:
          "Indexer 270 chunks avec RETRIEVAL_DOCUMENT et requêter avec RETRIEVAL_QUERY sur le même modèle gemini-embedding-001 : les paires pertinentes montent au-dessus de la ligne de base anisotrope (~0.75).",
        limitCase:
          "Quantifier la matrice de similarité 270×270 en Int16 (sim * 10000) pour le HTML : l'erreur d'arrondi est <= 0.00005, totalement négligeable pour une carte de chaleur tout en économisant 50 % de mémoire.",
        closeCounterExample: {
          caseText:
            "Utiliser task_type='RETRIEVAL_DOCUMENT' aussi pour la question utilisateur dans retrieve.py (ou comparer directement des coordonnées PCA 3D pour classer les top-5).",
          failedCriterion:
            "Perte de l'alignement asymétrique question/document (ou perte de 69.21 % de la variance en classant sur la PCA 3D au lieu des 3072 dimensions)."
        },
        oneSentenceDefinition:
          "Les embeddings projettent documents et requêtes via des task_type asymétriques dans un espace unitaire 3072-D anisotrope dont la PCA 3D n'offre qu'une ombre partielle (~30.8 % de variance) pour l'exploration visuelle."
      },

      misconceptions: [
        {
          myth: "Une similarité cosinus de 0.65 entre une question et un chunk prouve qu'ils sont très proches sémantiquement.",
          whySeductive:
            "En trigonométrie 2D, cos(θ) = 0.65 correspond à un angle modéré (~49°) et semble bien au-dessus de 0 (orthogonalité).",
          whereItBreaks:
            "Dans sc26_v0, la similarité minimale absolue sur 36 315 paires est 0.6272 et la médiane inter-PDF est ~0.7351. Un score de 0.65 est donc dans la queue basse du corpus !",
          mechanism:
            "L'anisotropie concentre les embeddings textuels dans un sous-cône de ℝ^3072 : la véritable échelle discriminante se situe au-dessus de la médiane du corpus (~0.75–0.90), jamais autour de 0."
        },
        {
          myth: "Les points les plus proches sur le nuage PCA 3D d'embeddings_explorer.html sont nécessairement les plus proches voisins dans ChromaDB.",
          whySeductive:
            "Sur un nuage 3D interactif, la distance euclidienne à l'écran semble refléter fidèlement la proximité réelle des données.",
          whereItBreaks:
            "Avec seulement 16.04 % + 10.95 % + 3.80 % = 30.79 % de variance expliquée, deux chunks écartés selon les composantes PC4..PC3072 peuvent se superposer visuellement en 3D.",
          mechanism:
            "La PCA est une projection orthogonale linéaire qui écrase 3069 dimensions ; c'est pourquoi explore_embeddings.py affiche des liens calculés directement sur sim_matrix en 3072-D."
        }
      ],

      tradeoffs: {
        lifecycleRole:
          "Cœur géométrique du retrieval (#130, explorateur) : détermine comment la pertinence sémantique est encodée avant même d'interroger le LLM générateur.",
        gained:
          "Capture des synonymes et paraphrases (là où une recherche lexicale échoue), alignement asymétrique question->document, et visualisation locale sans appel API via l'explorateur.",
        paid:
          "Coût mémoire/disque important (12 288 octets par vecteur Float32 en 3072-D), dépendance à l'API Gemini à l'indexation/requête, et faiblesse sur les identifiants exacts (codes Ansible, nombres précis).",
        breaksOutsideBounds:
          "Mélanger deux modèles d'embedding différents ou oublier l'encodage asymétrique casse la cohérence des scores ; quantifier les vecteurs bruts en Int16 grossier dégraderait le classement fin.",
        repoAnchors: [
          {
            file: "src/rag_sc26/index.py",
            symbol: "embed_texts",
            detail: "Appels Gemini par lots de 50 avec task_type='RETRIEVAL_DOCUMENT'"
          },
          {
            file: "src/rag_sc26/retrieve.py",
            symbol: "retrieve",
            detail: "Vectorise la question avec task_type='RETRIEVAL_QUERY'"
          },
          {
            file: "src/rag_sc26/explore_embeddings.py",
            symbol: "_pca_3d / build_explorer_payload",
            detail: "SVD NumPy 3D (30.79 % var.), stats sur 36 315 paires, base64 Float32 et Int16"
          }
        ]
      },

      visualization: {
        id: "viz-c04",
        title: "Laboratoire Vecteur Cosinus, Anisotropie 3072-D & PCA",
        objective:
          "Comparer l'angle θ sur le cercle unité, l'effet du plancher d'anisotropie (0.55–0.65+ vs 0.0), l'asymétrie QUERY/DOCUMENT et la perte de variance en projection PCA.",
        predictPrompt:
          "Avant de bouger le curseur d'angle θ, prédis : à quel angle θ obtient-on le plancher réel sc26_v0 (cos θ ≈ 0.63) par rapport à l'orthogonalité théorique (90°) ?"
      },

      quiz: {
        hingeQuestion: {
          question:
            "Dans `explore_embeddings.py`, pourquoi les vecteurs individuels sont-ils encodés en `Float32` (`<f4`) alors que la matrice de similarité N×N est encodée en `Int16` (`<i2`, `sim * 10000`) ?",
          options: [
            {
              id: "A",
              label:
                "ChromaDB ne sait lire que du Float32 tandis que JavaScript ne supporte que les entiers 16 bits.",
              isCorrect: false,
              misconceptionTag: "Confusion_Types_JS_Chroma",
              feedback:
                "JavaScript lit les deux formats via `Float32Array` et `Int16Array` ; ce choix porte sur le compromis entre précision des produits scalaires et taille du fichier HTML."
            },
            {
              id: "B",
              label:
                "Les vecteurs ont des composantes minuscules (écart-type ~0.018) qui exigent la précision Float32 pour les sommes ∑(a_i × b_i), tandis que les scores cosinus dans [-1, 1] supportent l'arrondi à 10^-4 en Int16 et économisent 50 % d'octets sur N×N.",
              isCorrect: true,
              misconceptionTag: "Maitrise_Quantification_Float32_Int16",
              feedback:
                "Exact : préserver la précision des 3072 coordonnées évite la dérive d'arrondi sur le produit scalaire, alors que sim_matrix (déjà calculée) ne sert qu'à l'affichage rapide à 4 décimales."
            },
            {
              id: "C",
              label:
                "L'encodage Int16 supprime automatiquement l'anisotropie des scores cosinus.",
              isCorrect: false,
              misconceptionTag: "Confusion_Quantification_Anisotropie",
              feedback:
                "Multiplier par 10 000 et arrondir ne change pas la distribution des similarités : `sim / 10000` reproduit les mêmes valeurs anisotropes à 0.0001 près."
            },
            {
              id: "D",
              label:
                "Float32 est utilisé uniquement parce que la PCA nécessite des nombres entiers négatifs.",
              isCorrect: false,
              misconceptionTag: "Confusion_PCA_Types",
              feedback:
                "La PCA est déjà calculée en NumPy côté Python avant l'encodage base64."
            }
          ]
        },

        activeExercise: {
          type: "calculation",
          title: "Dimensionner la mémoire des vecteurs Float32 de sc26_v0",
          prompt:
            "Estime d'abord l'ordre de grandeur, puis calcule la taille exacte en kilooctets (1 Ko = 1024 octets) du tableau `embeddings_b64` décodé en Float32 pour la collection sc26_v0.",
          codeOrSetup:
            "# Métadonnées réelles de build_explorer_payload(Settings()) :\nN = 270        # nombre de chunks dans sc26_v0\nD = 3072       # dimension de gemini-embedding-001\n# Encodage Float32 ('<f4') = 4 octets par composante\n# 1 Ko = 1024 octets",
          magnitudeEstimatePrompt:
            "Avant le calcul exact, quel ordre de grandeur représente la matrice brute des 270 vecteurs × 3072 dimensions en Float32 ?",
          magnitudeOptions: [
            {
              id: "M1",
              label: "Moins de 100 Ko",
              isCorrect: false,
              feedback:
                "Un seul vecteur de 3072 flottants pèse déjà plus de 10 Ko ; 270 vecteurs dépassent largement 100 Ko."
            },
            {
              id: "M2",
              label: "Quelques milliers de Ko (environ 3 Mo)",
              isCorrect: true,
              feedback:
                "Ordre de grandeur cohérent : ~12 Ko par vecteur × 270 donne un peu plus de 3000 Ko (~3.16 Mo)."
            },
            {
              id: "M3",
              label: "Environ 300 000 Ko (~300 Mo)",
              isCorrect: false,
              feedback:
                "300 Mo correspondrait à ~25 000 vecteurs, pas 270."
            }
          ],
          numericPrompt:
            "Calcule la taille totale exacte en Ko (avec 1 Ko = 1024 octets) de N = 270 vecteurs de dimension D = 3072 en Float32 (4 octets par flottant).",
          expectedNumber: 3240,
          tolerance: 2,
          unit: "Ko",
          commonMistakes: [
            {
              wrongValue: 810,
              tolerance: 2,
              feedback:
                "810 Ko correspond à `270 * 3072 / 1024` : tu as oublié de multiplier par 4 octets par flottant Float32."
            },
            {
              wrongValue: 1620,
              tolerance: 2,
              feedback:
                "1620 Ko correspond à 2 octets par composante (Int16) au lieu de 4 octets pour Float32."
            },
            {
              wrongValue: 12,
              tolerance: 1,
              feedback:
                "12 Ko est la taille d'un seul vecteur (`3072 * 4 / 1024 = 12 Ko`), pas celle des N = 270 vecteurs de sc26_v0."
            },
            {
              wrongValue: 3318,
              tolerance: 5,
              feedback:
                "3317.76 utilise le facteur décimal 1000 au lieu de 1024 octets par Ko demandé dans l'énoncé."
            }
          ],
          hints: [
            "Calcule d'abord la taille d'un seul vecteur en Ko : `3072 * 4 / 1024` (remarque que 3072 / 1024 = 3).",
            "Multiplie ensuite la taille d'un vecteur (12 Ko) par N = 270 vecteurs."
          ],
          solutionCommented:
            "Octets par vecteur = 3072 × 4 = 12 288 octets\nEn Ko (÷ 1024) : 12 288 / 1024 = 12 Ko par vecteur\nTotal pour 270 vecteurs = 270 × 12 = 3 240 Ko (soit 3 317 760 octets ≈ 3.16 Mo).",
          whyStepQuestion:
            "Dans `sc26_v0`, pourquoi le dossier `chroma_db/` pèse-t-il au total ~24.7 Mo sur disque (dont ~21.3 Mo pour `chroma.sqlite3`) alors que les 270 vecteurs bruts ne pèsent que 3.16 Mo ?"
        },

        spacedRecall: [
          {
            cadence: "J+2",
            isBoundary: false,
            question:
              "Quel paramètre distingue l'appel à `embed_texts` dans index.py de celui dans retrieve.py, et quel est son rôle ?",
            expectedKeyPoints: [
              "task_type='RETRIEVAL_DOCUMENT' à l'indexation vs task_type='RETRIEVAL_QUERY' à la requête",
              "Projette questions courtes et passages longs dans un espace asymétrique adapté au retrieval"
            ],
            modelAnswer:
              "index.py passe task_type='RETRIEVAL_DOCUMENT' et retrieve.py passe task_type='RETRIEVAL_QUERY'. Cette asymétrie aligne une question courte vers les passages qui y répondent plutôt que vers d'autres questions."
          },
          {
            cadence: "J+2",
            isBoundary: true,
            question:
              "Cas frontière : dans sc26_v0, une paire de chunks obtient un cosinus de 0.64. Pourquoi est-ce trompeur d'interpréter 0.64 comme '64 % de similarité forte' ?",
            expectedKeyPoints: [
              "L'espace 3072-D est anisotrope : les paires sans rapport ont un plancher autour de 0.55–0.65",
              "Sur sc26_v0, le minimum est 0.6272 et la médiane est 0.7524 : 0.64 est donc très bas dans la distribution"
            ],
            modelAnswer:
              "À cause de l'anisotropie en 3072-D, les vecteurs se concentrent dans un cône restreint : sur sc26_v0, le min est 0.6272 et la médiane 0.7524. Un score de 0.64 se situe donc tout en bas de la distribution du corpus."
          },
          {
            cadence: "J+7",
            isBoundary: false,
            question:
              "Combien de variance expliquent les 3 composantes PCA dans sc26_v0, et quelle règle de prudence cela impose-t-il lors de l'inspection visuelle ?",
            expectedKeyPoints: [
              "16.04 % + 10.95 % + 3.80 % = 30.79 % de variance expliquée",
              "Près de 70 % de la variance reste hors projection : la proximité apparente en 3D ne remplace pas le score cosinus exact en 3072-D"
            ],
            modelAnswer:
              "La PCA 3D ne capture que 30.79 % de la variance de sc26_v0. Il faut donc lire les plus proches voisins via les scores cosinus 3072-D exacts et ne pas juger la pertinence uniquement sur la distance à l'écran."
          }
        ]
      }
    },

    {
      id: "C05",
      theme: "2. Espace Vectoriel & Retrieval",
      title: "Base Vectorielle ChromaDB, HNSW & Idempotence",
      status: "implemented",
      statusLabel: "Implémenté (v0)",
      nature: "procédure",
      objective:
        "Configurer une collection ChromaDB persistante en distance cosinus (HNSW) et rendre l'indexation strictement idempotente grâce à upsert suivi de la purge des identifiants obsolètes.",
      repoFiles: [
        "src/rag_sc26/index.py",
        "src/rag_sc26/visualize.py",
        "chroma_db/",
        "reports/step3_index.html"
      ],

      diagnosticPrediction: {
        scenario:
          "Tu modifies SCC26_Final_Hardware_Architecture__Edit_.pdf en supprimant sa page 2 (le PDF passe de 4 chunks à 3 chunks : p1::c0, p1::c1, p1::c2), puis tu relances `index_chunks(chunks, settings)`.",
        prompt:
          "Que se passerait-il dans la collection ChromaDB `sc26_v0` si `index_chunks` exécutait uniquement `collection.upsert(...)` SANS les lignes de purge `stale_ids = list(existing_ids - new_ids)` ?",
        options: [
          {
            id: "A",
            label:
              "ChromaDB supprimerait automatiquement l'ancien chunk p2::c0 car il ne figure plus dans le nouvel appel upsert.",
            isCorrect: false,
            gapFeedback:
              "upsert() insère les nouveaux IDs et met à jour ceux fournis en paramètre, mais ne sait pas quels anciens IDs proviennent d'une exécution précédente à effacer : il ne touche jamais aux IDs absents de l'appel."
          },
          {
            id: "B",
            label:
              "Le chunk obsolète p2::c0 resterait stocké comme un « chunk fantôme » dans sc26_v0 (270 entrées au lieu de 269) et pourrait continuer à être retourné par retrieve().",
            isCorrect: true,
            gapFeedback:
              "Exact : sans calcul du différentiel `existing_ids - new_ids` suivi de `collection.delete(ids=stale_ids)`, toute page supprimée ou tout changement de `chunk_size` laisse des vecteurs périmés en base."
          },
          {
            id: "C",
            label:
              "ChromaDB lèverait une DuplicateIDError sur les 269 autres chunks inchangés.",
            isCorrect: false,
            gapFeedback:
              "Une erreur de doublon se produit avec `collection.add()`, pas avec `collection.upsert()` qui met justement à jour les IDs existants."
          }
        ],
        observationReveal: {
          actualOutcome:
            "Dans index.py, `collection.upsert(...)` met à jour les chunks présents et `stale_ids = list(existing_ids - new_ids)` supprime tout ID périmé, maintenant l'exacte égalité entre la sortie de chunk_pages (270 chunks) et sc26_v0.",
          evidenceCodeOrMetric:
            "src/rag_sc26/index.py :: lignes 71-75 :\n  new_ids = {chunk.chunk_id for chunk in chunks}\n  existing_ids = set(collection.get(include=[])['ids'])\n  stale_ids = list(existing_ids - new_ids)\n  if stale_ids:\n      collection.delete(ids=stale_ids)",
          coreTakeaway:
            "Une ré-indexation vraiment idempotente exige deux opérations : `upsert` pour créer/mettre à jour sans doublon, ET `delete(existing_ids - new_ids)` pour purger les chunks disparus."
        }
      },

      coreBlocks: [
        {
          heading: "Stockage persistant ChromaDB (SQLite + graphe HNSW cosinus)",
          body:
            "index_chunks() ouvre un client local `chromadb.PersistentClient(path=settings.chroma_dir)` qui écrit dans `chroma_db/` (~24.7 Mo au total) sans aucun serveur externe. ChromaDB combine deux moteurs : `chroma.sqlite3` (~21.3 Mo) stocke les identifiants, textes bruts et métadonnées (`source`, `page`, `chunk_index`), tandis que des fichiers binaires adjacents maintiennent l'index vectoriel HNSW (Hierarchical Navigable Small World) configuré avec `metadata={'hnsw:space': 'cosine'}`. HNSW organise les 270 vecteurs 3072-D en graphe hiérarchique : lors d'une requête, il navigue des couches éparses vers le voisinage local au lieu de scanner linéairement toute la base, au prix d'une recherche approchée (ANN).",
          simplificationNote: {
            simplified:
              "On oppose ici HNSW (navigation dans un graphe) à un scan linéaire exhaustif.",
            omitted:
              "Avec seulement N = 270 vecteurs en v0, les paramètres HNSW par défaut retournent quasi exactement les mêmes top-k qu'un scan exact, mais l'écart ANN compte dès des dizaines de milliers de chunks."
          }
        },
        {
          heading: "Idempotence réelle : upsert + purge des identifiants obsolètes",
          body:
            "Relancer `cli.py ingest` deux fois de suite doit laisser `sc26_v0` dans exactement le même état. Utiliser `collection.add()` échouerait ou dupliquerait les vecteurs selon les IDs. `collection.upsert()` résout les créations et mises à jour grâce aux clés déterministes `{source}::p{page}::c{chunk_index}` : un chunk modifié conserve son ID et voit son texte et son vecteur remplacés. Toutefois, si un PDF est supprimé, raccourci, ou si `chunk_size_chars` augmente (réduisant le nombre de chunks par page), les anciens IDs en trop survivraient. Les lignes 71–75 d'index.py calculent donc l'ensemble `stale_ids = list(existing_ids - new_ids)` et appellent `collection.delete(ids=stale_ids)`."
        }
      ],

      glossary: [
        {
          term: "PersistentClient (ChromaDB)",
          definition:
            "Mode embarqué de ChromaDB persistant SQLite et index vectoriels directement dans un dossier local (chroma_db/)."
        },
        {
          term: "HNSW (hnsw:space='cosine')",
          definition:
            "Index de plus proches voisins approchés (ANN) basé sur un graphe navigable multicouche utilisant la distance cosinus (1 - cos θ)."
        },
        {
          term: "Idempotence",
          definition:
            "Propriété d'une opération (ici index_chunks) dont l'exécution répétée 1 fois ou N fois sur les mêmes PDF produit exactement le même état final."
        },
        {
          term: "collection.upsert()",
          definition:
            "Opération atomique d'insertion si l'ID est absent, ou de mise à jour (vecteur, texte, métadonnées) si l'ID existe déjà."
        },
        {
          term: "Stale IDs (chunks fantômes)",
          definition:
            "Identifiants présents dans ChromaDB (`existing_ids`) qui n'appartiennent plus au découpage courant (`new_ids`) et doivent être purgés par `collection.delete`."
        }
      ],

      workedExample: {
        title: "Exécuter index_chunks de manière idempotente après modification d'un corpus",
        context:
          "sc26_v0 contient initialement 270 IDs dont `Doc.pdf::p2::c0`, `Doc.pdf::p2::c1`, `Doc.pdf::p2::c2`. On passe `chunk_size` de 1500 à 3000 : la page 2 n'a plus que `Doc.pdf::p2::c0`.",
        decisionPoints: [
          {
            step: "1. Configurer l'espace métrique dès get_or_create_collection",
            choice:
              "Je passe `metadata={'hnsw:space': 'cosine'}` à la création de la collection.",
            rationale:
              "Par défaut ChromaDB utilise la distance L2 (euclidienne) ; la métrique ne peut pas être changée une fois la collection créée, et retrieve.py suppose `score = 1.0 - distance` cosinus."
          },
          {
            step: "2. Exécuter collection.upsert(...) avec les chunk_id déterministes",
            choice:
              "J'envoie les nouveaux ids, embeddings, documents et metadatas (`source`, `page`, `chunk_index`) via `upsert` plutôt que `add`.",
            rationale:
              "`Doc.pdf::p2::c0` existait déjà avec l'ancien texte (1500 car.) ; `upsert` remplace proprement son contenu par le nouveau texte (3000 car.) sans lever d'erreur d'ID dupliqué."
          },
          {
            step: "3. Purger le différentiel `existing_ids - new_ids`",
            choice:
              "Je lis uniquement les IDs (`collection.get(include=[])['ids']`), je calcule `stale_ids = {'Doc.pdf::p2::c1', 'Doc.pdf::p2::c2'}`, puis j'appelle `collection.delete(ids=stale_ids)`.",
            rationale:
              "Passer `include=[]` évite de charger 270 vecteurs de 3072 flottants en RAM ; supprimer `stale_ids` empêche ces anciens fragments de polluer les futures recherches."
          }
        ]
      },

      analogy: {
        difficultyNote:
          "On confond souvent `upsert` (qui gère les ajouts et modifications) avec une synchronisation miroir complète (qui gère aussi les suppressions).",
        sourceDomain:
          "Mettre à jour la carte d'un restaurant avec un tampon encreur : on réimprime les plats modifiés à leur numéro de ligne, puis on raye les anciens numéros qui n'existent plus.",
        mappings: [
          {
            analogue: "Numéro de ligne stable sur la carte (ligne #14)",
            target: "chunk_id déterministe (ex. HPC-WORKSPACE.pdf::p14::c0)"
          },
          {
            analogue: "Réécrire le plat à la ligne #14 sans créer une deuxième ligne #14",
            target: "collection.upsert(ids=..., embeddings=..., documents=...)"
          },
          {
            analogue: "Rayer en fin de liste les lignes #28 et #29 du menu précédent",
            target: "stale_ids = list(existing_ids - new_ids); collection.delete(ids=stale_ids)"
          },
          {
            analogue: "Index thématique par grands rayons puis par étagères (HNSW)",
            target: "Graphe HNSW accélérant la recherche sans relire toute la carte"
          }
        ],
        breaksAt: [
          "Sur une carte papier, changer un ingrédient ne déplace pas l'emplacement physique du plat sur la feuille ; dans ChromaDB, changer un mot du chunk recalcule son embedding et déplace ses liens dans le graphe HNSW.",
          "Un index papier alphabétique est exact ; HNSW est un index approché (ANN) qui peut manquer un voisin très rarement si les paramètres de construction/exploration sont trop bas sur de très grands corpus."
        ],
        checkQuestion: {
          question:
            "Pourquoi l'analogie de la carte de restaurant casse-t-elle si l'on modifie le texte du chunk `p14::c0` sans changer son `chunk_id` ?",
          options: [
            {
              id: "A",
              label:
                "ChromaDB ne met à jour que les liens du graphe HNSW et laisse l'ancien texte dans SQLite.",
              isCorrect: false,
              feedback:
                "upsert() met bien à jour ensemble le vecteur (HNSW), le document et les métadonnées (SQLite)."
            },
            {
              id: "B",
              label:
                "Contrairement à une ligne fixe sur papier, l'embedding doit être recalculé et réinséré dans le graphe HNSW pour que sa position géométrique reflète le nouveau sens.",
              isCorrect: true,
              feedback:
                "Exact : `index_chunks` recalcule les embeddings via `embed_texts` avant `upsert`, afin que SQLite et les arêtes HNSW restent cohérents."
            },
            {
              id: "C",
              label:
                "ChromaDB interdit de modifier le texte d'un chunk une fois son ID créé.",
              isCorrect: false,
              feedback:
                "C'est précisément le rôle de `collection.upsert()` de remplacer les données associées à un ID existant."
            }
          ]
        }
      },

      boundary: {
        variedExamples: [
          {
            context: "Ré-exécution identique de cli.py ingest sur les 4 PDF SC26 inchangés",
            scenario:
              "270 new_ids == 270 existing_ids -> stale_ids est vide ([]), aucun delete exécuté, collection.count() reste 270.",
            essentialTraits:
              "upsert met à jour les 270 entrées en place et `existing_ids - new_ids` vaut l'ensemble vide.",
            surfaceTraits:
              "Aucun fichier n'a changé ; l'état final est identique au départ."
          },
          {
            context: "Retrait d'un PDF ou passage de chunk_size_chars=2400 à 4800",
            scenario:
              "Le corpus passe de 270 chunks à 178 chunks : les 92 anciens chunk_id (`c1`, `c2`...) n'apparaissent plus dans new_ids.",
            essentialTraits:
              "`existing_ids - new_ids` isole exactement les 92 IDs obsolètes et `collection.delete(ids=stale_ids)` ramène la base à 178 vecteurs.",
            surfaceTraits:
              "Changement d'hyperparamètre de chunking sans suppression de fichier."
          }
        ],
        typicalCase:
          "index_chunks(chunks, settings) sur sc26_v0 : crée la collection cosine, upsert 270 chunks avec métadonnées {source, page, chunk_index} et vérifie stale_ids.",
        limitCase:
          "Collection fraîchement créée (`existing_ids == new_ids` juste après le premier `upsert`) : `stale_ids` est vide, donc `if stale_ids:` évite d'appeler `collection.delete(ids=[])` (qui lèverait une erreur ou serait inutile).",
        closeCounterExample: {
          caseText:
            "Remplacer `collection.upsert` par `collection.add` (ou supprimer la purge `stale_ids`) dans index_chunks.",
          failedCriterion:
            "Perte d'idempotence : soit une seconde exécution échoue/duplique sur les IDs existants (`add`), soit les anciens chunks survivent après réduction du corpus (absence de purge)."
        },
        oneSentenceDefinition:
          "Une indexation ChromaDB est idempotente lorsqu'elle combine un espace cosinus HNSW, des IDs déterministes mis à jour par `upsert` et la suppression explicite du différentiel `existing_ids - new_ids`."
      },

      misconceptions: [
        {
          myth: "`collection.upsert()` suffit à lui seul pour garder ChromaDB synchronisée quand on modifie ou raccourcit des PDF.",
          whySeductive:
            "Le mot « synchronisation » ou « upsert » évoque souvent un remplacement complet de la table.",
          whereItBreaks:
            "Si `DOCUMENTATION-CLUSTERCOCKPIT.pdf` passe de 71 à 65 pages ou si `chunk_size` double, les anciens chunks des pages 66–71 (ou les anciens `c1`/`c2`) restent présents et faussent `retrieve()`.",
          mechanism:
            "`upsert` opère uniquement sur l'ensemble `new_ids` qu'on lui transmet ; seule la différence ensembliste `existing_ids - new_ids` détecte ce qui doit disparaître."
        },
        {
          myth: "La métrique `hnsw:space='cosine'` signifie que ChromaDB stocke et renvoie directement la similarité cosinus (plus grand = meilleur).",
          whySeductive:
            "On associe spontanément « cosine » à la similarité cosinus (+1 pour identique, 0 pour orthogonal).",
          whereItBreaks:
            "Si `retrieve()` retournait `dist` directement au lieu de `1.0 - dist`, le chunk le plus pertinent aurait un score proche de 0.05 et le moins pertinent 0.37.",
          mechanism:
            "ChromaDB manipule des distances (`distance = 1.0 - cosine_similarity`), où 0.0 signifie vecteurs identiques. C'est pourquoi `retrieve.py` convertit explicitement `score = 1.0 - dist`."
        }
      ],

      tradeoffs: {
        lifecycleRole:
          "Étape 3 (persistance & indexation) : sépare le calcul coûteux des embeddings de l'interrogation rapide et fournit le filtrage par métadonnées (`source`, `page`) pour l'Agent #133.",
        gained:
          "Zéro serveur à administrer (fichier SQLite + HNSW local), ré-indexation relançable sans doublon ni fantôme, et filtrage natif sur métadonnées.",
        paid:
          "Verrouillage sur disque mono-nœud, coût d'API Gemini si l'on ré-embedde tout le corpus à chaque `ingest` (aucun cache d'embeddings par hash de texte en v0), et espace disque ~24.7 Mo pour 270 chunks.",
        breaksOutsideBounds:
          "À très grande échelle (millions de vecteurs), un PersistentClient local sature la RAM/I/O et `existing_ids = set(collection.get(include=[])['ids'])` doit être paginé ; de plus, changer `hnsw:space` exige de recréer la collection.",
        repoAnchors: [
          {
            file: "src/rag_sc26/index.py",
            symbol: "index_chunks",
            detail: "PersistentClient, hnsw:space='cosine', upsert et delete(stale_ids)"
          },
          {
            file: "chroma_db/",
            symbol: "sc26_v0 (chroma.sqlite3 + index HNSW)",
            detail: "270 vecteurs × 3072 dims persistés sur disque (~24.7 Mo)"
          },
          {
            file: "src/rag_sc26/visualize.py",
            symbol: "visualize_step3",
            detail: "Relit ChromaDB pour vérifier count, dimension, métadonnées et générer step3_index.html"
          }
        ]
      },

      visualization: {
        id: "viz-c05",
        title: "Simulateur d'idempotence ChromaDB : add() vs upsert() + purge stale_ids",
        objective:
          "Suivre l'état exact des IDs en base entre l'indexation initiale et une ré-indexation après modification d'un PDF, et comparer HNSW à un scan complet.",
        predictPrompt:
          "Avant de passer à l'étape 'PDF modifié (page supprimée)', prédis : combien d'IDs restent en base avec add(), upsert() seul, et upsert() + delete(stale_ids) ?"
      },

      quiz: {
        hingeQuestion: {
          question:
            "Lors d'un premier `ingest`, la collection `sc26_v0` contient 270 chunks (`existing_ids`). On réduit ensuite un PDF et `chunk_pages` ne produit plus que 265 chunks (`new_ids`, tous déjà modifiés sur la même plage d'IDs, sauf 5 IDs disparus). Pourquoi l'appel `collection.get(include=[])` dans `index_chunks` précise-t-il `include=[]` ?",
          options: [
            {
              id: "A",
              label:
                "Pour demander uniquement la liste des `ids` sans charger inutilement les 270 vecteurs 3072-D ni les textes depuis SQLite/HNSW.",
              isCorrect: true,
              misconceptionTag: "Maitrise_Purge_Legere_IDs",
              feedback:
                "Exact : le calcul `existing_ids - new_ids` n'a besoin que des chaînes `ids` (toujours retournées par ChromaDB), ce qui évite de transférer plusieurs Mo de vecteurs en mémoire."
            },
            {
              id: "B",
              label:
                "Parce que `include=[]` vide temporairement la collection avant de réinsérer `new_ids`.",
              isCorrect: false,
              misconceptionTag: "Confusion_Get_Vs_Delete",
              feedback:
                "`collection.get(...)` est une lecture seule : elle ne supprime rien ; la suppression vient ensuite uniquement si `stale_ids` est non vide."
            },
            {
              id: "C",
              label:
                "Parce que ChromaDB interdit de lire les embeddings après un `upsert`.",
              isCorrect: false,
              misconceptionTag: "Mythe_Embeddings_Illisibles",
              feedback:
                "`explore_embeddings.py` et `visualize_step3` appellent justement `col.get(include=['embeddings', 'documents', 'metadatas'])` pour relire les vecteurs."
            },
            {
              id: "D",
              label:
                "Pour forcer la reconstruction de l'index HNSW à chaque appel.",
              isCorrect: false,
              misconceptionTag: "Confusion_Lecture_Index_HNSW",
              feedback:
                "`get(include=[])` lit les métadonnées d'ID dans SQLite et ne modifie pas le graphe HNSW."
            }
          ]
        },

        activeExercise: {
          type: "primm",
          title: "Prédire le comportement de index_chunks() lors d'une ré-indexation",
          prompt:
            "Observe ces deux appels consécutifs à `index_chunks` avec des listes de chunks différentes, puis prédis l'état exact final de la collection ChromaDB (`count` et IDs présents).",
          codeOrSetup:
            "# Run 1 : 3 chunks\nchunks_r1 = ['A.pdf::p1::c0', 'A.pdf::p1::c1', 'A.pdf::p2::c0']\nindex_chunks(chunks_r1, settings)\n\n# Run 2 : A.pdf p1 raccourcie (c1 disparaît) + p3 ajoutée\nchunks_r2 = ['A.pdf::p1::c0', 'A.pdf::p2::c0', 'A.pdf::p3::c0']\nindex_chunks(chunks_r2, settings)",
          options: [
            {
              id: "A",
              label:
                "count = 4 : ['A.pdf::p1::c0', 'A.pdf::p1::c1', 'A.pdf::p2::c0', 'A.pdf::p3::c0']",
              isCorrect: false,
              feedback:
                "C'est ce que produirait `upsert()` seul sans la purge `stale_ids`. Ici `existing_ids - new_ids` vaut `{'A.pdf::p1::c1'}` et le supprime."
            },
            {
              id: "B",
              label:
                "count = 3 : ['A.pdf::p1::c0', 'A.pdf::p2::c0', 'A.pdf::p3::c0'] (p1::c1 est purgé, p1::c0 est mis à jour)",
              isCorrect: true,
              feedback:
                "Exact : `upsert` met à jour p1::c0 et p2::c0 et ajoute p3::c0 (existing_ids passe temporairement à 4 IDs), puis `existing_ids - new_ids = {'A.pdf::p1::c1'}` est supprimé par `collection.delete`."
            },
            {
              id: "C",
              label:
                "count = 6 : chaque chunk de Run 2 est dupliqué à côté des 3 chunks de Run 1.",
              isCorrect: false,
              feedback:
                "`upsert` identifie les entrées par `chunk_id` et ne crée jamais de doublon pour `p1::c0` ou `p2::c0`."
            }
          ],
          hints: [
            "Écris l'ensemble `existing_ids` juste APRÈS `collection.upsert` du Run 2 : il contient l'union de Run 1 et Run 2 (4 IDs).",
            "Calcule `existing_ids - new_ids` où `new_ids` est l'ensemble des 3 IDs de `chunks_r2`."
          ],
          solutionCommented:
            "Trace de Run 2 :\n1. collection.upsert(...) met à jour A.pdf::p1::c0 et A.pdf::p2::c0, et insère A.pdf::p3::c0.\n   -> collection contient temporairement {p1::c0, p1::c1, p2::c0, p3::c0} (4 IDs).\n2. new_ids = {p1::c0, p2::c0, p3::c0}\n3. existing_ids = {p1::c0, p1::c1, p2::c0, p3::c0}\n4. stale_ids = ['A.pdf::p1::c1'] -> collection.delete(ids=['A.pdf::p1::c1'])\nÉtat final : 3 chunks exactement, parfaitement alignés sur Run 2.",
          whyStepQuestion:
            "Pourquoi l'ordre `upsert()` AVANT `delete(stale_ids)` (ou à l'inverse `delete` avant `upsert`) préserve-t-il l'idempotence, et quel avantage a `if stale_ids:` quand `stale_ids` est vide ?",
          modifyVisualPrompt:
            "Ouvre l'onglet Visualiser (viz-c05) et déclenche le scénario 'PDF modifié / page supprimée' en comparant le mode Naïf add() au mode Complet upsert() + purge."
        },

        spacedRecall: [
          {
            cadence: "J+2",
            isBoundary: false,
            question:
              "Quelles sont les deux opérations complémentaires qui rendent `index_chunks()` véritablement idempotente dans ChromaDB ?",
            expectedKeyPoints: [
              "collection.upsert(...) avec des chunk_id déterministes pour créer/mettre à jour sans doublons",
              "Purge de stale_ids = list(existing_ids - new_ids) via collection.delete(ids=stale_ids)"
            ],
            modelAnswer:
              "1) collection.upsert() avec des chunk_id déterministes remplace les chunks existants et ajoute les nouveaux ; 2) le calcul de stale_ids = existing_ids - new_ids suivi de collection.delete() supprime les anciens chunks devenus obsolètes."
          },
          {
            cadence: "J+2",
            isBoundary: true,
            question:
              "Cas frontière : que stocke ChromaDB quand `metadata={'hnsw:space': 'cosine'}` est configuré, et que renvoie `collection.query(..., include=['distances'])` pour deux vecteurs identiques ?",
            expectedKeyPoints: [
              "ChromaDB stocke et retourne la distance cosinus (1 - cos θ), pas la similarité",
              "Pour deux vecteurs identiques, distance = 0.0 (donc score = 1.0 - 0.0 = 1.0 dans retrieve.py)"
            ],
            modelAnswer:
              "ChromaDB retourne la distance cosinus `1 - cos(θ)`. Pour deux vecteurs identiques, la distance vaut 0.0, que retrieve.py convertit en score de similarité `1.0 - 0.0 = 1.0`."
          },
          {
            cadence: "J+7",
            isBoundary: false,
            question:
              "Que contient `chroma_db/` sur disque et pourquoi stocke-t-on `source`, `page` et `chunk_index` dans `metadatas` en plus des vecteurs ?",
            expectedKeyPoints: [
              "chroma.sqlite3 (documents, métadonnées, IDs) + fichiers binaires d'index HNSW",
              "source et page permettent la citation [fichier, p. X] et le filtrage natif par document/page prévu pour la couche Agent (#133)"
            ],
            modelAnswer:
              "chroma_db/ combine chroma.sqlite3 (textes et métadonnées) et les segments binaires HNSW. Enregistrer source, page et chunk_index permet à retrieve() de restituer des RetrievedChunk citables et préparera le filtrage par métadonnées de l'Agent (#133)."
          }
        ]
      }
    }
  ];

  dashboard.registerConcepts(conceptsPart1);
})(typeof window !== "undefined" ? window : globalThis);
