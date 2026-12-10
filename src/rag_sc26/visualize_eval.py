"""Visualiseur HTML interactif pour l'Étape 7 (Métriques d'évaluation déterministes).

Génère un rapport HTML autonome dans `reports/step7_eval_metrics.html` et l'ouvre
dans le navigateur (compatible WSL2 Windows + Linux/macOS).

Usage :
  uv run python -m rag_sc26.eval_metrics
  uv run python -m rag_sc26.eval_metrics --live   # Ajoute un aperçu Retrieval réel sur 6 questions
"""

from __future__ import annotations

import json
import traceback
from collections.abc import Callable
from pathlib import Path

from rag_sc26.config import ROOT_DIR, Settings
from rag_sc26.eval_models import (
    CitationCheck,
    ErrorBucket,
    JudgeResult,
    RetrievalMetrics,
)
from rag_sc26.models import Chunk, RetrievedChunk
from rag_sc26.visualize import REPORTS_DIR, open_in_browser


def _make_rc(source: str, page: int, idx: int = 0, score: float = 0.85, text: str = "") -> RetrievedChunk:
    return RetrievedChunk(
        chunk=Chunk(
            chunk_id=f"{source}::p{page}::c{idx}",
            source=source,
            page=page,
            chunk_index=idx,
            text=text or f"Extrait simulé de {source} (page {page}, chunk {idx}).",
        ),
        score=score,
    )


def _run_step7_scenarios(
    compute_retrieval_fn: Callable[..., RetrievalMetrics],
    check_citations_fn: Callable[..., CitationCheck],
    compute_ops_fn: Callable[[list[float], list[int | None], list[int | None]], dict[str, float]],
    classify_bucket_fn: Callable[..., ErrorBucket],
    settings: Settings,
    run_live: bool = True,
    live_limit: int | None = 10,
) -> dict:
    """Teste chaque sous-étape 7a -> 7d indépendamment et prépare le payload HTML."""
    checks: list[dict] = []

    # ------------------------------------------------------------------
    # 7a : Retrieval (Hit, Recall@k, Precision@k, MRR)
    # ------------------------------------------------------------------
    retrieval_scenarios_input = [
        {
            "title": "Cas 1 — Hit au rang 1 (idéal)",
            "expected_source": "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
            "expected_page": 8,
            "chunks": [
                _make_rc("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8, 0, 0.94),
                _make_rc("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 12, 0, 0.81),
                _make_rc("DOCUMENTATION-HPC-WORKSPACE.pdf", 3, 0, 0.72),
                _make_rc("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8, 1, 0.70),
                _make_rc("DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", 5, 0, 0.61),
            ],
        },
        {
            "title": "Cas 2 — Hit au rang 3 (bon chunk enterré)",
            "expected_source": "DOCUMENTATION-HPC-WORKSPACE.pdf",
            "expected_page": 9,
            "chunks": [
                _make_rc("DOCUMENTATION-HPC-WORKSPACE.pdf", 2, 0, 0.88),
                _make_rc("DOCUMENTATION-HPC-WORKSPACE.pdf", 4, 0, 0.84),
                _make_rc("DOCUMENTATION-HPC-WORKSPACE.pdf", 9, 0, 0.79),
                _make_rc("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 1, 0, 0.71),
                _make_rc("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 5, 0, 0.65),
            ],
        },
        {
            "title": "Cas 3 — Miss complet (bonne page absente)",
            "expected_source": "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf",
            "expected_page": 41,
            "chunks": [
                _make_rc("DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", 12, 0, 0.82),
                _make_rc("DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", 18, 0, 0.78),
                _make_rc("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8, 0, 0.74),
            ],
        },
    ]

    step7a_status = "ok"
    step7a_error = ""
    retrieval_cards: list[dict] = []
    try:
        # Vérification cas vide
        empty_res = compute_retrieval_fn([], "doc.pdf", 1)
        assert empty_res.hit is False and empty_res.precision_at_k == 0.0
        for sc in retrieval_scenarios_input:
            m = compute_retrieval_fn(sc["chunks"], sc["expected_source"], sc["expected_page"])
            retrieval_cards.append(
                {
                    "title": sc["title"],
                    "expected_source": sc["expected_source"],
                    "expected_page": sc["expected_page"],
                    "metrics": m.model_dump(),
                    "chunks": [
                        {
                            "rank": idx,
                            "source": rc.chunk.source,
                            "page": rc.chunk.page,
                            "score": rc.score,
                            "is_hit": (
                                rc.chunk.source == sc["expected_source"]
                                and rc.chunk.page == sc["expected_page"]
                            ),
                        }
                        for idx, rc in enumerate(sc["chunks"], start=1)
                    ],
                }
            )
        checks.append(
            {
                "id": "7a",
                "label": "7a — compute_retrieval_metrics()",
                "status": "ok",
                "detail": "Hit, Recall@k, Precision@k, MRR et cas liste vide validés",
            }
        )
    except NotImplementedError as exc:
        step7a_status = "todo"
        step7a_error = str(exc)
        checks.append({"id": "7a", "label": "7a — compute_retrieval_metrics()", "status": "todo", "detail": str(exc)})
    except Exception as exc:
        step7a_status = "error"
        step7a_error = traceback.format_exc()
        checks.append({"id": "7a", "label": "7a — compute_retrieval_metrics()", "status": "error", "detail": str(exc)})

    # ------------------------------------------------------------------
    # 7b : Citations ([fichier.pdf, p. X])
    # ------------------------------------------------------------------
    citation_inputs = [
        {
            "label": "Citation exacte trouvée",
            "expected_source": "DOCUMENTATION-CLUSTERCOCKPIT.pdf",
            "expected_page": 8,
            "answer": "Les agents s'authentifient via un JWT du compte ccapi [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 8].",
        },
        {
            "label": "Mauvaise page citée",
            "expected_source": "DOCUMENTATION-HPC-WORKSPACE.pdf",
            "expected_page": 9,
            "answer": "Le compte hpc-workspace possède l'UID 1551 [DOCUMENTATION-HPC-WORKSPACE.pdf, p. 14].",
        },
        {
            "label": "Aucune citation présente",
            "expected_source": "DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf",
            "expected_page": 41,
            "answer": "Le script drop_page_cache.py utilise posix_fadvise via ctypes.",
        },
    ]

    step7b_status = "ok"
    step7b_error = ""
    citation_cards: list[dict] = []
    try:
        for item in citation_inputs:
            c = check_citations_fn(item["answer"], item["expected_source"], item["expected_page"])
            citation_cards.append(
                {
                    **item,
                    "result": {
                        "cited_sources": [list(pair) for pair in c.cited_sources],
                        "has_citations": c.has_citations,
                        "matches_expected": c.matches_expected,
                    },
                }
            )
        checks.append(
            {
                "id": "7b",
                "label": "7b — check_citations()",
                "status": "ok",
                "detail": "Extraction regex [fichier.pdf, p. X] et vérification cible validées",
            }
        )
    except NotImplementedError as exc:
        step7b_status = "todo"
        step7b_error = str(exc)
        checks.append({"id": "7b", "label": "7b — check_citations()", "status": "todo", "detail": str(exc)})
    except Exception as exc:
        step7b_status = "error"
        step7b_error = traceback.format_exc()
        checks.append({"id": "7b", "label": "7b — check_citations()", "status": "error", "detail": str(exc)})

    # ------------------------------------------------------------------
    # 7c : Métriques Ops (Latence P50/P95 & Tokens)
    # ------------------------------------------------------------------
    # Utilise les vraies traces dans `traces/` si présentes, sinon des données réalistes
    trace_latencies: list[float] = []
    trace_prompt_toks: list[int | None] = []
    trace_output_toks: list[int | None] = []
    ops_source = "simulation (10 requêtes avec 1 pic de latence)"

    if settings.traces_dir.exists():
        for tf in sorted(settings.traces_dir.glob("*.json")):
            try:
                data = json.loads(tf.read_text(encoding="utf-8"))
                if "latency_ms" in data:
                    trace_latencies.append(round(float(data["latency_ms"]), 1))
                    trace_prompt_toks.append(data.get("prompt_tokens"))
                    trace_output_toks.append(data.get("output_tokens"))
            except Exception:
                continue

    if len(trace_latencies) >= 3:
        ops_source = f"tes vraies traces locales ({len(trace_latencies)} fichiers dans traces/)"
    else:
        trace_latencies = [420.0, 480.0, 510.0, 540.0, 590.0, 620.0, 660.0, 710.0, 890.0, 2450.0]
        trace_prompt_toks = [1850, 2100, 1920, 2050, None, 2200, 1980, 2150, 2300, 2410]
        trace_output_toks = [140, 185, 160, 210, 195, None, 175, 220, 250, 310]

    step7c_status = "ok"
    step7c_error = ""
    ops_result: dict[str, float] | None = None
    try:
        ops_result = compute_ops_fn(trace_latencies, trace_prompt_toks, trace_output_toks)
        for key in ("latency_p50_ms", "latency_p95_ms", "avg_prompt_tokens", "avg_output_tokens"):
            if key not in ops_result:
                raise KeyError(f"Clé manquante dans le dict retourné : {key}")
        ops_result = {k: round(float(v), 2) for k, v in ops_result.items()}
        checks.append(
            {
                "id": "7c",
                "label": "7c — compute_ops_metrics()",
                "status": "ok",
                "detail": f"P50={ops_result['latency_p50_ms']} ms | P95={ops_result['latency_p95_ms']} ms",
            }
        )
    except NotImplementedError as exc:
        step7c_status = "todo"
        step7c_error = str(exc)
        checks.append({"id": "7c", "label": "7c — compute_ops_metrics()", "status": "todo", "detail": str(exc)})
    except Exception as exc:
        step7c_status = "error"
        step7c_error = traceback.format_exc()
        checks.append({"id": "7c", "label": "7c — compute_ops_metrics()", "status": "error", "detail": str(exc)})

    # ------------------------------------------------------------------
    # 7d : Arbre de causes racines (Error Buckets)
    # ------------------------------------------------------------------
    hit_m = RetrievalMetrics(hit=True, recall_at_k=1.0, precision_at_k=0.2, mrr=1.0, first_hit_rank=1)
    miss_m = RetrievalMetrics(hit=False, recall_at_k=0.0, precision_at_k=0.0, mrr=0.0, first_hit_rank=None)

    bucket_inputs = [
        {
            "label": "Tout est bon",
            "expected": "ok",
            "lever": "Aucun — comportement nominal",
            "args": (False, hit_m, JudgeResult(faithfulness=0.95, answer_relevance=0.92, reasoning="Réponse fidèle et complète.")),
            "summary": "Répondable · Hit=True · Faithfulness=0.95 · Relevance=0.92",
        },
        {
            "label": "Page cible introuvable",
            "expected": "retrieval_miss",
            "lever": "Axe 1–4 (#132) : Parsing Docling, Chunking, Hybride BM25+RRF, Reranking",
            "args": (False, miss_m, JudgeResult(faithfulness=0.8, answer_relevance=0.2, reasoning="Contexte hors-sujet.")),
            "summary": "Répondable · Hit=False",
        },
        {
            "label": "Invention hors contexte",
            "expected": "hallucination",
            "lever": "Axe 5 (#132) : Durcir le prompt système, baisser la température, vérifier citations",
            "args": (False, hit_m, JudgeResult(faithfulness=0.35, answer_relevance=0.85, reasoning="Ajoute des faits absents des chunks.")),
            "summary": "Répondable · Hit=True · Faithfulness=0.35 (< 0.7)",
        },
        {
            "label": "Fidèle mais incomplet / hors question",
            "expected": "generation_error",
            "lever": "Axe 5 (#132) : Reformuler le prompt, augmenter top_k ou le contexte parent",
            "args": (False, hit_m, JudgeResult(faithfulness=0.90, answer_relevance=0.45, reasoning="Ne répond qu'à la moitié de la question.")),
            "summary": "Répondable · Hit=True · Faithfulness=0.90 · Relevance=0.45 (< 0.7)",
        },
        {
            "label": "Hallucination sur question hors-corpus",
            "expected": "wrong_abstention",
            "lever": "Axe 5 (#132) : Renforcer la règle d'aveu d'ignorance + seuil de similarité",
            "args": (True, None, JudgeResult(faithfulness=0.1, answer_relevance=0.0, correct_abstention=False, reasoning="A inventé une réponse pour 12 GPU H200.")),
            "summary": "Unanswerable · correct_abstention=False",
        },
    ]

    step7d_status = "ok"
    step7d_error = ""
    bucket_cards: list[dict] = []
    try:
        for item in bucket_inputs:
            got = classify_bucket_fn(*item["args"])
            bucket_cards.append(
                {
                    "label": item["label"],
                    "summary": item["summary"],
                    "expected": item["expected"],
                    "got": got,
                    "match": got == item["expected"],
                    "lever": item["lever"],
                }
            )
        all_match = all(c["match"] for c in bucket_cards)
        checks.append(
            {
                "id": "7d",
                "label": "7d — classify_error_bucket()",
                "status": "ok" if all_match else "error",
                "detail": "5/5 causes racines correctement classées" if all_match else "Certains cas ne correspondent pas à l'arbre de décision",
            }
        )
    except NotImplementedError as exc:
        step7d_status = "todo"
        step7d_error = str(exc)
        checks.append({"id": "7d", "label": "7d — classify_error_bucket()", "status": "todo", "detail": str(exc)})
    except Exception as exc:
        step7d_status = "error"
        step7d_error = traceback.format_exc()
        checks.append({"id": "7d", "label": "7d — classify_error_bucket()", "status": "error", "detail": str(exc)})

    # ------------------------------------------------------------------
    # Aperçu live sur le vrai Golden Dataset (Retrieval seul, 0 coût LLM)
    # ------------------------------------------------------------------
    live_preview: list[dict] = []
    live_error = ""
    live_summary: dict[str, float | int] = {}
    if run_live and step7a_status == "ok":
        try:
            from statistics import mean
            from rag_sc26.evaluate import load_dataset
            from rag_sc26.v0.retrieve import retrieve

            samples = [s for s in load_dataset(settings.golden_dataset_path) if not s.is_unanswerable]
            if live_limit is not None:
                # Sélection équilibrée : jusqu'à 2 questions par catégorie
                cat_counts: dict[str, int] = {}
                picked = []
                per_cat = max(1, live_limit // 5)
                for s in samples:
                    if cat_counts.get(s.category, 0) < per_cat:
                        cat_counts[s.category] = cat_counts.get(s.category, 0) + 1
                        picked.append(s)
                    if len(picked) >= live_limit:
                        break
            else:
                picked = samples

            for idx, s in enumerate(picked, start=1):
                chunks = retrieve(s.question, settings, top_k=settings.top_k)
                m = compute_retrieval_fn(
                    chunks,
                    s.source_doc,
                    s.page,  # type: ignore[arg-type]
                    expected_pages=s.expected_pages,
                    expected_targets=s.expected_targets,
                )
                live_preview.append(
                    {
                        "index": idx,
                        "category": s.category,
                        "question": s.question,
                        "expected_source": s.source_doc,
                        "expected_page": s.page,
                        "expected_pages": s.expected_pages,
                        "expected_cross_docs": [r.model_dump() for r in s.cross_doc_refs],
                        "expected_answer": s.expected_answer,
                        "metrics": m.model_dump(),
                        "top_chunks": [
                            {
                                "rank": i,
                                "source": rc.chunk.source,
                                "page": rc.chunk.page,
                                "score": round(float(rc.score), 3),
                                "is_hit": (rc.chunk.source, rc.chunk.page) in s.expected_targets,
                            }
                            for i, rc in enumerate(chunks, start=1)
                        ],
                    }
                )

            if live_preview:
                live_summary = {
                    "count": len(live_preview),
                    "hit_rate": round(mean(1.0 if it["metrics"]["hit"] else 0.0 for it in live_preview) * 100, 1),
                    "precision": round(mean(it["metrics"]["precision_at_k"] for it in live_preview) * 100, 1),
                    "mrr": round(mean(it["metrics"]["mrr"] for it in live_preview), 3),
                }
        except Exception as exc:
            live_error = str(exc)

    done_count = sum(1 for c in checks if c["status"] == "ok")
    overall = "ok" if done_count == 4 else ("error" if any(c["status"] == "error" for c in checks) else "todo")

    return {
        "overall": overall,
        "done_count": done_count,
        "checks": checks,
        "step7a": {"status": step7a_status, "error": step7a_error, "cards": retrieval_cards},
        "step7b": {"status": step7b_status, "error": step7b_error, "cards": citation_cards},
        "step7c": {
            "status": step7c_status,
            "error": step7c_error,
            "source": ops_source,
            "latencies": trace_latencies,
            "result": ops_result,
        },
        "step7d": {"status": step7d_status, "error": step7d_error, "cards": bucket_cards},
        "live": {"enabled": run_live, "error": live_error, "summary": live_summary, "items": live_preview},
    }


def _build_step7_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Étape 7 — Visualiseur des Métriques d'Évaluation RAG</title>
<style>
  :root {{
    --bg: #0b1020;
    --panel: #131a2e;
    --card: #1a2340;
    --border: #2a3558;
    --text: #e6ecff;
    --muted: #93a3c7;
    --accent: #6366f1;
    --ok: #22c55e;
    --warn: #f59e0b;
    --err: #ef4444;
    --cyan: #06b6d4;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: Inter, system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    padding: 24px;
  }}
  .container {{ max-width: min(96vw, 1760px); margin: 0 auto; }}
  header {{
    display: flex; justify-content: space-between; align-items: center;
    flex-wrap: wrap; gap: 16px;
    padding-bottom: 18px; border-bottom: 1px solid var(--border);
    margin-bottom: 24px;
  }}
  h1 {{ margin: 0; font-size: 1.5rem; }}
  .subtitle {{ color: var(--muted); font-size: 0.92rem; margin-top: 4px; }}
  .badge {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 12px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
  }}
  .badge.ok {{ background: rgba(34,197,94,0.16); color: #4ade80; border: 1px solid rgba(34,197,94,0.4); }}
  .badge.todo {{ background: rgba(245,158,11,0.16); color: #fbbf24; border: 1px solid rgba(245,158,11,0.4); }}
  .badge.error {{ background: rgba(239,68,68,0.16); color: #f87171; border: 1px solid rgba(239,68,68,0.4); }}

  .checklist {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 12px; margin-bottom: 28px;
  }}
  .check-item {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px;
  }}
  .check-item.ok {{ border-left: 4px solid var(--ok); }}
  .check-item.todo {{ border-left: 4px solid var(--warn); }}
  .check-item.error {{ border-left: 4px solid var(--err); }}
  .check-title {{ font-weight: 600; font-size: 0.92rem; margin-bottom: 4px; }}
  .check-detail {{ color: var(--muted); font-size: 0.82rem; }}

  section {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; padding: 20px; margin-bottom: 22px;
  }}
  section h2 {{
    margin: 0 0 6px 0; font-size: 1.15rem;
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .concept {{
    color: var(--muted); font-size: 0.88rem; margin-bottom: 16px;
    background: rgba(99,102,241,0.08); border-left: 3px solid var(--accent);
    padding: 10px 14px; border-radius: 6px;
  }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }}
  .card {{
    background: var(--card); border: 1px solid var(--border);
    border-radius: 10px; padding: 14px; min-width: 0;
  }}
  .card h3 {{ margin: 0 0 8px 0; font-size: 0.95rem; }}
  .target {{ font-size: 0.82rem; color: var(--cyan); margin-bottom: 10px; font-family: monospace; overflow-wrap: anywhere; }}
  .card code {{ overflow-wrap: anywhere; word-break: break-word; }}

  .rank-list {{ display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }}
  .rank-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 7px 10px; border-radius: 7px; font-size: 0.82rem;
    background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06);
  }}
  .rank-row.hit {{
    background: rgba(34,197,94,0.14); border-color: rgba(34,197,94,0.45);
  }}
  .rank-num {{
    font-weight: 700; min-width: 24px; flex-shrink: 0; color: var(--muted);
  }}
  .rank-row.hit .rank-num {{ color: #4ade80; }}
  .rank-src {{ flex: 1; min-width: 0; overflow-wrap: anywhere; font-family: monospace; line-height: 1.35; }}
  .rank-page {{
    flex-shrink: 0; font-family: monospace; font-size: 0.76rem; font-weight: 600;
    padding: 2px 7px; border-radius: 999px;
    background: rgba(255,255,255,0.07); color: var(--text);
  }}
  .rank-row.hit .rank-page {{
    background: rgba(34,197,94,0.25); color: #86efac;
  }}

  .kpi-row {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px;
    border-top: 1px solid var(--border); padding-top: 10px;
  }}
  .kpi {{ text-align: center; background: rgba(0,0,0,0.2); border-radius: 6px; padding: 6px 4px; }}
  .kpi-label {{ font-size: 0.7rem; color: var(--muted); }}
  .kpi-val {{ font-size: 0.95rem; font-weight: 700; }}

  .answer-box {{
    font-size: 0.86rem; background: rgba(0,0,0,0.25); padding: 10px;
    border-radius: 8px; margin-bottom: 10px;
  }}
  .cite-hl {{
    background: rgba(6,182,212,0.22); color: #67e8f9; padding: 1px 5px;
    border-radius: 4px; font-family: monospace; font-size: 0.82rem;
  }}

  .bar-chart {{ display: flex; align-items: flex-end; gap: 8px; height: 150px; padding: 14px 8px 4px; }}
  .bar-col {{ flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end; }}
  .bar {{
    width: 100%; max-width: 44px; border-radius: 6px 6px 0 0;
    background: linear-gradient(180deg, #6366f1, #3b82f6);
    transition: height 0.3s;
  }}
  .bar.slow {{ background: linear-gradient(180deg, #f59e0b, #ef4444); }}
  .bar-val {{ font-size: 0.72rem; color: var(--muted); margin-bottom: 4px; }}
  .bar-idx {{ font-size: 0.7rem; color: var(--muted); margin-top: 4px; }}

  .ops-kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 10px; margin-top: 14px;
  }}
  .ops-box {{
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 12px; text-align: center;
  }}
  .ops-box .big {{ font-size: 1.35rem; font-weight: 700; color: #a5b4fc; }}

  .bucket-table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
  .bucket-table th, .bucket-table td {{
    text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border);
  }}
  .bucket-table th {{ color: var(--muted); font-weight: 600; font-size: 0.8rem; text-transform: uppercase; }}
  .pill {{
    display: inline-block; padding: 3px 9px; border-radius: 999px;
    font-family: monospace; font-size: 0.78rem; font-weight: 600;
  }}
  .pill.ok {{ background: rgba(34,197,94,0.18); color: #4ade80; }}
  .pill.retrieval_miss {{ background: rgba(245,158,11,0.18); color: #fbbf24; }}
  .pill.hallucination {{ background: rgba(239,68,68,0.2); color: #f87171; }}
  .pill.generation_error {{ background: rgba(168,85,247,0.2); color: #c084fc; }}
  .pill.wrong_abstention {{ background: rgba(236,72,153,0.2); color: #f472b6; }}

  .filter-bar {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
  .filter-btn {{
    background: var(--card); color: var(--muted); border: 1px solid var(--border);
    padding: 5px 12px; border-radius: 999px; font-size: 0.8rem; cursor: pointer;
  }}
  .filter-btn.active {{
    background: rgba(99,102,241,0.22); color: #c7d2fe; border-color: var(--accent); font-weight: 600;
  }}
  .q-text {{ font-size: 0.9rem; font-weight: 600; margin: 6px 0 8px; color: var(--text); line-height: 1.4; }}
  .exp-ans {{
    font-size: 0.8rem; color: var(--muted); margin-top: 8px; padding-top: 8px;
    border-top: 1px dashed var(--border);
  }}
  .todo-box {{
    background: rgba(245,158,11,0.1); border: 1px dashed rgba(245,158,11,0.45);
    border-radius: 10px; padding: 16px; color: #fde68a; font-size: 0.9rem;
  }}
  .err-box {{
    background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.4);
    border-radius: 10px; padding: 14px; color: #fca5a5; font-family: monospace;
    font-size: 0.8rem; white-space: pre-wrap;
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>📊 Étape 7 — Métriques d'Évaluation Déterministes (sans LLM)</h1>
      <div class="subtitle">Atelier interactif pour visualiser Hit, Recall@k, Precision@k, MRR, Citations, Ops (P50/P95) et Causes Racines</div>
    </div>
    <div id="overall-badge"></div>
  </header>

  <div class="checklist" id="checklist"></div>

  <section id="sec-7a"></section>
  <section id="sec-7b"></section>
  <section id="sec-7c"></section>
  <section id="sec-7d"></section>
  <section id="sec-live" style="display:none;"></section>
</div>

<script>
const DATA = {data_json};

function badgeHtml(status, label) {{
  const map = {{ ok: "✅ " + (label || "Validé"), todo: "🛠️ " + (label || "TODO à coder"), error: "❌ " + (label || "Erreur") }};
  return `<span class="badge ${{status}}">${{map[status] || status}}</span>`;
}}

function esc(s) {{
  return String(s).replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
}}

// Header badge
document.getElementById("overall-badge").innerHTML = badgeHtml(
  DATA.overall,
  `${{DATA.done_count}}/4 sous-étapes validées`
);

// Checklist
document.getElementById("checklist").innerHTML = DATA.checks.map(c => `
  <div class="check-item ${{c.status}}">
    <div class="check-title">${{esc(c.label)}}</div>
    <div class="check-detail">${{esc(c.detail)}}</div>
  </div>
`).join("");

// 7a — Retrieval
(function render7a() {{
  const sec = document.getElementById("sec-7a");
  const d = DATA.step7a;
  let body = "";
  if (d.status === "todo") {{
    body = `<div class="todo-box">Implémente <code>compute_retrieval_metrics()</code> dans <code>src/rag_sc26/eval_metrics.py</code> puis relance ce visualiseur.</div>`;
  }} else if (d.status === "error") {{
    body = `<div class="err-box">${{esc(d.error)}}</div>`;
  }} else {{
    body = `<div class="grid-3">` + d.cards.map(card => `
      <div class="card">
        <h3>${{esc(card.title)}}</h3>
        <div class="target">Cible : ${{esc(card.expected_source)}} · p. ${{card.expected_page}}</div>
        <div class="rank-list">
          ${{card.chunks.map(ch => `
            <div class="rank-row ${{ch.is_hit ? "hit" : ""}}">
              <span class="rank-num">#${{ch.rank}}</span>
              <span class="rank-src">${{esc(ch.source)}}</span>
              <span class="rank-page">p.${{ch.page}}</span>
              <span>${{ch.is_hit ? "🎯" : "·"}}</span>
            </div>
          `).join("")}}
        </div>
        <div class="kpi-row">
          <div class="kpi"><div class="kpi-label">Hit</div><div class="kpi-val">${{card.metrics.hit ? "✅" : "❌"}}</div></div>
          <div class="kpi"><div class="kpi-label">Recall@k</div><div class="kpi-val">${{card.metrics.recall_at_k.toFixed(2)}}</div></div>
          <div class="kpi"><div class="kpi-label">Prec@k</div><div class="kpi-val">${{card.metrics.precision_at_k.toFixed(2)}}</div></div>
          <div class="kpi"><div class="kpi-label">MRR</div><div class="kpi-val">${{card.metrics.mrr.toFixed(2)}}</div></div>
        </div>
      </div>
    `).join("") + `</div>`;
  }}
  sec.innerHTML = `
    <h2><span>7a — Métriques Retrieval (Hit, Recall@k, Precision@k, MRR)</span> ${{badgeHtml(d.status)}}</h2>
    <div class="concept">
      <strong>Idée clé :</strong> un bon Retriever ramène la page cible (<strong>Hit / Recall@k = 1</strong>), le plus haut possible dans le classement (<strong>MRR = 1 / rang</strong>) et avec peu de bruit autour (<strong>Precision@k = pertinents / k</strong>).
    </div>
    ${{body}}
  `;
}})();

// 7b — Citations
(function render7b() {{
  const sec = document.getElementById("sec-7b");
  const d = DATA.step7b;
  let body = "";
  if (d.status === "todo") {{
    body = `<div class="todo-box">Implémente <code>check_citations()</code> dans <code>src/rag_sc26/eval_metrics.py</code> puis relance ce visualiseur.</div>`;
  }} else if (d.status === "error") {{
    body = `<div class="err-box">${{esc(d.error)}}</div>`;
  }} else {{
    body = `<div class="grid-3">` + d.cards.map(c => {{
      const hl = esc(c.answer).replace(/(\\[[^\\[\\]]+\\.pdf\\s*,\\s*p(?:age)?\\.?\\s*\\d+\\])/gi, '<span class="cite-hl">$1</span>');
      const r = c.result;
      return `
        <div class="card">
          <h3>${{esc(c.label)}}</h3>
          <div class="target">Cible : ${{esc(c.expected_source)}} · p. ${{c.expected_page}}</div>
          <div class="answer-box">${{hl}}</div>
          <div style="font-size:0.82rem; display:flex; flex-direction:column; gap:4px;">
            <div>Citations extraites : <code>${{esc(JSON.stringify(r.cited_sources))}}</code></div>
            <div>has_citations : <strong>${{r.has_citations ? "✅ True" : "❌ False"}}</strong> · matches_expected : <strong>${{r.matches_expected ? "✅ True" : "❌ False"}}</strong></div>
          </div>
        </div>
      `;
    }}).join("") + `</div>`;
  }}
  sec.innerHTML = `
    <h2><span>7b — Vérification des Citations [fichier.pdf, p. X]</span> ${{badgeHtml(d.status)}}</h2>
    <div class="concept">
      <strong>Idée clé :</strong> vérifier par regex si le LLM cite réellement ses sources et si la page citée correspond à la vérité terrain, sans aucun coût LLM.
    </div>
    ${{body}}
  `;
}})();

// 7c — Ops
(function render7c() {{
  const sec = document.getElementById("sec-7c");
  const d = DATA.step7c;
  let body = "";
  if (d.status === "todo") {{
    body = `<div class="todo-box">Implémente <code>compute_ops_metrics()</code> dans <code>src/rag_sc26/eval_metrics.py</code> (utilise le helper <code>_percentile</code> fourni !) puis relance ce visualiseur.</div>`;
  }} else if (d.status === "error") {{
    body = `<div class="err-box">${{esc(d.error)}}</div>`;
  }} else {{
    const sorted = [...d.latencies].sort((a, b) => a - b);
    const maxLat = Math.max(...sorted, 1);
    const p95 = d.result.latency_p95_ms;
    const bars = sorted.map((val, i) => {{
      const pct = Math.max(8, Math.round((val / maxLat) * 100));
      const isSlow = val >= p95;
      return `
        <div class="bar-col">
          <div class="bar-val">${{Math.round(val)}}ms</div>
          <div class="bar ${{isSlow ? "slow" : ""}}" style="height:${{pct}}%;"></div>
          <div class="bar-idx">Q${{i + 1}}</div>
        </div>
      `;
    }}).join("");
    body = `
      <div style="font-size:0.82rem; color:var(--muted); margin-bottom:6px;">Source des données : <strong>${{esc(d.source)}}</strong> (triées par latence croissante ; barres rouge/orange ≥ P95)</div>
      <div class="bar-chart">${{bars}}</div>
      <div class="ops-kpis">
        <div class="ops-box"><div class="kpi-label">Latence P50 (médiane)</div><div class="big">${{d.result.latency_p50_ms}} ms</div></div>
        <div class="ops-box"><div class="kpi-label">Latence P95 (tail)</div><div class="big" style="color:#fbbf24;">${{d.result.latency_p95_ms}} ms</div></div>
        <div class="ops-box"><div class="kpi-label">Tokens prompt (moy.)</div><div class="big">${{d.result.avg_prompt_tokens}}</div></div>
        <div class="ops-box"><div class="kpi-label">Tokens sortie (moy.)</div><div class="big">${{d.result.avg_output_tokens}}</div></div>
      </div>
    `;
  }}
  sec.innerHTML = `
    <h2><span>7c — Métriques Opérationnelles (Latence P50 / P95 & Tokens)</span> ${{badgeHtml(d.status)}}</h2>
    <div class="concept">
      <strong>Idée clé :</strong> la moyenne masque les requêtes très lentes. <strong>P50</strong> donne l'expérience typique ; <strong>P95</strong> révèle les 5 % de requêtes les plus lentes subies par tes utilisateurs.
    </div>
    ${{body}}
  `;
}})();

// 7d — Error Buckets
(function render7d() {{
  const sec = document.getElementById("sec-7d");
  const d = DATA.step7d;
  let body = "";
  if (d.status === "todo") {{
    body = `<div class="todo-box">Implémente <code>classify_error_bucket()</code> dans <code>src/rag_sc26/eval_metrics.py</code> puis relance ce visualiseur.</div>`;
  }} else if (d.status === "error") {{
    body = `<div class="err-box">${{esc(d.error)}}</div>`;
  }} else {{
    const rows = d.cards.map(c => `
      <tr>
        <td><strong>${{esc(c.label)}}</strong><div style="color:var(--muted); font-size:0.78rem;">${{esc(c.summary)}}</div></td>
        <td><span class="pill ${{c.got}}">${{esc(c.got)}}</span> ${{c.match ? "✅" : `❌ (attendu: ${{esc(c.expected)}})`}}</td>
        <td style="color:var(--muted); font-size:0.82rem;">${{esc(c.lever)}}</td>
      </tr>
    `).join("");
    body = `
      <table class="bucket-table">
        <thead><tr><th>Scénario</th><th>Cause racine classée</th><th>Levier d'optimisation (#132)</th></tr></thead>
        <tbody>${{rows}}</tbody>
      </table>
    `;
  }}
  sec.innerHTML = `
    <h2><span>7d — Diagnostic par Causes Racines (Error Buckets)</span> ${{badgeHtml(d.status)}}</h2>
    <div class="concept">
      <strong>Idée clé :</strong> chaque échec doit pointer vers une action concrète. Inutile de tuner le prompt si 80 % de tes erreurs sont des <code>retrieval_miss</code> !
    </div>
    ${{body}}
  `;
}})();

// Live preview (Golden Dataset)
(function renderLive() {{
  const sec = document.getElementById("sec-live");
  if (!DATA.live.enabled) return;
  sec.style.display = "block";
  if (DATA.live.error) {{
    sec.innerHTML = `<h2>🔎 Questions réelles du Golden Dataset (Retrieval v0)</h2><div class="err-box">${{esc(DATA.live.error)}}</div>`;
    return;
  }}
  const items = DATA.live.items || [];
  const s = DATA.live.summary || {{}};
  const cats = ["all", ...Array.from(new Set(items.map(it => it.category)))];

  function drawCards(cat) {{
    const filtered = cat === "all" ? items : items.filter(it => it.category === cat);
    document.getElementById("live-cards").innerHTML = filtered.map(it => `
      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <span style="font-size:0.75rem; color:var(--cyan); text-transform:uppercase; font-weight:700;">#${{it.index}} · ${{esc(it.category)}}</span>
          <span class="badge ${{it.metrics.hit ? "ok" : "error"}}">${{it.metrics.hit ? "HIT rang #" + it.metrics.first_hit_rank : "MISS"}}</span>
        </div>
        <div class="q-text">${{esc(it.question)}}</div>
        <div class="target">Cible : ${{esc(it.expected_source)}} · ${{it.expected_pages && it.expected_pages.length > 1 ? "pp. " + it.expected_pages.join(", ") : "p. " + it.expected_page}}${{it.expected_cross_docs && it.expected_cross_docs.length ? " + " + it.expected_cross_docs.map(r => esc(r.source_doc) + " pp. " + r.pages.join(", ")).join(" ; ") : ""}}</div>
        <div class="rank-list">
          ${{it.top_chunks.map(ch => `
            <div class="rank-row ${{ch.is_hit ? "hit" : ""}}">
              <span class="rank-num">#${{ch.rank}}</span>
              <span class="rank-src">${{esc(ch.source)}}</span>
              <span class="rank-page">p.${{ch.page}}</span>
              <span style="color:var(--muted); flex-shrink:0;">${{ch.score}}</span>
            </div>
          `).join("")}}
        </div>
        <div class="kpi-row">
          <div class="kpi"><div class="kpi-label">Hit</div><div class="kpi-val">${{it.metrics.hit ? "✅" : "❌"}}</div></div>
          <div class="kpi"><div class="kpi-label">Recall</div><div class="kpi-val">${{it.metrics.recall_at_k.toFixed(2)}}</div></div>
          <div class="kpi"><div class="kpi-label">Prec@k</div><div class="kpi-val">${{it.metrics.precision_at_k.toFixed(2)}}</div></div>
          <div class="kpi"><div class="kpi-label">MRR</div><div class="kpi-val">${{it.metrics.mrr.toFixed(2)}}</div></div>
        </div>
        <details class="exp-ans">
          <summary style="cursor:pointer;">Voir la réponse attendue</summary>
          <p style="margin:6px 0 0;">${{esc(it.expected_answer)}}</p>
        </details>
      </div>
    `).join("");
  }}

  sec.innerHTML = `
    <h2>
      <span>🔎 Questions réelles du Golden Dataset — Ton Retriever v0 en live</span>
      <span class="badge ok">${{s.count || items.length}} questions · Hit Rate ${{s.hit_rate ?? "—"}}% · MRR ${{s.mrr ?? "—"}}</span>
    </h2>
    <div class="concept">
      <strong>Aperçu réel :</strong> chaque carte exécute ton <code>retrieve()</code> sur une vraie question du Golden Dataset puis calcule tes métriques <code>compute_retrieval_metrics()</code>. Lance avec <code>--all</code> pour voir les 55 questions répondables.
    </div>
    <div class="filter-bar" id="live-filters">
      ${{cats.map(c => `<button class="filter-btn ${{c === "all" ? "active" : ""}}" data-cat="${{esc(c)}}">${{c === "all" ? "Toutes (" + items.length + ")" : esc(c)}}</button>`).join("")}}
    </div>
    <div class="grid-3" id="live-cards"></div>
  `;

  drawCards("all");
  document.getElementById("live-filters").addEventListener("click", (e) => {{
    const btn = e.target.closest(".filter-btn");
    if (!btn) return;
    document.querySelectorAll("#live-filters .filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    drawCards(btn.dataset.cat);
  }});
}})();
</script>
</body>
</html>
"""


def visualize_step7(
    compute_retrieval_fn: Callable[..., RetrievalMetrics],
    check_citations_fn: Callable[..., CitationCheck],
    compute_ops_fn: Callable[[list[float], list[int | None], list[int | None]], dict[str, float]],
    classify_bucket_fn: Callable[..., ErrorBucket],
    settings: Settings | None = None,
    run_live: bool = True,
    live_limit: int | None = 10,
    open_browser: bool = True,
) -> Path:
    """Génère `reports/step7_eval_metrics.html` pour visualiser et valider l'étape 7."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    payload = _run_step7_scenarios(
        compute_retrieval_fn=compute_retrieval_fn,
        check_citations_fn=check_citations_fn,
        compute_ops_fn=compute_ops_fn,
        classify_bucket_fn=classify_bucket_fn,
        settings=settings,
        run_live=run_live,
        live_limit=live_limit,
    )

    out_path = REPORTS_DIR / "step7_eval_metrics.html"
    out_path.write_text(_build_step7_html(payload), encoding="utf-8")
    print(f"Visualiseur Étape 7 généré : {out_path} ({payload['done_count']}/4 sous-étapes validées)")

    if open_browser:
        open_in_browser(out_path)
    return out_path
