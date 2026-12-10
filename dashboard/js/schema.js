(function (root) {
  "use strict";

  var EXPECTED_IDS = ["C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09", "C10"];
  var QUANTITATIVE_IDS = { C03: true, C04: true, C06: true, C08: true };
  var VALID_NATURES = { concept: true, processus: true, "procédure": true, arbitrage: true };
  var VALID_STATUSES = { implemented: true, roadmap: true };
  var VALID_EXERCISE_TYPES = { primm: true, parsons: true, calculation: true };
  var VALID_CADENCES = { "J+2": true, "J+7": true };
  var FORBIDDEN_FEEDBACK_RE = /\b(bravo|génie|tu es brillant|tu as peut-être raison)\b/i;

  var state = {
    conceptsById: Object.create(null),
    inventory: { entries: [] },
    visualizers: Object.create(null)
  };

  function isNonEmptyString(val) {
    return typeof val === "string" && val.trim().length > 0;
  }

  function countWords(text) {
    if (typeof text !== "string") return 0;
    var trimmed = text.trim();
    if (!trimmed) return 0;
    return trimmed.split(/\s+/).length;
  }

  function checkFeedbackString(errors, path, text) {
    if (!isNonEmptyString(text)) {
      errors.push(path + " must be a non-empty string");
      return;
    }
    if (FORBIDDEN_FEEDBACK_RE.test(text)) {
      errors.push(path + " contains forbidden hollow praise or false validation");
    }
  }

  function registerConcepts(conceptsArray) {
    if (!Array.isArray(conceptsArray)) {
      throw new Error("registerConcepts expects an array of concepts");
    }
    for (var i = 0; i < conceptsArray.length; i += 1) {
      var concept = conceptsArray[i];
      if (!concept || !isNonEmptyString(concept.id)) {
        throw new Error("Each concept must have a non-empty string id");
      }
      state.conceptsById[concept.id] = concept;
    }
    return getConcepts();
  }

  function registerInventory(manifestObject) {
    if (!manifestObject || !Array.isArray(manifestObject.entries)) {
      throw new Error("registerInventory expects { entries: [...] }");
    }
    state.inventory = manifestObject;
    return state.inventory;
  }

  function registerVisualizer(vizId, mountFn) {
    if (!isNonEmptyString(vizId) || typeof mountFn !== "function") {
      throw new Error("registerVisualizer expects (vizId: string, mountFn: function)");
    }
    state.visualizers[vizId] = mountFn;
  }

  function getConcepts() {
    var list = [];
    for (var i = 0; i < EXPECTED_IDS.length; i += 1) {
      var id = EXPECTED_IDS[i];
      if (state.conceptsById[id]) {
        list.push(state.conceptsById[id]);
      }
    }
    var keys = Object.keys(state.conceptsById).sort();
    for (var j = 0; j < keys.length; j += 1) {
      var k = keys[j];
      if (EXPECTED_IDS.indexOf(k) === -1) {
        list.push(state.conceptsById[k]);
      }
    }
    return list;
  }

  function getConcept(id) {
    return state.conceptsById[id] || null;
  }

  function getInventory() {
    return state.inventory;
  }

  function getVisualizer(vizId) {
    return state.visualizers[vizId] || null;
  }

  function resetRegistrations() {
    state.conceptsById = Object.create(null);
    state.inventory = { entries: [] };
    state.visualizers = Object.create(null);
  }

  function validateConcept(concept) {
    var errors = [];
    if (!concept || typeof concept !== "object") {
      return { valid: false, errors: ["concept must be an object"] };
    }

    var id = concept.id || "<unknown>";
    if (EXPECTED_IDS.indexOf(concept.id) === -1) {
      errors.push(id + ".id must be one of " + EXPECTED_IDS.join(", "));
    }
    if (!isNonEmptyString(concept.theme)) errors.push(id + ".theme must be non-empty");
    if (!isNonEmptyString(concept.title)) errors.push(id + ".title must be non-empty");
    if (!VALID_STATUSES[concept.status]) errors.push(id + ".status must be 'implemented' or 'roadmap'");
    if (!isNonEmptyString(concept.statusLabel)) errors.push(id + ".statusLabel must be non-empty");
    if (!VALID_NATURES[concept.nature]) {
      errors.push(id + ".nature must be concept|processus|procédure|arbitrage");
    }
    if (!isNonEmptyString(concept.objective)) errors.push(id + ".objective must be non-empty");
    if (!Array.isArray(concept.repoFiles) || concept.repoFiles.length === 0) {
      errors.push(id + ".repoFiles must be a non-empty array");
    } else {
      for (var rf = 0; rf < concept.repoFiles.length; rf += 1) {
        if (!isNonEmptyString(concept.repoFiles[rf])) {
          errors.push(id + ".repoFiles[" + rf + "] must be non-empty");
        }
      }
    }

    // STEP 1: diagnosticPrediction
    var dp = concept.diagnosticPrediction;
    if (!dp || typeof dp !== "object") {
      errors.push(id + ".diagnosticPrediction is required");
    } else {
      if (!isNonEmptyString(dp.scenario)) errors.push(id + ".diagnosticPrediction.scenario must be non-empty");
      if (!isNonEmptyString(dp.prompt)) errors.push(id + ".diagnosticPrediction.prompt must be non-empty");
      if (!Array.isArray(dp.options) || dp.options.length < 2) {
        errors.push(id + ".diagnosticPrediction.options must have at least 2 options");
      } else {
        var dpCorrectCount = 0;
        for (var i = 0; i < dp.options.length; i += 1) {
          var opt = dp.options[i];
          if (!opt || !isNonEmptyString(opt.id)) {
            errors.push(id + ".diagnosticPrediction.options[" + i + "].id required");
          }
          if (!opt || !isNonEmptyString(opt.label)) {
            errors.push(id + ".diagnosticPrediction.options[" + i + "].label required");
          }
          if (!opt || typeof opt.isCorrect !== "boolean") {
            errors.push(id + ".diagnosticPrediction.options[" + i + "].isCorrect must be boolean");
          } else if (opt.isCorrect) {
            dpCorrectCount += 1;
          }
          checkFeedbackString(
            errors,
            id + ".diagnosticPrediction.options[" + i + "].gapFeedback",
            opt ? opt.gapFeedback : ""
          );
        }
        if (dpCorrectCount < 1) {
          errors.push(id + ".diagnosticPrediction.options must have at least 1 correct option");
        }
      }
      var rev = dp.observationReveal;
      if (!rev || typeof rev !== "object") {
        errors.push(id + ".diagnosticPrediction.observationReveal is required");
      } else {
        if (!isNonEmptyString(rev.actualOutcome)) {
          errors.push(id + ".diagnosticPrediction.observationReveal.actualOutcome required");
        }
        if (!isNonEmptyString(rev.evidenceCodeOrMetric)) {
          errors.push(id + ".diagnosticPrediction.observationReveal.evidenceCodeOrMetric required");
        }
        if (!isNonEmptyString(rev.coreTakeaway)) {
          errors.push(id + ".diagnosticPrediction.observationReveal.coreTakeaway required");
        }
      }
    }

    // STEP 2: coreBlocks, glossary, workedExample
    if (!Array.isArray(concept.coreBlocks) || concept.coreBlocks.length === 0) {
      errors.push(id + ".coreBlocks must be a non-empty array");
    } else {
      for (var cb = 0; cb < concept.coreBlocks.length; cb += 1) {
        var block = concept.coreBlocks[cb];
        if (!block || !isNonEmptyString(block.heading)) {
          errors.push(id + ".coreBlocks[" + cb + "].heading must be non-empty");
        }
        if (!block || !isNonEmptyString(block.body)) {
          errors.push(id + ".coreBlocks[" + cb + "].body must be non-empty");
        } else {
          var wc = countWords(block.body);
          if (wc > 200) {
            errors.push(id + ".coreBlocks[" + cb + "].body wordCount (" + wc + ") exceeds 200");
          }
        }
        if (block && block.simplificationNote !== undefined && block.simplificationNote !== null) {
          if (
            typeof block.simplificationNote !== "object" ||
            !isNonEmptyString(block.simplificationNote.simplified) ||
            !isNonEmptyString(block.simplificationNote.omitted)
          ) {
            errors.push(id + ".coreBlocks[" + cb + "].simplificationNote must have simplified and omitted");
          }
        }
      }
    }

    if (!Array.isArray(concept.glossary) || concept.glossary.length === 0) {
      errors.push(id + ".glossary must be a non-empty array");
    } else {
      for (var g = 0; g < concept.glossary.length; g += 1) {
        var gItem = concept.glossary[g];
        if (!gItem || !isNonEmptyString(gItem.term) || !isNonEmptyString(gItem.definition)) {
          errors.push(id + ".glossary[" + g + "] must have term and definition");
        }
      }
    }

    if (concept.nature === "procédure") {
      var we = concept.workedExample;
      if (!we || typeof we !== "object") {
        errors.push(id + ".workedExample is required when nature === 'procédure'");
      } else {
        if (!isNonEmptyString(we.title)) errors.push(id + ".workedExample.title required");
        if (!isNonEmptyString(we.context)) errors.push(id + ".workedExample.context required");
        if (!Array.isArray(we.decisionPoints) || we.decisionPoints.length === 0) {
          errors.push(id + ".workedExample.decisionPoints must be non-empty for 'procédure'");
        } else {
          for (var dpIdx = 0; dpIdx < we.decisionPoints.length; dpIdx += 1) {
            var pt = we.decisionPoints[dpIdx];
            if (
              !pt ||
              !isNonEmptyString(pt.step) ||
              !isNonEmptyString(pt.choice) ||
              !isNonEmptyString(pt.rationale)
            ) {
              errors.push(id + ".workedExample.decisionPoints[" + dpIdx + "] needs step, choice, rationale");
            }
          }
        }
      }
    }

    // STEP 3: analogy
    var an = concept.analogy;
    if (!an || typeof an !== "object") {
      errors.push(id + ".analogy is required");
    } else {
      if (!isNonEmptyString(an.difficultyNote)) errors.push(id + ".analogy.difficultyNote required");
      if (!isNonEmptyString(an.sourceDomain)) errors.push(id + ".analogy.sourceDomain required");
      if (!Array.isArray(an.mappings) || an.mappings.length === 0) {
        errors.push(id + ".analogy.mappings must be non-empty");
      } else {
        for (var m = 0; m < an.mappings.length; m += 1) {
          if (!an.mappings[m] || !isNonEmptyString(an.mappings[m].analogue) || !isNonEmptyString(an.mappings[m].target)) {
            errors.push(id + ".analogy.mappings[" + m + "] needs analogue and target");
          }
        }
      }
      if (!Array.isArray(an.breaksAt) || an.breaksAt.length < 2) {
        errors.push(id + ".analogy.breaksAt must have at least 2 breakdown limits");
      } else {
        for (var b = 0; b < an.breaksAt.length; b += 1) {
          if (!isNonEmptyString(an.breaksAt[b])) {
            errors.push(id + ".analogy.breaksAt[" + b + "] must be non-empty");
          }
        }
      }
      var cq = an.checkQuestion;
      if (!cq || !isNonEmptyString(cq.question) || !Array.isArray(cq.options) || cq.options.length < 2) {
        errors.push(id + ".analogy.checkQuestion requires question and >= 2 options");
      } else {
        var cqCorrect = 0;
        for (var co = 0; co < cq.options.length; co += 1) {
          var cOpt = cq.options[co];
          if (!cOpt || !isNonEmptyString(cOpt.id) || !isNonEmptyString(cOpt.label)) {
            errors.push(id + ".analogy.checkQuestion.options[" + co + "] needs id and label");
          }
          if (!cOpt || typeof cOpt.isCorrect !== "boolean") {
            errors.push(id + ".analogy.checkQuestion.options[" + co + "].isCorrect must be boolean");
          } else if (cOpt.isCorrect) {
            cqCorrect += 1;
          }
          checkFeedbackString(
            errors,
            id + ".analogy.checkQuestion.options[" + co + "].feedback",
            cOpt ? cOpt.feedback : ""
          );
        }
        if (cqCorrect < 1) {
          errors.push(id + ".analogy.checkQuestion.options needs at least 1 correct option");
        }
      }
    }

    // STEP 4: boundary, misconceptions, tradeoffs
    var bd = concept.boundary;
    if (!bd || typeof bd !== "object") {
      errors.push(id + ".boundary is required");
    } else {
      if (!Array.isArray(bd.variedExamples) || bd.variedExamples.length !== 2) {
        errors.push(id + ".boundary.variedExamples must have length === 2");
      } else {
        for (var ve = 0; ve < 2; ve += 1) {
          var ex = bd.variedExamples[ve];
          if (
            !ex ||
            !isNonEmptyString(ex.context) ||
            !isNonEmptyString(ex.scenario) ||
            !isNonEmptyString(ex.essentialTraits) ||
            !isNonEmptyString(ex.surfaceTraits)
          ) {
            errors.push(
              id + ".boundary.variedExamples[" + ve + "] needs context, scenario, essentialTraits, surfaceTraits"
            );
          }
        }
      }
      if (!isNonEmptyString(bd.typicalCase)) errors.push(id + ".boundary.typicalCase required");
      if (!isNonEmptyString(bd.limitCase)) errors.push(id + ".boundary.limitCase required");
      if (
        !bd.closeCounterExample ||
        !isNonEmptyString(bd.closeCounterExample.caseText) ||
        !isNonEmptyString(bd.closeCounterExample.failedCriterion)
      ) {
        errors.push(id + ".boundary.closeCounterExample needs caseText and failedCriterion");
      }
      if (!isNonEmptyString(bd.oneSentenceDefinition)) {
        errors.push(id + ".boundary.oneSentenceDefinition required");
      }
    }

    if (!Array.isArray(concept.misconceptions) || concept.misconceptions.length < 2) {
      errors.push(id + ".misconceptions must have at least 2 entries");
    } else {
      for (var mc = 0; mc < concept.misconceptions.length; mc += 1) {
        var mis = concept.misconceptions[mc];
        if (
          !mis ||
          !isNonEmptyString(mis.myth) ||
          !isNonEmptyString(mis.whySeductive) ||
          !isNonEmptyString(mis.whereItBreaks) ||
          !isNonEmptyString(mis.mechanism)
        ) {
          errors.push(id + ".misconceptions[" + mc + "] needs myth, whySeductive, whereItBreaks, mechanism");
        }
      }
    }

    var tr = concept.tradeoffs;
    if (!tr || typeof tr !== "object") {
      errors.push(id + ".tradeoffs is required");
    } else {
      if (!isNonEmptyString(tr.lifecycleRole)) errors.push(id + ".tradeoffs.lifecycleRole required");
      if (!isNonEmptyString(tr.gained)) errors.push(id + ".tradeoffs.gained required");
      if (!isNonEmptyString(tr.paid)) errors.push(id + ".tradeoffs.paid required");
      if (!isNonEmptyString(tr.breaksOutsideBounds)) errors.push(id + ".tradeoffs.breaksOutsideBounds required");
      if (!Array.isArray(tr.repoAnchors) || tr.repoAnchors.length === 0) {
        errors.push(id + ".tradeoffs.repoAnchors must be a non-empty array");
      } else {
        for (var ra = 0; ra < tr.repoAnchors.length; ra += 1) {
          var anchor = tr.repoAnchors[ra];
          if (
            !anchor ||
            !isNonEmptyString(anchor.file) ||
            !isNonEmptyString(anchor.symbol) ||
            !isNonEmptyString(anchor.detail)
          ) {
            errors.push(id + ".tradeoffs.repoAnchors[" + ra + "] needs file, symbol, detail");
          }
        }
      }
    }

    // STEP 5: visualization
    var vz = concept.visualization;
    if (!vz || typeof vz !== "object") {
      errors.push(id + ".visualization is required");
    } else {
      if (!isNonEmptyString(vz.id)) errors.push(id + ".visualization.id required");
      if (!isNonEmptyString(vz.title)) errors.push(id + ".visualization.title required");
      if (!isNonEmptyString(vz.objective)) errors.push(id + ".visualization.objective required");
      if (!isNonEmptyString(vz.predictPrompt)) errors.push(id + ".visualization.predictPrompt required");
    }

    // STEP 6 & 8: quiz
    var qz = concept.quiz;
    if (!qz || typeof qz !== "object") {
      errors.push(id + ".quiz is required");
    } else {
      var hq = qz.hingeQuestion;
      if (!hq || !isNonEmptyString(hq.question) || !Array.isArray(hq.options) || hq.options.length < 2) {
        errors.push(id + ".quiz.hingeQuestion needs question and >= 2 options");
      } else {
        var hqCorrect = 0;
        for (var ho = 0; ho < hq.options.length; ho += 1) {
          var hOpt = hq.options[ho];
          if (!hOpt || !isNonEmptyString(hOpt.id) || !isNonEmptyString(hOpt.label)) {
            errors.push(id + ".quiz.hingeQuestion.options[" + ho + "] needs id and label");
          }
          if (!hOpt || typeof hOpt.isCorrect !== "boolean") {
            errors.push(id + ".quiz.hingeQuestion.options[" + ho + "].isCorrect must be boolean");
          } else if (hOpt.isCorrect) {
            hqCorrect += 1;
          }
          if (!hOpt || !isNonEmptyString(hOpt.misconceptionTag)) {
            errors.push(id + ".quiz.hingeQuestion.options[" + ho + "].misconceptionTag required");
          }
          checkFeedbackString(
            errors,
            id + ".quiz.hingeQuestion.options[" + ho + "].feedback",
            hOpt ? hOpt.feedback : ""
          );
        }
        if (hqCorrect < 1) {
          errors.push(id + ".quiz.hingeQuestion.options needs >= 1 correct option");
        }
      }

      var ae = qz.activeExercise;
      if (!ae || typeof ae !== "object") {
        errors.push(id + ".quiz.activeExercise is required");
      } else {
        if (!VALID_EXERCISE_TYPES[ae.type]) {
          errors.push(id + ".quiz.activeExercise.type must be primm|parsons|calculation");
        }
        if (QUANTITATIVE_IDS[concept.id] && ae.type !== "calculation") {
          errors.push(id + ".quiz.activeExercise.type must be 'calculation' for quantitative concept " + id);
        }
        if (!isNonEmptyString(ae.title)) errors.push(id + ".quiz.activeExercise.title required");
        if (!isNonEmptyString(ae.prompt)) errors.push(id + ".quiz.activeExercise.prompt required");
        if (!isNonEmptyString(ae.codeOrSetup)) errors.push(id + ".quiz.activeExercise.codeOrSetup required");
        if (!Array.isArray(ae.hints) || ae.hints.length !== 2) {
          errors.push(id + ".quiz.activeExercise.hints must have length === 2");
        } else {
          if (!isNonEmptyString(ae.hints[0]) || !isNonEmptyString(ae.hints[1])) {
            errors.push(id + ".quiz.activeExercise.hints entries must be non-empty");
          }
        }
        if (!isNonEmptyString(ae.solutionCommented)) {
          errors.push(id + ".quiz.activeExercise.solutionCommented required");
        }
        if (!isNonEmptyString(ae.whyStepQuestion)) {
          errors.push(id + ".quiz.activeExercise.whyStepQuestion required");
        }

        if (ae.type === "calculation") {
          if (!isNonEmptyString(ae.magnitudeEstimatePrompt)) {
            errors.push(id + ".quiz.activeExercise.magnitudeEstimatePrompt required for calculation");
          }
          if (!Array.isArray(ae.magnitudeOptions) || ae.magnitudeOptions.length < 2) {
            errors.push(id + ".quiz.activeExercise.magnitudeOptions needs >= 2 options");
          } else {
            var magCorrect = 0;
            for (var mo = 0; mo < ae.magnitudeOptions.length; mo += 1) {
              var mOpt = ae.magnitudeOptions[mo];
              if (!mOpt || !isNonEmptyString(mOpt.id) || !isNonEmptyString(mOpt.label)) {
                errors.push(id + ".quiz.activeExercise.magnitudeOptions[" + mo + "] needs id and label");
              }
              if (!mOpt || typeof mOpt.isCorrect !== "boolean") {
                errors.push(id + ".quiz.activeExercise.magnitudeOptions[" + mo + "].isCorrect must be boolean");
              } else if (mOpt.isCorrect) {
                magCorrect += 1;
              }
              checkFeedbackString(
                errors,
                id + ".quiz.activeExercise.magnitudeOptions[" + mo + "].feedback",
                mOpt ? mOpt.feedback : ""
              );
            }
            if (magCorrect < 1) {
              errors.push(id + ".quiz.activeExercise.magnitudeOptions needs >= 1 correct option");
            }
          }
          if (!isNonEmptyString(ae.numericPrompt)) {
            errors.push(id + ".quiz.activeExercise.numericPrompt required");
          }
          if (typeof ae.expectedNumber !== "number" || !isFinite(ae.expectedNumber)) {
            errors.push(id + ".quiz.activeExercise.expectedNumber must be a finite number");
          }
          if (typeof ae.tolerance !== "number" || !isFinite(ae.tolerance) || ae.tolerance < 0) {
            errors.push(id + ".quiz.activeExercise.tolerance must be a non-negative finite number");
          }
          if (!isNonEmptyString(ae.unit)) {
            errors.push(id + ".quiz.activeExercise.unit required");
          }
          if (ae.commonMistakes !== undefined) {
            if (!Array.isArray(ae.commonMistakes)) {
              errors.push(id + ".quiz.activeExercise.commonMistakes must be an array");
            } else {
              for (var cm = 0; cm < ae.commonMistakes.length; cm += 1) {
                var mistake = ae.commonMistakes[cm];
                if (!mistake || typeof mistake.wrongValue !== "number" || !isFinite(mistake.wrongValue)) {
                  errors.push(id + ".quiz.activeExercise.commonMistakes[" + cm + "].wrongValue must be finite number");
                }
                checkFeedbackString(
                  errors,
                  id + ".quiz.activeExercise.commonMistakes[" + cm + "].feedback",
                  mistake ? mistake.feedback : ""
                );
              }
            }
          }
        } else if (ae.type === "parsons") {
          if (!Array.isArray(ae.items) || ae.items.length < 2) {
            errors.push(id + ".quiz.activeExercise.items must have >= 2 items");
          }
          if (!Array.isArray(ae.correctOrder) || ae.correctOrder.length < 1) {
            errors.push(id + ".quiz.activeExercise.correctOrder must be non-empty");
          }
          if (!isNonEmptyString(ae.distractorId)) {
            errors.push(id + ".quiz.activeExercise.distractorId is required for parsons");
          }
          if (Array.isArray(ae.items)) {
            var itemIds = Object.create(null);
            for (var pi = 0; pi < ae.items.length; pi += 1) {
              var pItem = ae.items[pi];
              if (!pItem || !isNonEmptyString(pItem.id) || !isNonEmptyString(pItem.text)) {
                errors.push(id + ".quiz.activeExercise.items[" + pi + "] needs id and text");
              } else {
                itemIds[pItem.id] = true;
              }
            }
            if (isNonEmptyString(ae.distractorId) && !itemIds[ae.distractorId]) {
              errors.push(id + ".quiz.activeExercise.distractorId must appear in items");
            }
            if (Array.isArray(ae.correctOrder)) {
              var seenOrder = Object.create(null);
              for (var coIdx = 0; coIdx < ae.correctOrder.length; coIdx += 1) {
                var cid = ae.correctOrder[coIdx];
                if (!itemIds[cid]) {
                  errors.push(id + ".quiz.activeExercise.correctOrder[" + coIdx + "] not found in items: " + cid);
                }
                if (seenOrder[cid]) {
                  errors.push(id + ".quiz.activeExercise.correctOrder contains duplicate id: " + cid);
                }
                seenOrder[cid] = true;
                if (cid === ae.distractorId) {
                  errors.push(id + ".quiz.activeExercise.correctOrder MUST NOT include distractorId");
                }
              }
            }
          }
        } else if (ae.type === "primm") {
          if (!Array.isArray(ae.options) || ae.options.length < 2) {
            errors.push(id + ".quiz.activeExercise.options needs >= 2 options for primm");
          } else {
            var primmCorrect = 0;
            for (var po = 0; po < ae.options.length; po += 1) {
              var pOpt = ae.options[po];
              if (!pOpt || !isNonEmptyString(pOpt.id) || !isNonEmptyString(pOpt.label)) {
                errors.push(id + ".quiz.activeExercise.options[" + po + "] needs id and label");
              }
              if (!pOpt || typeof pOpt.isCorrect !== "boolean") {
                errors.push(id + ".quiz.activeExercise.options[" + po + "].isCorrect must be boolean");
              } else if (pOpt.isCorrect) {
                primmCorrect += 1;
              }
              checkFeedbackString(
                errors,
                id + ".quiz.activeExercise.options[" + po + "].feedback",
                pOpt ? pOpt.feedback : ""
              );
            }
            if (primmCorrect < 1) {
              errors.push(id + ".quiz.activeExercise.options needs >= 1 correct option");
            }
          }
          if (!isNonEmptyString(ae.modifyVisualPrompt)) {
            errors.push(id + ".quiz.activeExercise.modifyVisualPrompt required for primm");
          }
        }
      }

      var sr = qz.spacedRecall;
      if (!Array.isArray(sr) || sr.length < 3 || sr.length > 4) {
        errors.push(id + ".quiz.spacedRecall must have 3 to 4 items");
      } else {
        var boundaryCount = 0;
        for (var s = 0; s < sr.length; s += 1) {
          var card = sr[s];
          if (!card || !VALID_CADENCES[card.cadence]) {
            errors.push(id + ".quiz.spacedRecall[" + s + "].cadence must be 'J+2' or 'J+7'");
          }
          if (!card || typeof card.isBoundary !== "boolean") {
            errors.push(id + ".quiz.spacedRecall[" + s + "].isBoundary must be boolean");
          } else if (card.isBoundary) {
            boundaryCount += 1;
          }
          if (!card || !isNonEmptyString(card.question)) {
            errors.push(id + ".quiz.spacedRecall[" + s + "].question required");
          }
          if (!card || !Array.isArray(card.expectedKeyPoints) || card.expectedKeyPoints.length === 0) {
            errors.push(id + ".quiz.spacedRecall[" + s + "].expectedKeyPoints must be non-empty");
          }
          if (!card || !isNonEmptyString(card.modelAnswer)) {
            errors.push(id + ".quiz.spacedRecall[" + s + "].modelAnswer required");
          }
        }
        if (boundaryCount < 1) {
          errors.push(id + ".quiz.spacedRecall must include at least 1 item with isBoundary: true");
        }
      }
    }

    return { valid: errors.length === 0, errors: errors };
  }

  function validateInventory(manifest) {
    var errors = [];
    if (!manifest || !Array.isArray(manifest.entries) || manifest.entries.length === 0) {
      return { valid: false, errors: ["inventory.entries must be a non-empty array"] };
    }
    var seenPaths = Object.create(null);
    for (var i = 0; i < manifest.entries.length; i += 1) {
      var entry = manifest.entries[i];
      if (!entry || !isNonEmptyString(entry.path)) {
        errors.push("inventory.entries[" + i + "].path must be non-empty");
        continue;
      }
      if (seenPaths[entry.path]) {
        errors.push("duplicate inventory path: " + entry.path);
      }
      seenPaths[entry.path] = true;
      if (entry.kind !== "file" && entry.kind !== "dir") {
        errors.push("inventory.entries[" + i + "].kind must be 'file' or 'dir'");
      }
      if (!VALID_STATUSES[entry.status]) {
        errors.push("inventory.entries[" + i + "].status must be 'implemented' or 'roadmap'");
      }
      if (!isNonEmptyString(entry.note)) {
        errors.push("inventory.entries[" + i + "].note must be non-empty");
      }
      if (!Array.isArray(entry.concepts) || entry.concepts.length === 0) {
        errors.push("inventory.entries[" + i + "].concepts must be non-empty");
      } else {
        for (var j = 0; j < entry.concepts.length; j += 1) {
          if (EXPECTED_IDS.indexOf(entry.concepts[j]) === -1) {
            errors.push("inventory.entries[" + i + "] has invalid concept id: " + entry.concepts[j]);
          }
        }
      }
    }
    return { valid: errors.length === 0, errors: errors };
  }

  function validateAll() {
    var errors = [];
    for (var i = 0; i < EXPECTED_IDS.length; i += 1) {
      var id = EXPECTED_IDS[i];
      var concept = getConcept(id);
      if (!concept) {
        errors.push("Missing concept " + id);
      } else {
        var res = validateConcept(concept);
        for (var j = 0; j < res.errors.length; j += 1) {
          errors.push(res.errors[j]);
        }
      }
    }
    var invRes = validateInventory(state.inventory);
    for (var k = 0; k < invRes.errors.length; k += 1) {
      errors.push(invRes.errors[k]);
    }
    return { valid: errors.length === 0, errors: errors };
  }

  // Safe-DOM Helpers (strictly createElement / createElementNS / textContent)
  function applyAttrs(node, attrs) {
    if (!attrs || typeof attrs !== "object") return;
    var keys = Object.keys(attrs);
    for (var i = 0; i < keys.length; i += 1) {
      var key = keys[i];
      var val = attrs[key];
      if (val === undefined || val === null || val === false) continue;
      if (key === "className") {
        node.setAttribute("class", String(val));
      } else if (key === "textContent") {
        node.textContent = String(val);
      } else if (key === "dataset" && typeof val === "object") {
        var dKeys = Object.keys(val);
        for (var d = 0; d < dKeys.length; d += 1) {
          node.dataset[dKeys[d]] = String(val[dKeys[d]]);
        }
      } else if (key === "style" && typeof val === "object") {
        var sKeys = Object.keys(val);
        for (var s = 0; s < sKeys.length; s += 1) {
          node.style[sKeys[s]] = String(val[sKeys[s]]);
        }
      } else if (key.indexOf("on") === 0 && typeof val === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), val);
      } else if (val === true) {
        node.setAttribute(key, "");
      } else {
        node.setAttribute(key, String(val));
      }
    }
  }

  function appendContent(node, content) {
    if (content === undefined || content === null || content === false) return;
    if (Array.isArray(content)) {
      for (var i = 0; i < content.length; i += 1) {
        appendContent(node, content[i]);
      }
      return;
    }
    if (typeof content === "string" || typeof content === "number") {
      node.appendChild(document.createTextNode(String(content)));
      return;
    }
    if (typeof content === "object" && content.nodeType) {
      node.appendChild(content);
    }
  }

  function el(tag, attrs, content) {
    var node = document.createElement(tag);
    applyAttrs(node, attrs);
    appendContent(node, content);
    return node;
  }

  function svgEl(tag, attrs, content) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    applyAttrs(node, attrs);
    appendContent(node, content);
    return node;
  }

  function clear(node) {
    if (!node) return;
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  var api = {
    EXPECTED_IDS: EXPECTED_IDS.slice(),
    QUANTITATIVE_IDS: ["C03", "C04", "C06", "C08"],
    registerConcepts: registerConcepts,
    registerInventory: registerInventory,
    registerVisualizer: registerVisualizer,
    getConcepts: getConcepts,
    getConcept: getConcept,
    getInventory: getInventory,
    getVisualizer: getVisualizer,
    resetRegistrations: resetRegistrations,
    validateConcept: validateConcept,
    validateInventory: validateInventory,
    validateAll: validateAll,
    countWords: countWords,
    el: el,
    svgEl: svgEl,
    clear: clear
  };

  root.RAGDashboard = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
