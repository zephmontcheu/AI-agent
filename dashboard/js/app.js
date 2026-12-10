(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard) {
    throw new Error("RAGDashboard must be initialized before app.js");
  }

  var el = dashboard.el;
  var svgEl = dashboard.svgEl;
  var clear = dashboard.clear;

  function createInitialSessionState() {
    return {
      level: "Novice",
      readingModeByConcept: Object.create(null),
      activeTabByConcept: Object.create(null),
      understandByConcept: Object.create(null),
      quizByConcept: Object.create(null),
      recallStatus: Object.create(null),
      recallRevealedByConcept: Object.create(null),
      coverageFilter: {
        search: "",
        concept: "ALL",
        status: "ALL"
      },
      recallFilter: "ALL",
      activeVisualizerReset: null
    };
  }

  var sessionState = createInitialSessionState();

  var routeState = {
    view: "concept",
    conceptId: "C01"
  };

  function getUnderstandState(conceptId) {
    if (!sessionState.understandByConcept[conceptId]) {
      sessionState.understandByConcept[conceptId] = {
        justificationDraft: "",
        submittedJustification: "",
        selectedOptionId: null,
        predictionSubmitted: false,
        unlockedStepIndex: 0,
        analogyCheckSelectedId: null,
        showWorkedExample: true
      };
    }
    return sessionState.understandByConcept[conceptId];
  }

  function getReadingMode(conceptId) {
    return sessionState.readingModeByConcept[conceptId] || "guided";
  }

  function getActiveTab(conceptId) {
    return sessionState.activeTabByConcept[conceptId] || "comprendre";
  }

  function parseHash() {
    var raw = (root.location && root.location.hash) || "";
    if (raw === "#coverage") {
      routeState = { view: "coverage", conceptId: routeState.conceptId };
      return;
    }
    if (raw === "#recall") {
      routeState = { view: "recall", conceptId: routeState.conceptId };
      return;
    }
    var match = /^#concept\/(C\d{2})$/i.exec(raw);
    if (match) {
      routeState = { view: "concept", conceptId: match[1].toUpperCase() };
      return;
    }
    routeState = { view: "concept", conceptId: "C01" };
  }

  function navigateTo(hash) {
    if (root.location) {
      if (root.location.hash === hash) {
        parseHash();
        render();
      } else {
        root.location.hash = hash;
      }
    } else {
      parseHash();
      render();
    }
  }

  function updateSessionProgress() {
    var pill = document.getElementById("session-progress");
    if (!pill) return;
    var concepts = dashboard.getConcepts();
    var total = concepts.length || 10;
    var explored = 0;
    for (var i = 0; i < concepts.length; i += 1) {
      var id = concepts[i].id;
      var u = sessionState.understandByConcept[id];
      var q = sessionState.quizByConcept[id];
      var r = sessionState.recallStatus[id];
      if (
        (u && u.predictionSubmitted) ||
        (q && (q.hingeSelectedId || q.exercisePassed)) ||
        r === "mastered"
      ) {
        explored += 1;
      }
    }
    pill.textContent = "Session : " + explored + "/" + total + " explorés";
  }

  function renderSidebar() {
    var globalList = document.getElementById("global-nav-list");
    var themeContainer = document.getElementById("theme-nav-container");
    if (!globalList || !themeContainer) return;

    clear(globalList);
    clear(themeContainer);

    var globalItems = [
      { hash: "#coverage", view: "coverage", code: "100%", label: "Inventaire & Couverture" },
      { hash: "#recall", view: "recall", code: "J+2/7", label: "Récapitulatif & Rappel" }
    ];

    for (var g = 0; g < globalItems.length; g += 1) {
      (function (item) {
        var isActive = routeState.view === item.view;
        globalList.appendChild(
          el("li", null, [
            el(
              "button",
              {
                type: "button",
                className: "nav-btn" + (isActive ? " is-active" : ""),
                "data-nav-hash": item.hash,
                onClick: function () {
                  closeMobileSidebar();
                  navigateTo(item.hash);
                }
              },
              [
                el("span", { className: "nav-id" }, item.code),
                el("span", { className: "nav-title" }, item.label)
              ]
            )
          ])
        );
      })(globalItems[g]);
    }

    var concepts = dashboard.getConcepts();
    var themesOrder = [];
    var byTheme = Object.create(null);

    for (var i = 0; i < concepts.length; i += 1) {
      var c = concepts[i];
      if (!byTheme[c.theme]) {
        byTheme[c.theme] = [];
        themesOrder.push(c.theme);
      }
      byTheme[c.theme].push(c);
    }

    for (var t = 0; t < themesOrder.length; t += 1) {
      var themeName = themesOrder[t];
      var section = el("div", { className: "sidebar-section" });
      section.appendChild(el("div", { className: "sidebar-heading" }, themeName));
      var ul = el("ul", { className: "nav-list" });
      var list = byTheme[themeName];

      for (var k = 0; k < list.length; k += 1) {
        (function (concept) {
          var isActive = routeState.view === "concept" && routeState.conceptId === concept.id;
          var u = sessionState.understandByConcept[concept.id];
          var q = sessionState.quizByConcept[concept.id];
          var r = sessionState.recallStatus[concept.id];
          var dotClass = "nav-status-dot";
          if (
            (u && u.predictionSubmitted) ||
            (q && (q.hingeSelectedId || q.exercisePassed)) ||
            r === "mastered"
          ) {
            dotClass += " is-done";
          } else if (concept.status === "roadmap") {
            dotClass += " is-roadmap";
          }

          ul.appendChild(
            el("li", null, [
              el(
                "button",
                {
                  type: "button",
                  className: "nav-btn" + (isActive ? " is-active" : ""),
                  "data-nav-concept": concept.id,
                  onClick: function () {
                    closeMobileSidebar();
                    navigateTo("#concept/" + concept.id);
                  }
                },
                [
                  el("span", { className: "nav-id" }, concept.id),
                  el("span", { className: "nav-title" }, concept.title),
                  el("span", { className: dotClass, title: concept.statusLabel })
                ]
              )
            ])
          );
        })(list[k]);
      }

      section.appendChild(ul);
      themeContainer.appendChild(section);
    }
  }

  function closeMobileSidebar() {
    var nav = document.getElementById("sidebar-nav");
    var toggle = document.getElementById("sidebar-toggle");
    if (nav) nav.classList.remove("is-open");
    if (toggle) toggle.setAttribute("aria-expanded", "false");
  }

  function renderDiagnosticPrediction(concept, uState, readingMode) {
    var dp = concept.diagnosticPrediction;
    var revealed = readingMode === "review" || uState.predictionSubmitted;

    var card = el("section", { className: "card", "data-testid": "prediction-step" });
    card.appendChild(
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, "Étape 1 — Cas concret & Prédiction avant explication"),
        uState.predictionSubmitted
          ? el("span", { className: "badge badge--ok" }, "Prédiction enregistrée")
          : null
      ])
    );

    card.appendChild(el("p", { className: "prose", style: { marginTop: "0.7rem" } }, dp.scenario));
    card.appendChild(el("p", { style: { fontWeight: "700", margin: "0.5rem 0" } }, dp.prompt));

    if (!uState.predictionSubmitted) {
      card.appendChild(
        el("label", { className: "control-label", for: "pred-justif-" + concept.id }, "Ta justification avant révélation (optionnelle)")
      );
      card.appendChild(
        el("textarea", {
          id: "pred-justif-" + concept.id,
          className: "textarea-input",
          style: { marginTop: "0.35rem", marginBottom: "0.65rem" },
          placeholder: "Explique en une phrase ce que tu t'attends à observer et pourquoi…",
          value: uState.justificationDraft,
          onInput: function (ev) {
            uState.justificationDraft = ev.target.value;
          }
        })
      );
    }

    var optList = el("div", { className: "option-list" });
    var chosenOpt = null;
    for (var i = 0; i < dp.options.length; i += 1) {
      (function (opt) {
        var isSel = uState.selectedOptionId === opt.id;
        if (isSel) chosenOpt = opt;
        var cls = "option-btn";
        if (isSel) {
          cls += opt.isCorrect ? " is-correct" : " is-wrong";
        }
        optList.appendChild(
          el(
            "button",
            {
              type: "button",
              className: cls,
              "data-prediction-option": opt.id,
              disabled: uState.predictionSubmitted,
              onClick: function () {
                uState.selectedOptionId = opt.id;
                uState.submittedJustification = uState.justificationDraft.trim();
                uState.predictionSubmitted = true;
                if (uState.unlockedStepIndex < 1) {
                  uState.unlockedStepIndex = 1;
                }
                updateSessionProgress();
                renderSidebar();
                renderStage();
              }
            },
            [el("span", { className: "code-chip" }, opt.id), el("span", null, opt.label)]
          )
        );
      })(dp.options[i]);
    }
    card.appendChild(optList);

    if (revealed) {
      var rev = dp.observationReveal;
      var compare = el("div", { className: "prediction-compare", "data-testid": "observation-reveal" });

      if (uState.predictionSubmitted && chosenOpt) {
        compare.appendChild(
          el("div", { className: "compare-pane" }, [
            el("strong", null, "Ta prédiction figée (" + chosenOpt.id + ")"),
            el("p", { style: { margin: "0.4rem 0" } }, chosenOpt.label),
            uState.submittedJustification
              ? el("p", { className: "muted", style: { fontSize: "0.85rem", margin: "0.35rem 0 0" } }, [
                  el("strong", null, "Ta justification : "),
                  el("span", null, uState.submittedJustification)
                ])
              : null
          ])
        );
      } else {
        compare.appendChild(
          el("div", { className: "compare-pane" }, [
            el("strong", null, "Mode Révision — Prédiction non figée"),
            el(
              "p",
              { className: "muted", style: { margin: "0.4rem 0 0" } },
              "Tu peux encore cliquer une option ci-dessus pour comparer ton intuition au constat réel du dépôt."
            )
          ])
        );
      }

      compare.appendChild(
        el("div", { className: "compare-pane compare-pane--reveal" }, [
          el("strong", null, "Constat réel dans le dépôt SC26"),
          el("p", { style: { margin: "0.4rem 0" } }, rev.actualOutcome),
          el("pre", { className: "code-block" }, rev.evidenceCodeOrMetric),
          el("p", { style: { margin: "0.5rem 0 0", fontWeight: "600" } }, [
            el("span", { className: "badge badge--accent", style: { marginRight: "0.4rem" } }, "Principe"),
            el("span", null, rev.coreTakeaway)
          ])
        ])
      );

      card.appendChild(compare);

      if (chosenOpt) {
        card.appendChild(
          el(
            "div",
            { className: "feedback-banner " + (chosenOpt.isCorrect ? "is-ok" : "is-gap") },
            [
              el(
                "strong",
                null,
                chosenOpt.isCorrect ? "Analyse de l'écart (prédiction alignée) : " : "Analyse de l'écart (prédiction révisée) : "
              ),
              el("span", null, chosenOpt.gapFeedback)
            ]
          )
        );
      }
    }

    return card;
  }

  function renderCoreModelSection(concept, uState, maxBlocksVisible) {
    var section = el("section", { className: "card", "data-testid": "core-blocks-section" });
    section.appendChild(
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, "Étape 2 — Modèle central & Glossaire")
      ])
    );

    var limit = typeof maxBlocksVisible === "number" ? Math.min(maxBlocksVisible, concept.coreBlocks.length) : concept.coreBlocks.length;
    for (var i = 0; i < limit; i += 1) {
      var blk = concept.coreBlocks[i];
      var blkEl = el("div", { className: "compare-pane", style: { marginTop: "0.75rem" } }, [
        el("h3", { className: "card-title" }, blk.heading),
        el("p", { className: "prose", style: { margin: 0 } }, blk.body)
      ]);
      if (blk.simplificationNote) {
        blkEl.appendChild(
          el("div", { className: "simplification-note" }, [
            el("strong", null, "Simplification étiquetée — Ce qui est simplifié : "),
            el("span", null, blk.simplificationNote.simplified),
            el("span", null, " · "),
            el("strong", null, "Ce qui est omis : "),
            el("span", null, blk.simplificationNote.omitted)
          ])
        );
      }
      section.appendChild(blkEl);
    }

    if (concept.workedExample && (concept.nature === "procédure" || sessionState.level === "Novice")) {
      var we = concept.workedExample;
      var weWrap = el("div", { className: "compare-pane", style: { marginTop: "0.85rem" } });
      weWrap.appendChild(
        el("div", { className: "concept-header-top" }, [
          el("strong", null, "Exemple résolu pas à pas : " + we.title),
          el(
            "button",
            {
              type: "button",
              className: "btn btn-secondary btn-small",
              onClick: function () {
                uState.showWorkedExample = !uState.showWorkedExample;
                renderStage();
              }
            },
            uState.showWorkedExample ? "Replier" : "Afficher"
          )
        ])
      );
      if (uState.showWorkedExample) {
        weWrap.appendChild(el("p", { className: "muted", style: { margin: "0.45rem 0 0.65rem" } }, we.context));
        var dpList = el("div", { className: "decision-list" });
        for (var d = 0; d < we.decisionPoints.length; d += 1) {
          var pt = we.decisionPoints[d];
          dpList.appendChild(
            el("div", { className: "decision-item" }, [
              el("div", { style: { fontWeight: "700" } }, pt.step),
              el("div", null, [el("strong", null, "Choix : "), el("span", null, pt.choice)]),
              el("div", { className: "muted", style: { fontSize: "0.86rem" } }, [
                el("strong", null, "Pourquoi : "),
                el("span", null, pt.rationale)
              ])
            ])
          );
        }
        weWrap.appendChild(dpList);
      }
      section.appendChild(weWrap);
    }

    if (sessionState.level !== "Avancé" && concept.glossary.length > 0) {
      var glossWrap = el("div", { style: { marginTop: "0.9rem" } });
      glossWrap.appendChild(el("h4", { style: { margin: "0 0 0.5rem", fontSize: "0.92rem" } }, "Glossaire du concept"));
      var grid = el("div", { className: "glossary-grid" });
      for (var g = 0; g < concept.glossary.length; g += 1) {
        grid.appendChild(
          el("div", { className: "glossary-item" }, [
            el("div", { className: "glossary-term" }, concept.glossary[g].term),
            el("div", { style: { fontSize: "0.85rem", marginTop: "0.2rem" } }, concept.glossary[g].definition)
          ])
        );
      }
      glossWrap.appendChild(grid);
      section.appendChild(glossWrap);
    }

    return section;
  }

  function renderAnalogySection(concept, uState) {
    var an = concept.analogy;
    var section = el("section", { className: "card", "data-testid": "analogy-section" });
    section.appendChild(
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, "Étape 3 — Analogie bornée & Limites")
      ])
    );
    section.appendChild(
      el("p", { className: "muted", style: { marginTop: "0.55rem" } }, [
        el("strong", null, "Pourquoi c'est contre-intuitif : "),
        el("span", null, an.difficultyNote)
      ])
    );
    section.appendChild(
      el("p", null, [
        el("strong", null, "Domaine source : "),
        el("span", null, an.sourceDomain)
      ])
    );

    var table = el("table", { className: "analogy-map-table" }, [
      el("thead", null, [
        el("tr", null, [el("th", null, "Élément familier (analogie)"), el("th", null, "Mécanisme réel dans RAG SC26")])
      ]),
      el(
        "tbody",
        null,
        an.mappings.map(function (m) {
          return el("tr", null, [el("td", null, m.analogue), el("td", null, m.target)]);
        })
      )
    ]);
    section.appendChild(table);

    var breaksBox = el("div", { className: "feedback-banner is-gap" }, [
      el("strong", null, "Où l'analogie casse (limites explicites) :"),
      el(
        "ul",
        { style: { margin: "0.4rem 0 0", paddingLeft: "1.2rem" } },
        an.breaksAt.map(function (item) {
          return el("li", null, item);
        })
      )
    ]);
    section.appendChild(breaksBox);

    var cq = an.checkQuestion;
    var cqBox = el("div", { className: "compare-pane", style: { marginTop: "0.8rem" } });
    cqBox.appendChild(el("strong", null, "Vérification sur un trait non partagé :"));
    cqBox.appendChild(el("p", { style: { margin: "0.35rem 0 0.5rem" } }, cq.question));

    var optList = el("div", { className: "option-list" });
    var selectedOpt = null;
    for (var i = 0; i < cq.options.length; i += 1) {
      (function (opt) {
        var isSel = uState.analogyCheckSelectedId === opt.id;
        if (isSel) selectedOpt = opt;
        var cls = "option-btn";
        if (isSel) cls += opt.isCorrect ? " is-correct" : " is-wrong";
        optList.appendChild(
          el(
            "button",
            {
              type: "button",
              className: cls,
              "data-analogy-option": opt.id,
              onClick: function () {
                uState.analogyCheckSelectedId = opt.id;
                renderStage();
              }
            },
            [el("span", { className: "code-chip" }, opt.id), el("span", null, opt.label)]
          )
        );
      })(cq.options[i]);
    }
    cqBox.appendChild(optList);

    if (selectedOpt) {
      cqBox.appendChild(
        el("div", { className: "feedback-banner " + (selectedOpt.isCorrect ? "is-ok" : "is-error") }, [
          el("strong", null, selectedOpt.isCorrect ? "Distinction exacte : " : "Transfert abusif de l'analogie : "),
          el("span", null, selectedOpt.feedback)
        ])
      );
    }

    section.appendChild(cqBox);
    return section;
  }

  function renderBoundaryAndTradeoffsSection(concept, options) {
    var opts = options || {};
    var bd = concept.boundary;
    var tr = concept.tradeoffs;

    var container = el("div", { "data-testid": "boundary-tradeoffs-section" });

    // Variation & Boundary
    var bCard = el("section", { className: "card" });
    bCard.appendChild(
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, opts.compact ? "Frontière & Variation (2 contextes SC26)" : "Étape 4 — Variation (2 contextes) & Frontière de la notion")
      ])
    );

    if (!opts.skipVariation) {
      var varGrid = el("div", { className: "two-col-grid", style: { marginTop: "0.75rem" } });
      for (var v = 0; v < bd.variedExamples.length; v += 1) {
        var ex = bd.variedExamples[v];
        varGrid.appendChild(
          el("div", { className: "compare-pane" }, [
            el("strong", null, "Contexte " + (v + 1) + " — " + ex.context),
            el("p", { style: { margin: "0.35rem 0" } }, ex.scenario),
            el("p", { style: { margin: "0.25rem 0", fontSize: "0.85rem" } }, [
              el("strong", null, "Traits essentiels : "),
              el("span", null, ex.essentialTraits)
            ]),
            el("p", { className: "muted", style: { margin: "0.25rem 0 0", fontSize: "0.85rem" } }, [
              el("strong", null, "Traits de surface : "),
              el("span", null, ex.surfaceTraits)
            ])
          ])
        );
      }
      bCard.appendChild(varGrid);
    }

    var casesGrid = el("div", { className: "two-col-grid", style: { marginTop: "0.8rem" } }, [
      el("div", { className: "compare-pane" }, [
        el("strong", null, "Cas typique"),
        el("p", { style: { margin: "0.3rem 0 0" } }, bd.typicalCase)
      ]),
      el("div", { className: "compare-pane" }, [
        el("strong", null, "Cas limite"),
        el("p", { style: { margin: "0.3rem 0 0" } }, bd.limitCase)
      ])
    ]);
    bCard.appendChild(casesGrid);

    bCard.appendChild(
      el("div", { className: "feedback-banner is-error", style: { marginTop: "0.8rem" } }, [
        el("strong", null, "Contre-exemple proche (diffère sur 1 critère) : "),
        el("span", null, bd.closeCounterExample.caseText),
        el("div", { style: { marginTop: "0.3rem" } }, [
          el("strong", null, "Critère en échec : "),
          el("span", null, bd.closeCounterExample.failedCriterion)
        ])
      ])
    );

    bCard.appendChild(
      el("div", { className: "feedback-banner is-ok", style: { marginTop: "0.7rem" } }, [
        el("strong", null, "Définition-frontière en 1 phrase : "),
        el("span", null, bd.oneSentenceDefinition)
      ])
    );
    container.appendChild(bCard);

    // Misconceptions
    var mCard = el("section", { className: "card" });
    mCard.appendChild(el("h3", { className: "card-title" }, "Idées fausses fréquentes & Mécanisme réel"));
    for (var m = 0; m < concept.misconceptions.length; m += 1) {
      var mis = concept.misconceptions[m];
      mCard.appendChild(
        el("div", { className: "misconception-card" }, [
          el("div", { style: { fontWeight: "700" } }, "Idée fausse : " + mis.myth),
          el("p", { className: "muted", style: { margin: "0.3rem 0" } }, [
            el("strong", null, "Pourquoi c'est séduisant : "),
            el("span", null, mis.whySeductive)
          ]),
          el("p", { style: { margin: "0.3rem 0" } }, [
            el("strong", null, "Où cela casse dans SC26 : "),
            el("span", null, mis.whereItBreaks)
          ]),
          el("p", { style: { margin: "0.3rem 0 0" } }, [
            el("strong", null, "Mécanisme exact : "),
            el("span", null, mis.mechanism)
          ])
        ])
      );
    }
    container.appendChild(mCard);

    // Engineering Tradeoffs
    var tCard = el("section", { className: "card" });
    tCard.appendChild(el("h3", { className: "card-title" }, "Fiche Ingénierie — Compromis & Bornes du dépôt"));
    tCard.appendChild(
      el("div", { className: "two-col-grid" }, [
        el("div", { className: "tradeoff-box" }, [
          el("strong", null, "Rôle dans le cycle de vie"),
          el("p", { style: { margin: "0.3rem 0 0" } }, tr.lifecycleRole)
        ]),
        el("div", { className: "tradeoff-box" }, [
          el("strong", null, "Ce qu'on gagne"),
          el("p", { style: { margin: "0.3rem 0 0" } }, tr.gained)
        ]),
        el("div", { className: "tradeoff-box" }, [
          el("strong", null, "Ce qu'on paie"),
          el("p", { style: { margin: "0.3rem 0 0" } }, tr.paid)
        ]),
        el("div", { className: "tradeoff-box" }, [
          el("strong", null, "Ce qui casse hors dimensionnement"),
          el("p", { style: { margin: "0.3rem 0 0" } }, tr.breaksOutsideBounds)
        ])
      ])
    );

    var anchorsList = el("ul", { style: { margin: "0.75rem 0 0", paddingLeft: "1.2rem" } });
    for (var a = 0; a < tr.repoAnchors.length; a += 1) {
      var anc = tr.repoAnchors[a];
      anchorsList.appendChild(
        el("li", { style: { marginBottom: "0.3rem" } }, [
          el("span", { className: "code-chip", style: { marginRight: "0.4rem" } }, anc.file + " :: " + anc.symbol),
          el("span", null, anc.detail)
        ])
      );
    }
    tCard.appendChild(anchorsList);
    container.appendChild(tCard);

    return container;
  }

  function renderUnderstandTab(tabStage, concept, switchTab) {
    var readingMode = getReadingMode(concept.id);
    var level = sessionState.level;
    var uState = getUnderstandState(concept.id);

    // Mode Révision / Tout afficher: reveal all 4 steps immediately
    if (readingMode === "review") {
      tabStage.appendChild(renderDiagnosticPrediction(concept, uState, "review"));
      tabStage.appendChild(renderCoreModelSection(concept, uState));
      tabStage.appendChild(renderAnalogySection(concept, uState));
      tabStage.appendChild(renderBoundaryAndTradeoffsSection(concept));
      return;
    }

    // Mode Apprentissage guidé + Niveau Avancé: Synthèse expert sans étayage pas à pas
    if (level === "Avancé") {
      tabStage.appendChild(
        el("div", { className: "feedback-banner is-ok", style: { marginTop: 0, marginBottom: "0.9rem" } }, [
          el("strong", null, "Synthèse expert (Niveau Avancé) — "),
          el("span", null, "Accès direct aux frontières, compromis d'ingénierie, idées fausses et arbitrage."),
          el("div", { className: "badge-row", style: { marginTop: "0.6rem" } }, [
            el(
              "button",
              {
                type: "button",
                className: "btn btn-primary btn-small",
                onClick: function () {
                  switchTab("visualiser");
                }
              },
              "Passer au labo Visualiser"
            ),
            el(
              "button",
              {
                type: "button",
                className: "btn btn-secondary btn-small",
                onClick: function () {
                  switchTab("tester");
                }
              },
              "Tester / Pratiquer l'arbitrage"
            )
          ])
        ])
      );
      tabStage.appendChild(renderBoundaryAndTradeoffsSection(concept, { compact: true }));
      tabStage.appendChild(renderDiagnosticPrediction(concept, uState, "guided"));
      return;
    }

    // Mode Apprentissage guidé + Niveau Intermédiaire: Step 1 prediction, then concise synthesis
    if (level === "Intermédiaire") {
      tabStage.appendChild(renderDiagnosticPrediction(concept, uState, "guided"));
      if (!uState.predictionSubmitted) {
        tabStage.appendChild(
          el("div", { className: "card muted", "data-testid": "locked-hint" }, "Soumets d'abord ta prédiction ci-dessus pour débloquer le modèle central, les cas variés et les idées fausses.")
        );
        return;
      }
      tabStage.appendChild(renderCoreModelSection(concept, uState));
      tabStage.appendChild(renderBoundaryAndTradeoffsSection(concept, { compact: true }));
      return;
    }

    // Mode Apprentissage guidé + Niveau Novice: progressive step-by-step unlocking
    tabStage.appendChild(renderDiagnosticPrediction(concept, uState, "guided"));
    if (!uState.predictionSubmitted) {
      tabStage.appendChild(
        el(
          "div",
          { className: "card muted", "data-testid": "locked-hint" },
          "Étape suivante verrouillée : choisis une prédiction ci-dessus pour observer l'écart et débloquer le premier bloc d'explication."
        )
      );
      return;
    }

    var totalBlocks = concept.coreBlocks.length;
    var stageIdx = Math.max(1, uState.unlockedStepIndex);
    var blocksToShow = Math.min(stageIdx, totalBlocks);
    tabStage.appendChild(renderCoreModelSection(concept, uState, blocksToShow));

    var analogyStep = totalBlocks + 1;
    var finalStep = totalBlocks + 2;

    if (stageIdx >= analogyStep) {
      tabStage.appendChild(renderAnalogySection(concept, uState));
    }

    if (stageIdx >= finalStep) {
      tabStage.appendChild(renderBoundaryAndTradeoffsSection(concept));
      tabStage.appendChild(
        el("div", { className: "card" }, [
          el("strong", null, "Suite du parcours : "),
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary btn-small",
              style: { marginLeft: "0.5rem" },
              onClick: function () {
                switchTab("visualiser");
              }
            },
            "Explorer le labo Visualiser →"
          )
        ])
      );
    } else {
      var nextLabel =
        stageIdx < totalBlocks
          ? "Étape suivante : Bloc " + (stageIdx + 1) + "/" + totalBlocks
          : stageIdx === totalBlocks
          ? "Étape suivante : Analogie & vérification"
          : "Étape suivante : Variation, Frontière & Compromis";

      tabStage.appendChild(
        el("div", { style: { marginTop: "0.65rem" } }, [
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary",
              "data-action": "next-step",
              onClick: function () {
                uState.unlockedStepIndex = stageIdx + 1;
                renderStage();
              }
            },
            nextLabel
          )
        ])
      );
    }
  }

  function renderVisualizerTab(tabStage, concept, switchTab) {
    var vz = concept.visualization;
    var card = el("section", { className: "card", "data-testid": "visualizer-section" });
    var headerRow = el("div", { className: "concept-header-top" }, [
      el("div", null, [
        el("span", { className: "badge badge--accent" }, "Étape 5 — Labo visuel interactif"),
        el("h3", { className: "card-title", style: { marginTop: "0.45rem" } }, vz.title),
        el("p", { className: "muted prose", style: { margin: "0 0 0.6rem" } }, vz.objective)
      ])
    ]);

    var resetBtn = el(
      "button",
      {
        type: "button",
        className: "btn btn-secondary btn-small",
        style: { display: "none" },
        "data-action": "reset-visualizer",
        onClick: function () {
          if (typeof sessionState.activeVisualizerReset === "function") {
            sessionState.activeVisualizerReset();
          }
        }
      },
      "Réinitialiser la visualisation"
    );
    headerRow.appendChild(resetBtn);
    card.appendChild(headerRow);

    card.appendChild(
      el("div", { className: "viz-predict-bar", style: { marginBottom: "0.85rem" } }, [
        el("strong", null, "Prédis avant de manipuler : "),
        el("span", null, vz.predictPrompt)
      ])
    );

    var mountTarget = el("div", { id: "viz-mount-" + concept.id, "data-viz-id": vz.id });
    card.appendChild(mountTarget);
    tabStage.appendChild(card);

    var mountFn = dashboard.getVisualizer(vz.id);
    if (typeof mountFn === "function") {
      var handle = mountFn(mountTarget, {
        el: el,
        svgEl: svgEl,
        clear: clear,
        concept: concept,
        navigateToTab: switchTab
      });
      if (handle && typeof handle.reset === "function") {
        sessionState.activeVisualizerReset = handle.reset;
        resetBtn.style.display = "inline-flex";
      } else {
        sessionState.activeVisualizerReset = null;
      }
    } else {
      sessionState.activeVisualizerReset = null;
      mountTarget.appendChild(
        el("div", { className: "feedback-banner is-gap" }, [
          el("strong", null, "Visualiseur en attente d'enregistrement (" + vz.id + ") : "),
          el("span", null, "Les modules viz_pipeline.js ou viz_eval_agent.js enregistrent ce laboratoire au chargement.")
        ])
      );
    }
  }

  function renderConceptView(stage, conceptId) {
    var concept = dashboard.getConcept(conceptId);
    if (!concept) {
      stage.appendChild(
        el("section", { className: "card" }, [
          el("h2", { className: "card-title" }, "Concept introuvable : " + conceptId),
          el(
            "p",
            { className: "muted" },
            "Les fichiers de données pédagogiques (concepts_part1.js / concepts_part2.js) ne sont pas encore chargés ou cet identifiant est inconnu."
          ),
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary btn-small",
              onClick: function () {
                navigateTo("#coverage");
              }
            },
            "Voir l'inventaire 100%"
          )
        ])
      );
      return;
    }

    var readingMode = getReadingMode(concept.id);
    var activeTab = getActiveTab(concept.id);

    var switchTab = function (tabName) {
      sessionState.activeTabByConcept[concept.id] = tabName;
      renderStage();
    };

    // Concept Header
    var header = el("section", { className: "concept-header" });
    var topRow = el("div", { className: "concept-header-top" });
    var metaWrap = el("div", null, [
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, concept.id),
        el("span", { className: "badge" }, concept.theme),
        el(
          "span",
          { className: concept.status === "implemented" ? "badge badge--ok" : "badge badge--roadmap" },
          concept.statusLabel
        ),
        el("span", { className: "badge badge--nature" }, "Nature : " + concept.nature)
      ]),
      el("h2", { className: "concept-title" }, concept.title),
      el("p", { className: "concept-objective" }, [
        el("strong", null, "Objectif : "),
        el("span", null, concept.objective)
      ])
    ]);
    topRow.appendChild(metaWrap);

    var modeGroup = el("div", { className: "mode-toggle-group", role: "group", "aria-label": "Mode de lecture" }, [
      el(
        "button",
        {
          type: "button",
          className: "mode-btn" + (readingMode === "guided" ? " is-active" : ""),
          "data-reading-mode": "guided",
          onClick: function () {
            sessionState.readingModeByConcept[concept.id] = "guided";
            renderStage();
          }
        },
        "Mode Apprentissage guidé"
      ),
      el(
        "button",
        {
          type: "button",
          className: "mode-btn" + (readingMode === "review" ? " is-active" : ""),
          "data-reading-mode": "review",
          onClick: function () {
            sessionState.readingModeByConcept[concept.id] = "review";
            renderStage();
          }
        },
        "Mode Révision / Tout afficher"
      )
    ]);
    topRow.appendChild(modeGroup);
    header.appendChild(topRow);

    var filesBar = el("div", { className: "repo-files-bar" }, [
      el("span", { className: "dim", style: { fontSize: "0.8rem", fontWeight: "600" } }, "Ancrage dépôt :")
    ]);
    for (var rf = 0; rf < concept.repoFiles.length; rf += 1) {
      filesBar.appendChild(el("span", { className: "code-chip" }, concept.repoFiles[rf]));
    }
    header.appendChild(filesBar);
    stage.appendChild(header);

    // Sub-tabs
    var tabs = [
      { id: "comprendre", label: "Comprendre" },
      { id: "visualiser", label: "Visualiser" },
      { id: "tester", label: "Tester / Pratiquer" }
    ];
    var tabBar = el("div", { className: "subtabs", role: "tablist" });
    for (var t = 0; t < tabs.length; t += 1) {
      (function (tab) {
        tabBar.appendChild(
          el(
            "button",
            {
              type: "button",
              role: "tab",
              className: "tab-btn" + (activeTab === tab.id ? " is-active" : ""),
              "aria-selected": activeTab === tab.id ? "true" : "false",
              "data-tab": tab.id,
              onClick: function () {
                switchTab(tab.id);
              }
            },
            tab.label
          )
        );
      })(tabs[t]);
    }
    stage.appendChild(tabBar);

    var tabStage = el("div", { "data-tab-panel": activeTab });
    stage.appendChild(tabStage);

    if (activeTab === "comprendre") {
      renderUnderstandTab(tabStage, concept, switchTab);
    } else if (activeTab === "visualiser") {
      renderVisualizerTab(tabStage, concept, switchTab);
    } else if (activeTab === "tester") {
      if (dashboard.quizEngine && typeof dashboard.quizEngine.renderQuizTab === "function") {
        dashboard.quizEngine.renderQuizTab(tabStage, concept, sessionState, {
          navigateToTab: switchTab,
          onProgressChange: function () {
            updateSessionProgress();
            renderSidebar();
          }
        });
      } else {
        tabStage.appendChild(
          el("div", { className: "card" }, "Le moteur de quiz (quiz-engine.js) n'est pas chargé.")
        );
      }
    }
  }

  function renderCoverageView(stage) {
    var inv = dashboard.getInventory();
    var entries = (inv && inv.entries) || [];
    var filter = sessionState.coverageFilter;

    var implCount = 0;
    var roadmapCount = 0;
    for (var i = 0; i < entries.length; i += 1) {
      if (entries[i].status === "roadmap") roadmapCount += 1;
      else implCount += 1;
    }

    var headerCard = el("section", { className: "concept-header" }, [
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, "Couverture 100% du dépôt"),
        el("span", { className: "badge badge--ok" }, implCount + " implémentés (v0 / #131)"),
        el("span", { className: "badge badge--roadmap" }, roadmapCount + " Challenge / Feuille de route (#132–#133)")
      ]),
      el("h2", { className: "concept-title" }, "Inventaire vérifiable de /home/zephm/Projects/AI-agent"),
      el(
        "p",
        { className: "concept-objective" },
        "Chaque fichier et magasin d'artefacts du dépôt baseline est rattaché à au moins un concept C01–C10. Clique sur un badge de concept pour ouvrir le module correspondant."
      )
    ]);
    stage.appendChild(headerCard);

    var controls = el("section", { className: "card" });
    var filterBar = el("div", { className: "filter-bar" });

    var searchInput = el("input", {
      type: "search",
      className: "text-input",
      placeholder: "Filtrer par chemin ou description…",
      value: filter.search,
      "aria-label": "Rechercher dans l'inventaire",
      onInput: function (ev) {
        filter.search = ev.target.value;
        renderCoverageTableBody();
      }
    });

    var conceptSelect = el("select", {
      className: "select-input",
      "aria-label": "Filtrer par concept",
      onChange: function (ev) {
        filter.concept = ev.target.value;
        renderCoverageTableBody();
      }
    });
    conceptSelect.appendChild(el("option", { value: "ALL", selected: filter.concept === "ALL" }, "Tous les concepts (C01–C10)"));
    for (var c = 0; c < dashboard.EXPECTED_IDS.length; c += 1) {
      var cid = dashboard.EXPECTED_IDS[c];
      conceptSelect.appendChild(el("option", { value: cid, selected: filter.concept === cid }, cid));
    }

    var statusSelect = el("select", {
      className: "select-input",
      "aria-label": "Filtrer par statut",
      onChange: function (ev) {
        filter.status = ev.target.value;
        renderCoverageTableBody();
      }
    });
    statusSelect.appendChild(el("option", { value: "ALL", selected: filter.status === "ALL" }, "Tous les statuts"));
    statusSelect.appendChild(el("option", { value: "implemented", selected: filter.status === "implemented" }, "Implémenté"));
    statusSelect.appendChild(el("option", { value: "roadmap", selected: filter.status === "roadmap" }, "Challenge / Feuille de route"));

    var countLabel = el("span", { className: "muted", style: { fontSize: "0.86rem" } });

    filterBar.appendChild(searchInput);
    filterBar.appendChild(conceptSelect);
    filterBar.appendChild(statusSelect);
    filterBar.appendChild(countLabel);
    controls.appendChild(filterBar);

    var table = el("table", { className: "data-table", "data-testid": "coverage-table" });
    table.appendChild(
      el("thead", null, [
        el("tr", null, [
          el("th", null, "Chemin dans le dépôt"),
          el("th", null, "Type"),
          el("th", null, "Statut"),
          el("th", null, "Concepts liés"),
          el("th", null, "Rôle vérifié")
        ])
      ])
    );
    var tbody = el("tbody");
    table.appendChild(tbody);
    controls.appendChild(table);
    stage.appendChild(controls);

    function renderCoverageTableBody() {
      clear(tbody);
      var q = filter.search.trim().toLowerCase();
      var shown = 0;
      for (var j = 0; j < entries.length; j += 1) {
        var entry = entries[j];
        if (filter.concept !== "ALL" && entry.concepts.indexOf(filter.concept) === -1) continue;
        if (filter.status !== "ALL" && entry.status !== filter.status) continue;
        if (
          q &&
          entry.path.toLowerCase().indexOf(q) === -1 &&
          entry.note.toLowerCase().indexOf(q) === -1
        ) {
          continue;
        }
        shown += 1;

        var conceptButtons = el("div", { className: "badge-row" });
        for (var k = 0; k < entry.concepts.length; k += 1) {
          (function (id) {
            conceptButtons.appendChild(
              el(
                "button",
                {
                  type: "button",
                  className: "btn btn-secondary btn-small",
                  onClick: function () {
                    navigateTo("#concept/" + id);
                  }
                },
                id
              )
            );
          })(entry.concepts[k]);
        }

        tbody.appendChild(
          el("tr", null, [
            el("td", null, el("span", { className: "code-chip" }, entry.path)),
            el("td", null, entry.kind === "dir" ? "Dossier" : "Fichier"),
            el(
              "td",
              null,
              el(
                "span",
                { className: entry.status === "implemented" ? "badge badge--ok" : "badge badge--roadmap" },
                entry.status === "implemented" ? "Implémenté" : "Challenge / Feuille de route"
              )
            ),
            el("td", null, conceptButtons),
            el("td", null, entry.note)
          ])
        );
      }
      countLabel.textContent = shown + " / " + entries.length + " artefacts affichés";
    }

    renderCoverageTableBody();
  }

  function renderRecallView(stage) {
    var concepts = dashboard.getConcepts();
    var filterVal = sessionState.recallFilter;

    stage.appendChild(
      el("section", { className: "concept-header" }, [
        el("div", { className: "badge-row" }, [
          el("span", { className: "badge badge--accent" }, "Ancrage dans le temps (Déroulé §8)"),
          el("span", { className: "badge" }, "Session courante uniquement")
        ]),
        el("h2", { className: "concept-title" }, "Récapitulatif 4 lignes & Rappel espacé J+2 / J+7"),
        el(
          "p",
          { className: "concept-objective" },
          "Vue consolidée de toutes les fiches 4 lignes (définition, contre-exemple proche, piège principal, limite d'analogie) et des cartes d'auto-test sans notes."
        )
      ])
    );

    var filterBar = el("div", { className: "filter-bar" }, [
      el("span", { className: "control-label" }, "Filtrer la session :"),
      el(
        "button",
        {
          type: "button",
          className: filterVal === "ALL" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
          "data-recall-filter": "ALL",
          onClick: function () {
            sessionState.recallFilter = "ALL";
            renderStage();
          }
        },
        "Tous"
      ),
      el(
        "button",
        {
          type: "button",
          className: filterVal === "review" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
          "data-recall-filter": "review",
          onClick: function () {
            sessionState.recallFilter = "review";
            renderStage();
          }
        },
        "À revoir"
      ),
      el(
        "button",
        {
          type: "button",
          className: filterVal === "mastered" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
          "data-recall-filter": "mastered",
          onClick: function () {
            sessionState.recallFilter = "mastered";
            renderStage();
          }
        },
        "Maîtrisé"
      )
    ]);
    stage.appendChild(filterBar);

    var renderedCount = 0;
    for (var i = 0; i < concepts.length; i += 1) {
      (function (concept) {
        var status = sessionState.recallStatus[concept.id] || "unmarked";
        if (filterVal === "review" && status !== "review") return;
        if (filterVal === "mastered" && status !== "mastered") return;
        renderedCount += 1;

        var card = el("section", { className: "recall-card", "data-recall-concept": concept.id });
        card.appendChild(
          el("div", { className: "concept-header-top" }, [
            el("div", null, [
              el("div", { className: "badge-row" }, [
                el("span", { className: "badge badge--accent" }, concept.id),
                el("span", { className: "badge" }, concept.theme),
                status === "review"
                  ? el("span", { className: "badge badge--roadmap" }, "À revoir")
                  : status === "mastered"
                  ? el("span", { className: "badge badge--ok" }, "Maîtrisé")
                  : null
              ]),
              el("h3", { className: "card-title", style: { marginTop: "0.4rem" } }, concept.title)
            ]),
            el("div", { className: "badge-row" }, [
              el(
                "button",
                {
                  type: "button",
                  className: status === "review" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
                  onClick: function () {
                    sessionState.recallStatus[concept.id] = "review";
                    updateSessionProgress();
                    renderSidebar();
                    renderStage();
                  }
                },
                "À revoir"
              ),
              el(
                "button",
                {
                  type: "button",
                  className: status === "mastered" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
                  onClick: function () {
                    sessionState.recallStatus[concept.id] = "mastered";
                    updateSessionProgress();
                    renderSidebar();
                    renderStage();
                  }
                },
                "Maîtrisé"
              ),
              el(
                "button",
                {
                  type: "button",
                  className: "btn btn-secondary btn-small",
                  onClick: function () {
                    navigateTo("#concept/" + concept.id);
                  }
                },
                "Ouvrir"
              )
            ])
          ])
        );

        // 4-line compiled recap
        var firstMisconception = concept.misconceptions && concept.misconceptions[0];
        var firstBreak = concept.analogy && concept.analogy.breaksAt && concept.analogy.breaksAt[0];

        card.appendChild(
          el("div", { className: "recall-summary-grid" }, [
            el("div", { className: "recall-summary-cell" }, [
              el("strong", null, "1. Définition : "),
              el("span", null, concept.boundary.oneSentenceDefinition)
            ]),
            el("div", { className: "recall-summary-cell" }, [
              el("strong", null, "2. Contre-exemple proche : "),
              el(
                "span",
                null,
                concept.boundary.closeCounterExample.caseText +
                  " (critère : " +
                  concept.boundary.closeCounterExample.failedCriterion +
                  ")"
              )
            ]),
            el("div", { className: "recall-summary-cell" }, [
              el("strong", null, "3. Piège principal : "),
              el(
                "span",
                null,
                firstMisconception ? firstMisconception.myth + " → " + firstMisconception.whereItBreaks : "—"
              )
            ]),
            el("div", { className: "recall-summary-cell" }, [
              el("strong", null, "4. Analogie & limite : "),
              el(
                "span",
                null,
                concept.analogy.sourceDomain + " — casse quand : " + (firstBreak || "—")
              )
            ])
          ])
        );

        // Spaced recall cards
        if (!sessionState.recallRevealedByConcept[concept.id]) {
          sessionState.recallRevealedByConcept[concept.id] = Object.create(null);
        }
        var revMap = sessionState.recallRevealedByConcept[concept.id];
        var cards = concept.quiz.spacedRecall;

        for (var s = 0; s < cards.length; s += 1) {
          (function (item, idx) {
            var revealed = Boolean(revMap[idx]);
            var row = el("div", { className: "compare-pane", style: { marginTop: "0.55rem" } });
            row.appendChild(
              el("div", { className: "badge-row" }, [
                el("span", { className: "badge badge--accent" }, item.cadence),
                item.isBoundary ? el("span", { className: "badge badge--roadmap" }, "Frontière") : null,
                el("strong", null, item.question)
              ])
            );
            row.appendChild(
              el(
                "button",
                {
                  type: "button",
                  className: "btn btn-secondary btn-small",
                  style: { marginTop: "0.45rem" },
                  onClick: function () {
                    revMap[idx] = !revealed;
                    renderStage();
                  }
                },
                revealed ? "Masquer la réponse" : "Révéler la réponse modèle"
              )
            );
            if (revealed) {
              row.appendChild(
                el("div", { className: "feedback-banner is-ok", style: { marginTop: "0.45rem" } }, [
                  el("div", null, item.modelAnswer)
                ])
              );
            }
            card.appendChild(row);
          })(cards[s], s);
        }

        stage.appendChild(card);
      })(concepts[i]);
    }

    if (renderedCount === 0) {
      stage.appendChild(
        el("div", { className: "card muted" }, "Aucun concept ne correspond au filtre sélectionné dans cette session.")
      );
    }
  }

  function renderStage() {
    var stage = document.getElementById("stage");
    if (!stage) return;
    clear(stage);

    if (routeState.view === "coverage") {
      renderCoverageView(stage);
    } else if (routeState.view === "recall") {
      renderRecallView(stage);
    } else {
      renderConceptView(stage, routeState.conceptId);
    }
  }

  function render() {
    updateSessionProgress();
    renderSidebar();
    renderStage();
  }

  function init() {
    var levelSelect = document.getElementById("level-select");
    if (levelSelect) {
      levelSelect.value = sessionState.level;
      levelSelect.addEventListener("change", function (ev) {
        sessionState.level = ev.target.value;
        renderStage();
      });
    }

    var resetBtn = document.getElementById("reset-session-btn");
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        sessionState = createInitialSessionState();
        if (levelSelect) levelSelect.value = sessionState.level;
        render();
      });
    }

    var sidebarToggle = document.getElementById("sidebar-toggle");
    var sidebarNav = document.getElementById("sidebar-nav");
    if (sidebarToggle && sidebarNav) {
      sidebarToggle.addEventListener("click", function () {
        var open = sidebarNav.classList.toggle("is-open");
        sidebarToggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }

    if (root.addEventListener) {
      root.addEventListener("hashchange", function () {
        parseHash();
        render();
      });
    }

    parseHash();
    render();
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", init);
    } else {
      init();
    }
  }
})(typeof window !== "undefined" ? window : globalThis);
