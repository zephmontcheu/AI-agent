(function (root) {
  "use strict";

  var dashboard = root.RAGDashboard;
  if (!dashboard) {
    throw new Error("RAGDashboard must be initialized before quiz-engine.js");
  }

  function createShuffledIds(items) {
    var ids = [];
    for (var i = 0; i < items.length; i += 1) {
      ids.push(items[i].id);
    }
    for (var j = ids.length - 1; j > 0; j -= 1) {
      var k = Math.floor(Math.random() * (j + 1));
      var tmp = ids[j];
      ids[j] = ids[k];
      ids[k] = tmp;
    }
    return ids;
  }

  function renderFeedbackBanner(el, toneClass, title, body) {
    return el("div", { className: "feedback-banner " + toneClass }, [
      el("strong", null, title),
      body ? el("p", { style: { margin: "0.3rem 0 0" } }, body) : null
    ]);
  }

  function renderHingeSection(el, concept, qState, onUpdate) {
    var hq = concept.quiz.hingeQuestion;
    var section = el("section", { className: "card", "data-testid": "hinge-section" });
    section.appendChild(
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, "A. Question charnière (diagnostic)"),
        qState.hingeSelectedId
          ? el(
              "span",
              { className: qState.hingeCorrect ? "badge badge--ok" : "badge badge--danger" },
              qState.hingeCorrect ? "Critère maîtrisé" : "Erreur diagnostiquée"
            )
          : null
      ])
    );
    section.appendChild(el("h3", { className: "card-title", style: { marginTop: "0.55rem" } }, hq.question));

    var optList = el("div", { className: "option-list" });
    var selectedOpt = null;

    for (var i = 0; i < hq.options.length; i += 1) {
      (function (opt) {
        var isSelected = qState.hingeSelectedId === opt.id;
        if (isSelected) selectedOpt = opt;
        var cls = "option-btn";
        if (isSelected) {
          cls += opt.isCorrect ? " is-correct" : " is-wrong";
        }
        var btn = el(
          "button",
          {
            type: "button",
            className: cls,
            "data-option-id": opt.id,
            onClick: function () {
              qState.hingeSelectedId = opt.id;
              qState.hingeCorrect = Boolean(opt.isCorrect);
              onUpdate();
            }
          },
          [
            el("span", { className: "code-chip" }, opt.id),
            el("span", null, opt.label)
          ]
        );
        optList.appendChild(btn);
      })(hq.options[i]);
    }
    section.appendChild(optList);

    if (selectedOpt) {
      var prefix = selectedOpt.isCorrect
        ? "Justification validée (" + selectedOpt.misconceptionTag + ") :"
        : "Mécanisme en défaut (" + selectedOpt.misconceptionTag + ") :";
      section.appendChild(
        renderFeedbackBanner(
          el,
          selectedOpt.isCorrect ? "is-ok" : "is-error",
          prefix,
          selectedOpt.feedback
        )
      );
    }

    return section;
  }

  function renderHintDisclosure(el, ae, qState, onUpdate) {
    var box = el("div", { style: { marginTop: "0.9rem" } });
    var btnRow = el("div", { className: "badge-row" });

    var maxHints = ae.hints ? ae.hints.length : 2;
    if (qState.hintsRevealed < maxHints && !qState.solutionRevealed) {
      btnRow.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "btn btn-secondary btn-small",
            "data-action": "reveal-hint",
            onClick: function () {
              qState.hintsRevealed = Math.min(maxHints, qState.hintsRevealed + 1);
              onUpdate();
            }
          },
          "Indice " + (qState.hintsRevealed + 1) + "/" + maxHints
        )
      );
    }

    if (qState.hintsRevealed >= maxHints && !qState.solutionRevealed) {
      btnRow.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-small",
            "data-action": "reveal-solution",
            onClick: function () {
              qState.solutionRevealed = true;
              onUpdate();
            }
          },
          "Afficher la solution commentée"
        )
      );
    }

    box.appendChild(btnRow);

    if (qState.hintsRevealed > 0 && Array.isArray(ae.hints)) {
      for (var i = 0; i < Math.min(qState.hintsRevealed, ae.hints.length); i += 1) {
        box.appendChild(
          renderFeedbackBanner(el, "is-gap", "Indice " + (i + 1) + " :", ae.hints[i])
        );
      }
    }

    if (qState.solutionRevealed || qState.exercisePassed) {
      var solCard = el("div", { className: "feedback-banner is-ok", style: { marginTop: "0.8rem" } }, [
        el("strong", null, "Solution commentée :"),
        el("pre", { className: "code-block", style: { marginTop: "0.45rem" } }, ae.solutionCommented),
        el("div", { style: { marginTop: "0.55rem" } }, [
          el("strong", null, "Question d'investigation — Pourquoi cette étape ? "),
          el("span", null, ae.whyStepQuestion)
        ])
      ]);
      box.appendChild(solCard);
    }

    return box;
  }

  function renderCalculationExercise(el, ae, qState, onUpdate) {
    var wrap = el("div");

    // Stage 1: Order of magnitude estimate
    wrap.appendChild(
      el("div", { className: "compare-pane", style: { marginTop: "0.75rem" } }, [
        el("strong", null, "Étape 1 — Estimation de l'ordre de grandeur (avant calcul)"),
        el("p", { style: { margin: "0.35rem 0 0.5rem" } }, ae.magnitudeEstimatePrompt)
      ])
    );

    var magList = el("div", { className: "option-list" });
    var selectedMag = null;
    for (var i = 0; i < ae.magnitudeOptions.length; i += 1) {
      (function (opt) {
        var isSel = qState.magnitudeSelectedId === opt.id;
        if (isSel) selectedMag = opt;
        var cls = "option-btn";
        if (isSel) cls += opt.isCorrect ? " is-correct" : " is-wrong";
        magList.appendChild(
          el(
            "button",
            {
              type: "button",
              className: cls,
              "data-magnitude-id": opt.id,
              onClick: function () {
                qState.magnitudeSelectedId = opt.id;
                qState.magnitudeCorrect = Boolean(opt.isCorrect);
                onUpdate();
              }
            },
            [el("span", { className: "code-chip" }, opt.id), el("span", null, opt.label)]
          )
        );
      })(ae.magnitudeOptions[i]);
    }
    wrap.appendChild(magList);

    if (selectedMag) {
      wrap.appendChild(
        renderFeedbackBanner(
          el,
          selectedMag.isCorrect ? "is-ok" : "is-gap",
          selectedMag.isCorrect ? "Ordre de grandeur cohérent :" : "Écart d'ordre de grandeur :",
          selectedMag.feedback
        )
      );
    }

    // Stage 2: Actual numeric calculation (unlocked after magnitude selection)
    if (qState.magnitudeSelectedId) {
      var numPane = el("div", { className: "compare-pane", style: { marginTop: "0.85rem" } });
      numPane.appendChild(el("strong", null, "Étape 2 — Calcul exact"));
      numPane.appendChild(el("p", { style: { margin: "0.35rem 0 0.65rem" } }, ae.numericPrompt));

      var formRow = el("div", { className: "control-group", style: { flexWrap: "wrap", gap: "0.6rem" } });
      var input = el("input", {
        type: "number",
        step: "any",
        className: "number-input",
        value: qState.numericInput !== undefined ? qState.numericInput : "",
        placeholder: "Valeur numérique",
        "aria-label": "Valeur numérique calculée",
        onInput: function (ev) {
          qState.numericInput = ev.target.value;
        }
      });
      formRow.appendChild(input);
      formRow.appendChild(el("span", { className: "code-chip" }, ae.unit));
      formRow.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-small",
            "data-action": "check-calculation",
            onClick: function () {
              var raw = String(qState.numericInput || "").trim();
              if (!raw) {
                qState.calcFeedback = {
                  tone: "is-gap",
                  title: "Saisie requise :",
                  body: "Entre une valeur numérique avant de vérifier le calcul."
                };
                onUpdate();
                return;
              }
              var val = Number(raw);
              if (!isFinite(val)) {
                qState.calcFeedback = {
                  tone: "is-error",
                  title: "Format invalide :",
                  body: "La valeur saisie doit être un nombre réel valide."
                };
                onUpdate();
                return;
              }

              var diff = Math.abs(val - ae.expectedNumber);
              if (diff <= ae.tolerance) {
                qState.exercisePassed = true;
                qState.calcFeedback = {
                  tone: "is-ok",
                  title: "Calcul exact validé (" + val + " " + ae.unit + ") :",
                  body:
                    "La valeur est dans la tolérance attendue (" +
                    ae.expectedNumber +
                    " ± " +
                    ae.tolerance +
                    " " +
                    ae.unit +
                    "). Vérifie maintenant le pourquoi de la formule ci-dessous."
                };
              } else {
                qState.exercisePassed = false;
                var matchedMistake = null;
                if (Array.isArray(ae.commonMistakes)) {
                  for (var m = 0; m < ae.commonMistakes.length; m += 1) {
                    var cm = ae.commonMistakes[m];
                    var mTol = typeof cm.tolerance === "number" ? cm.tolerance : ae.tolerance;
                    if (Math.abs(val - cm.wrongValue) <= mTol) {
                      matchedMistake = cm;
                      break;
                    }
                  }
                }
                qState.calcFeedback = {
                  tone: "is-error",
                  title: "Écart détecté sur la valeur (" + val + " " + ae.unit + ") :",
                  body: matchedMistake
                    ? matchedMistake.feedback
                    : "La valeur calculée ne correspond pas au résultat attendu. Vérifie les termes de la formule, le dénominateur ou les unités, ou utilise un indice."
                };
              }
              onUpdate();
            }
          },
          "Vérifier le calcul"
        )
      );
      numPane.appendChild(formRow);

      if (qState.calcFeedback) {
        numPane.appendChild(
          renderFeedbackBanner(el, qState.calcFeedback.tone, qState.calcFeedback.title, qState.calcFeedback.body)
        );
      }
      wrap.appendChild(numPane);
    }

    wrap.appendChild(renderHintDisclosure(el, ae, qState, onUpdate));
    return wrap;
  }

  function renderParsonsExercise(el, ae, qState, onUpdate) {
    if (!qState.parsonsInitialized) {
      qState.parsonsPoolIds = createShuffledIds(ae.items);
      qState.parsonsSolutionIds = [];
      qState.parsonsInitialized = true;
    }

    var itemById = Object.create(null);
    for (var i = 0; i < ae.items.length; i += 1) {
      itemById[ae.items[i].id] = ae.items[i];
    }

    var wrap = el("div");
    wrap.appendChild(
      el(
        "p",
        { className: "muted", style: { marginTop: "0.5rem" } },
        "Construis la séquence valide à droite en laissant l'étape piège (distracteur) dans la réserve."
      )
    );

    var board = el("div", { className: "parsons-board" });

    // Zone 1: Pool
    var poolZone = el("div", { className: "parsons-zone", "data-zone": "pool" });
    poolZone.appendChild(el("h4", { className: "parsons-zone-title" }, "Réserve d'étapes"));
    if (qState.parsonsPoolIds.length === 0) {
      poolZone.appendChild(el("p", { className: "dim" }, "Toutes les étapes ont été déplacées."));
    } else {
      for (var p = 0; p < qState.parsonsPoolIds.length; p += 1) {
        (function (id) {
          var item = itemById[id];
          poolZone.appendChild(
            el("div", { className: "parsons-item", "data-item-id": id }, [
              el("div", null, item ? item.text : id),
              el("div", { className: "parsons-item-actions" }, [
                el(
                  "button",
                  {
                    type: "button",
                    className: "btn btn-secondary btn-small",
                    "data-parsons-add": id,
                    onClick: function () {
                      qState.parsonsPoolIds = qState.parsonsPoolIds.filter(function (x) {
                        return x !== id;
                      });
                      qState.parsonsSolutionIds.push(id);
                      qState.parsonsFeedback = null;
                      onUpdate();
                    }
                  },
                  "Ajouter →"
                )
              ])
            ])
          );
        })(qState.parsonsPoolIds[p]);
      }
    }

    // Zone 2: Ordered Solution
    var solZone = el("div", { className: "parsons-zone", "data-zone": "solution" });
    solZone.appendChild(el("h4", { className: "parsons-zone-title" }, "Séquence solution"));
    if (qState.parsonsSolutionIds.length === 0) {
      solZone.appendChild(
        el("p", { className: "dim" }, "Ajoute les étapes valides ici dans l'ordre d'exécution.")
      );
    } else {
      for (var s = 0; s < qState.parsonsSolutionIds.length; s += 1) {
        (function (id, idx) {
          var item = itemById[id];
          solZone.appendChild(
            el("div", { className: "parsons-item", "data-item-id": id }, [
              el("div", null, [
                el("span", { className: "code-chip", style: { marginRight: "0.45rem" } }, String(idx + 1)),
                el("span", null, item ? item.text : id)
              ]),
              el("div", { className: "parsons-item-actions" }, [
                el(
                  "button",
                  {
                    type: "button",
                    className: "btn btn-secondary btn-small",
                    disabled: idx === 0,
                    onClick: function () {
                      var arr = qState.parsonsSolutionIds;
                      var tmp = arr[idx - 1];
                      arr[idx - 1] = arr[idx];
                      arr[idx] = tmp;
                      qState.parsonsFeedback = null;
                      onUpdate();
                    }
                  },
                  "Monter"
                ),
                el(
                  "button",
                  {
                    type: "button",
                    className: "btn btn-secondary btn-small",
                    disabled: idx === qState.parsonsSolutionIds.length - 1,
                    onClick: function () {
                      var arr = qState.parsonsSolutionIds;
                      var tmp = arr[idx + 1];
                      arr[idx + 1] = arr[idx];
                      arr[idx] = tmp;
                      qState.parsonsFeedback = null;
                      onUpdate();
                    }
                  },
                  "Descendre"
                ),
                el(
                  "button",
                  {
                    type: "button",
                    className: "btn btn-secondary btn-small",
                    "data-parsons-remove": id,
                    onClick: function () {
                      qState.parsonsSolutionIds = qState.parsonsSolutionIds.filter(function (x) {
                        return x !== id;
                      });
                      qState.parsonsPoolIds.push(id);
                      qState.parsonsFeedback = null;
                      onUpdate();
                    }
                  },
                  "Retirer"
                )
              ])
            ])
          );
        })(qState.parsonsSolutionIds[s], s);
      }
    }

    board.appendChild(poolZone);
    board.appendChild(solZone);
    wrap.appendChild(board);

    wrap.appendChild(
      el("div", { className: "badge-row" }, [
        el(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-small",
            "data-action": "check-parsons",
            onClick: function () {
              var sol = qState.parsonsSolutionIds;
              if (sol.indexOf(ae.distractorId) !== -1) {
                qState.exercisePassed = false;
                var dItem = itemById[ae.distractorId];
                qState.parsonsFeedback = {
                  tone: "is-error",
                  title: "Étape piège incluse :",
                  body:
                    "L'élément « " +
                    (dItem ? dItem.text : ae.distractorId) +
                    " » est un distracteur incompatible avec la procédure du dépôt : retire-le vers la réserve."
                };
                onUpdate();
                return;
              }
              if (sol.length < ae.correctOrder.length) {
                qState.exercisePassed = false;
                qState.parsonsFeedback = {
                  tone: "is-gap",
                  title: "Séquence incomplète :",
                  body:
                    "Il manque " +
                    (ae.correctOrder.length - sol.length) +
                    " étape(s) valide(s) dans la zone solution."
                };
                onUpdate();
                return;
              }
              var firstMismatch = -1;
              for (var k = 0; k < ae.correctOrder.length; k += 1) {
                if (sol[k] !== ae.correctOrder[k]) {
                  firstMismatch = k;
                  break;
                }
              }
              if (firstMismatch !== -1 || sol.length !== ae.correctOrder.length) {
                qState.exercisePassed = false;
                qState.parsonsFeedback = {
                  tone: "is-error",
                  title: "Ordre causal incorrect :",
                  body:
                    "Une inversion ou dépendance non respectée apparaît dès la position " +
                    (firstMismatch + 1) +
                    ". Vérifie quelle donnée doit exister avant l'étape suivante."
                };
                onUpdate();
                return;
              }
              qState.exercisePassed = true;
              qState.parsonsFeedback = {
                tone: "is-ok",
                title: "Séquence validée et distracteur écarté :",
                body:
                  "Toutes les dépendances d'exécution sont dans le bon ordre sans inclure l'étape piège."
              };
              onUpdate();
            }
          },
          "Vérifier la séquence"
        ),
        el(
          "button",
          {
            type: "button",
            className: "btn btn-secondary btn-small",
            onClick: function () {
              qState.parsonsPoolIds = createShuffledIds(ae.items);
              qState.parsonsSolutionIds = [];
              qState.parsonsFeedback = null;
              qState.exercisePassed = false;
              onUpdate();
            }
          },
          "Mélanger / Réinitialiser"
        )
      ])
    );

    if (qState.parsonsFeedback) {
      wrap.appendChild(
        renderFeedbackBanner(el, qState.parsonsFeedback.tone, qState.parsonsFeedback.title, qState.parsonsFeedback.body)
      );
    }

    wrap.appendChild(renderHintDisclosure(el, ae, qState, onUpdate));
    return wrap;
  }

  function renderPrimmExercise(el, ae, qState, onUpdate, navigateToTab) {
    var wrap = el("div");

    // Stage 1: Predict
    var predictBox = el("div", { className: "compare-pane", style: { marginTop: "0.75rem" } });
    predictBox.appendChild(el("strong", null, "1. Predict — Prédis la sortie avant l'exécution"));
    var optList = el("div", { className: "option-list" });
    var selectedOpt = null;

    for (var i = 0; i < ae.options.length; i += 1) {
      (function (opt) {
        var isSel = qState.primmSelectedId === opt.id;
        if (isSel) selectedOpt = opt;
        var cls = "option-btn";
        if (isSel) cls += opt.isCorrect ? " is-correct" : " is-wrong";
        optList.appendChild(
          el(
            "button",
            {
              type: "button",
              className: cls,
              "data-primm-option": opt.id,
              onClick: function () {
                qState.primmSelectedId = opt.id;
                qState.primmCorrect = Boolean(opt.isCorrect);
                qState.primmRunUnlocked = true;
                onUpdate();
              }
            },
            [el("span", { className: "code-chip" }, opt.id), el("span", null, opt.label)]
          )
        );
      })(ae.options[i]);
    }
    predictBox.appendChild(optList);

    if (selectedOpt) {
      predictBox.appendChild(
        renderFeedbackBanner(
          el,
          selectedOpt.isCorrect ? "is-ok" : "is-error",
          selectedOpt.isCorrect ? "Prédiction exacte :" : "Écart par rapport à l'exécution :",
          selectedOpt.feedback
        )
      );
    }
    wrap.appendChild(predictBox);

    // Progressive 2-hint disclosure for PRIMM (Règle 3: Indice 1 -> Indice 2 -> Trace)
    if (Array.isArray(ae.hints) && ae.hints.length > 0) {
      var primmHintBox = el("div", { style: { marginTop: "0.75rem" } });
      var maxPrimmHints = ae.hints.length;
      var primmHintBtns = el("div", { className: "badge-row" });

      if (qState.hintsRevealed < maxPrimmHints) {
        primmHintBtns.appendChild(
          el(
            "button",
            {
              type: "button",
              className: "btn btn-secondary btn-small",
              "data-action": "reveal-hint",
              onClick: function () {
                qState.hintsRevealed = Math.min(maxPrimmHints, qState.hintsRevealed + 1);
                onUpdate();
              }
            },
            "Indice " + (qState.hintsRevealed + 1) + "/" + maxPrimmHints
          )
        );
      }

      if (qState.hintsRevealed >= maxPrimmHints && !qState.primmRunUnlocked) {
        primmHintBtns.appendChild(
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary btn-small",
              "data-action": "reveal-solution",
              onClick: function () {
                qState.primmRunUnlocked = true;
                qState.solutionRevealed = true;
                onUpdate();
              }
            },
            "Afficher la trace commentée (Run / Trace)"
          )
        );
      }

      primmHintBox.appendChild(primmHintBtns);
      for (var ph = 0; ph < Math.min(qState.hintsRevealed, maxPrimmHints); ph += 1) {
        primmHintBox.appendChild(
          renderFeedbackBanner(el, "is-gap", "Indice " + (ph + 1) + " :", ae.hints[ph])
        );
      }
      wrap.appendChild(primmHintBox);
    }

    // Stage 2: Run / Trace
    if (qState.primmRunUnlocked) {
      var runBox = el("div", { className: "compare-pane compare-pane--reveal", style: { marginTop: "0.75rem" } }, [
        el("strong", null, "2. Run / Trace — Trace commentée"),
        el("pre", { className: "code-block", style: { marginTop: "0.45rem" } }, ae.solutionCommented)
      ]);
      wrap.appendChild(runBox);

      // Stage 3: Investigate
      var invBox = el("div", { className: "compare-pane", style: { marginTop: "0.75rem" } });
      invBox.appendChild(el("strong", null, "3. Investigate — Explique le mécanisme"));
      invBox.appendChild(el("p", { style: { margin: "0.35rem 0 0.5rem" } }, ae.whyStepQuestion));
      invBox.appendChild(
        el("textarea", {
          className: "textarea-input",
          placeholder: "Formule en une ou deux phrases pourquoi cette étape ou valeur est indispensable…",
          value: qState.primmInvestigateText || "",
          onInput: function (ev) {
            qState.primmInvestigateText = ev.target.value;
          }
        })
      );
      invBox.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-small",
            style: { marginTop: "0.5rem" },
            "data-action": "primm-unlock-modify",
            onClick: function () {
              qState.primmInvestigateDone = true;
              qState.exercisePassed = true;
              onUpdate();
            }
          },
          "Valider l'investigation et passer à Modify"
        )
      );
      wrap.appendChild(invBox);
    }

    // Stage 4: Modify
    if (qState.primmInvestigateDone) {
      var modBox = el("div", { className: "feedback-banner is-ok", style: { marginTop: "0.75rem" } }, [
        el("strong", null, "4. Modify — Expérimenter dans le laboratoire"),
        el("p", { style: { margin: "0.35rem 0 0.65rem" } }, ae.modifyVisualPrompt),
        el(
          "button",
          {
            type: "button",
            className: "btn btn-primary btn-small",
            "data-action": "jump-to-visualizer",
            onClick: function () {
              navigateToTab("visualiser");
            }
          },
          "Ouvrir l'onglet Visualiser"
        )
      ]);
      wrap.appendChild(modBox);
    }

    return wrap;
  }

  function renderActiveExerciseSection(el, concept, qState, onUpdate, navigateToTab) {
    var ae = concept.quiz.activeExercise;
    var typeLabels = {
      calculation: "Calcul quantitatif (estimation + valeur exacte)",
      parsons: "Problème de Parsons (ordre + distracteur)",
      primm: "PRIMM (Predict → Run → Investigate → Modify)"
    };

    var section = el("section", { className: "card", "data-testid": "active-exercise-section" });
    section.appendChild(
      el("div", { className: "badge-row" }, [
        el("span", { className: "badge badge--accent" }, "B. Mise en pratique active"),
        el("span", { className: "badge badge--nature" }, typeLabels[ae.type] || ae.type),
        qState.exercisePassed ? el("span", { className: "badge badge--ok" }, "Validé") : null
      ])
    );
    section.appendChild(el("h3", { className: "card-title", style: { marginTop: "0.55rem" } }, ae.title));
    section.appendChild(el("p", { className: "prose" }, ae.prompt));
    section.appendChild(el("pre", { className: "code-block" }, ae.codeOrSetup));

    if (ae.type === "calculation") {
      section.appendChild(renderCalculationExercise(el, ae, qState, onUpdate));
    } else if (ae.type === "parsons") {
      section.appendChild(renderParsonsExercise(el, ae, qState, onUpdate));
    } else {
      section.appendChild(renderPrimmExercise(el, ae, qState, onUpdate, navigateToTab));
    }

    return section;
  }

  function renderSpacedRecallSection(el, concept, sessionState, onUpdate) {
    var cards = concept.quiz.spacedRecall;
    var currentStatus = sessionState.recallStatus[concept.id] || "unmarked";

    var section = el("section", { className: "card", "data-testid": "spaced-recall-section" });
    section.appendChild(
      el("div", { className: "concept-header-top" }, [
        el("div", null, [
          el("span", { className: "badge badge--accent" }, "C. Rappel espacé (J+2 / J+7)"),
          el("h3", { className: "card-title", style: { marginTop: "0.45rem" } }, "Ancrage de mémoire sans notes")
        ]),
        el("div", { className: "badge-row" }, [
          el(
            "button",
            {
              type: "button",
              className: currentStatus === "review" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
              "data-recall-mark": "review",
              onClick: function () {
                sessionState.recallStatus[concept.id] = "review";
                onUpdate();
              }
            },
            "Marquer : À revoir"
          ),
          el(
            "button",
            {
              type: "button",
              className: currentStatus === "mastered" ? "btn btn-primary btn-small" : "btn btn-secondary btn-small",
              "data-recall-mark": "mastered",
              onClick: function () {
                sessionState.recallStatus[concept.id] = "mastered";
                onUpdate();
              }
            },
            "Marquer : Maîtrisé"
          )
        ])
      ])
    );

    if (!sessionState.recallRevealedByConcept[concept.id]) {
      sessionState.recallRevealedByConcept[concept.id] = Object.create(null);
    }
    var revealedMap = sessionState.recallRevealedByConcept[concept.id];

    for (var i = 0; i < cards.length; i += 1) {
      (function (card, idx) {
        var isRevealed = Boolean(revealedMap[idx]);
        var cardEl = el("div", { className: "compare-pane", style: { marginTop: "0.7rem" } });

        cardEl.appendChild(
          el("div", { className: "badge-row" }, [
            el("span", { className: "badge badge--accent" }, card.cadence),
            card.isBoundary ? el("span", { className: "badge badge--roadmap" }, "Frontière") : null
          ])
        );
        cardEl.appendChild(el("p", { style: { margin: "0.45rem 0 0.55rem", fontWeight: "600" } }, card.question));

        cardEl.appendChild(
          el(
            "button",
            {
              type: "button",
              className: "btn btn-secondary btn-small",
              "data-reveal-recall": String(idx),
              onClick: function () {
                revealedMap[idx] = !isRevealed;
                onUpdate();
              }
            },
            isRevealed ? "Masquer la réponse modèle" : "Révéler les points clés et la réponse modèle"
          )
        );

        if (isRevealed) {
          var kpList = el("ul", { style: { margin: "0.5rem 0", paddingLeft: "1.2rem" } });
          for (var k = 0; k < card.expectedKeyPoints.length; k += 1) {
            kpList.appendChild(el("li", null, card.expectedKeyPoints[k]));
          }
          cardEl.appendChild(
            el("div", { className: "feedback-banner is-ok", style: { marginTop: "0.55rem" } }, [
              el("strong", null, "Points clés attendus :"),
              kpList,
              el("strong", null, "Réponse modèle : "),
              el("span", null, card.modelAnswer)
            ])
          );
        }

        section.appendChild(cardEl);
      })(cards[i], i);
    }

    return section;
  }

  function renderQuizTab(container, concept, sessionState, callbacks) {
    var el = dashboard.el;
    var clear = dashboard.clear;
    clear(container);

    if (!sessionState.quizByConcept[concept.id]) {
      sessionState.quizByConcept[concept.id] = {
        hingeSelectedId: null,
        hingeCorrect: false,
        magnitudeSelectedId: null,
        magnitudeCorrect: false,
        numericInput: "",
        calcFeedback: null,
        parsonsInitialized: false,
        parsonsPoolIds: [],
        parsonsSolutionIds: [],
        parsonsFeedback: null,
        primmSelectedId: null,
        primmCorrect: false,
        primmRunUnlocked: false,
        primmInvestigateText: "",
        primmInvestigateDone: false,
        hintsRevealed: 0,
        solutionRevealed: false,
        exercisePassed: false
      };
    }

    var qState = sessionState.quizByConcept[concept.id];
    var rerender = function () {
      renderQuizTab(container, concept, sessionState, callbacks);
      if (callbacks && typeof callbacks.onProgressChange === "function") {
        callbacks.onProgressChange();
      }
    };
    var navigateToTab =
      callbacks && typeof callbacks.navigateToTab === "function" ? callbacks.navigateToTab : function () {};

    container.appendChild(renderHingeSection(el, concept, qState, rerender));
    container.appendChild(renderActiveExerciseSection(el, concept, qState, rerender, navigateToTab));
    container.appendChild(renderSpacedRecallSection(el, concept, sessionState, rerender));
  }

  dashboard.quizEngine = {
    renderQuizTab: renderQuizTab
  };
})(typeof window !== "undefined" ? window : globalThis);
