"""Générateur de dashboard HTML interactif pour les rapports d'évaluation RAG SC26.

Produit un fichier HTML autonome (`reports/dashboard_<version>.html`) à partir
d'un `EvalReport` (ou d'un JSON `reports/eval_<version>.json`), compatible aussi
bien en mode `--no-judge` (Étape 7) qu'avec LLM-as-a-Judge (Étape 8).
"""

from __future__ import annotations

import argparse
import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from rag_sc26.config import Settings
from rag_sc26.eval_metrics import compute_ops_metrics
from rag_sc26.eval_models import EvalReport, QuestionEvalResult
from rag_sc26.visualize import REPORTS_DIR, open_in_browser


def _safe_mean(values: list[float]) -> float | None:
    return round(mean(values), 4) if values else None


def _compute_source_breakdown(results: list[QuestionEvalResult]) -> dict[str, dict[str, float | int | None]]:
    grouped: dict[str, list[QuestionEvalResult]] = defaultdict(list)
    for r in results:
        grouped[r.sample.source_doc].append(r)

    out: dict[str, dict[str, float | int | None]] = {}
    for source_doc, items in sorted(grouped.items()):
        ret = [r.retrieval for r in items if r.retrieval is not None]
        answerable = [r for r in items if not r.sample.is_unanswerable]
        judged = [r.judge for r in items if r.judge is not None]
        latencies = [r.trace.latency_ms for r in items]
        out[source_doc] = {
            "count": len(items),
            "answerable_count": len(answerable),
            "hit_rate": _safe_mean([1.0 if m.hit else 0.0 for m in ret]),
            "recall_at_k": _safe_mean([m.recall_at_k for m in ret]),
            "precision_at_k": _safe_mean([m.precision_at_k for m in ret]),
            "mrr": _safe_mean([m.mrr for m in ret]),
            "citation_match_rate": _safe_mean(
                [1.0 if r.citations.matches_expected else 0.0 for r in answerable]
            ),
            "faithfulness": _safe_mean([j.faithfulness for j in judged]),
            "answer_relevance": _safe_mean([j.answer_relevance for j in judged]),
            "avg_latency_ms": round(mean(latencies), 2) if latencies else 0.0,
        }
    return out


def _compute_rank_distribution(results: list[QuestionEvalResult], top_k: int) -> dict[str, int]:
    dist: dict[str, int] = {str(rank): 0 for rank in range(1, top_k + 1)}
    dist["miss"] = 0
    for r in results:
        if r.sample.is_unanswerable or r.retrieval is None:
            continue
        rank = r.retrieval.first_hit_rank
        if rank is None or rank > top_k:
            dist["miss"] += 1
        else:
            dist[str(rank)] += 1
    return dist


def _build_recommendations(
    report: EvalReport,
    rank_distribution: dict[str, int],
    by_source: dict[str, dict[str, float | int | None]],
) -> list[dict[str, str]]:
    recs: list[dict[str, str]] = []
    s = report.summary
    hit_rate = s.get("hit_rate")
    precision = s.get("precision_at_k")
    mrr = s.get("mrr")
    cit_rate = s.get("citation_match_rate")
    p95 = s.get("latency_p95_ms")

    if isinstance(precision, (int, float)):
        noise_pct = round((1.0 - precision) * 100, 1)
        if precision < 0.5:
            recs.append(
                {
                    "severity": "warn",
                    "axis": "Axe 4 — Reranking & Filtrage",
                    "title": f"{noise_pct:.1f} % de bruit dans le contexte top-{report.top_k}",
                    "detail": (
                        f"Precision@{report.top_k} = {precision * 100:.1f} %. "
                        "Un cross-encoder (top-20 -> top-5) et un chunking plus ciblé réduiront la dilution."
                    ),
                }
            )

    answerable_total = sum(rank_distribution.values())
    buried = sum(
        count for key, count in rank_distribution.items() if key not in ("1", "miss")
    )
    if answerable_total > 0 and buried > 0 and isinstance(mrr, (int, float)) and mrr < 0.85:
        recs.append(
            {
                "severity": "info",
                "axis": "Axe 4 — Reranking (MRR)",
                "title": f"{buried}/{answerable_total} hits sont classés hors rang 1 (MRR = {mrr:.3f})",
                "detail": (
                    "La bonne page est trouvée mais pas placée en tête : le reranking cross-encoder "
                    "a un gain direct potentiel sur le MRR."
                ),
            }
        )

    misses = rank_distribution.get("miss", 0)
    if misses > 0 and isinstance(hit_rate, (int, float)):
        cat_misses: list[tuple[str, float]] = []
        for cat, stats in report.by_category.items():
            hr = stats.get("hit_rate")
            if isinstance(hr, (int, float)) and hr < 1.0:
                cat_misses.append((cat, hr))
        cat_misses.sort(key=lambda x: x[1])
        weakest = ", ".join(f"{c} ({hr * 100:.0f} %)" for c, hr in cat_misses[:3])
        recs.append(
            {
                "severity": "err",
                "axis": "Axes 1–3 — Parsing, Chunking & Hybride BM25+RRF",
                "title": f"{misses} retrieval_miss détectés (Hit Rate = {hit_rate * 100:.1f} %)",
                "detail": (
                    f"Catégories impactées : {weakest or 'n/a'}. "
                    "Vérifie les tableaux (Docling) et les termes exacts (BM25 + RRF)."
                ),
            }
        )

    if isinstance(hit_rate, (int, float)) and isinstance(cit_rate, (int, float)):
        gap = (hit_rate - cit_rate) * 100
        if gap > 5.0:
            recs.append(
                {
                    "severity": "warn",
                    "axis": "Axe 5 — Prompt & Format de citation",
                    "title": f"Écart Hit Rate vs Citations de {gap:.1f} pts",
                    "detail": (
                        f"Hit Rate = {hit_rate * 100:.1f} % mais Exactitude citations = {cit_rate * 100:.1f} %. "
                        "Renforcer le format strict [fichier.pdf, p. X] dans SYSTEM_PROMPT."
                    ),
                }
            )

    if by_source:
        weak_src = [
            (src, st.get("hit_rate"))
            for src, st in by_source.items()
            if isinstance(st.get("hit_rate"), (int, float))
        ]
        weak_src.sort(key=lambda x: float(x[1] or 0.0))
        if weak_src and float(weak_src[0][1] or 0.0) < 0.9:
            src_name, src_hr = weak_src[0]
            recs.append(
                {
                    "severity": "warn",
                    "axis": "Analyse par document",
                    "title": f"Document le plus fragile : {src_name} ({float(src_hr) * 100:.1f} % Hit)",
                    "detail": "Inspecter le parsing PyMuPDF et le découpage des pages de ce PDF.",
                }
            )

    if isinstance(p95, (int, float)) and p95 > 10000:
        recs.append(
            {
                "severity": "info",
                "axis": "Performance Ops",
                "title": f"Latence P95 élevée ({p95 / 1000:.2f} s)",
                "detail": "Surveiller le volume de contexte et la verbosité en sortie lors des itérations.",
            }
        )

    has_judge = any(r.judge is not None for r in report.results)
    if has_judge:
        buckets = Counter(r.error_bucket for r in report.results)
        faith = s.get("faithfulness")
        rel = s.get("answer_relevance")
        abst = s.get("abstention_accuracy")
        hallu_cnt = buckets.get("hallucination", 0)
        gen_err_cnt = buckets.get("generation_error", 0)
        wrong_abst_cnt = buckets.get("wrong_abstention", 0)

        if hallu_cnt > 0 or (isinstance(faith, (int, float)) and faith < 0.85):
            recs.append(
                {
                    "severity": "err" if hallu_cnt > 0 else "warn",
                    "axis": "Axe 5 — Fidélité & Anti-hallucination",
                    "title": f"{hallu_cnt} hallucination(s) · Faithfulness = {float(faith or 0.0) * 100:.1f} %",
                    "detail": (
                        "Des faits dépassent le contexte fourni. Durcir SYSTEM_PROMPT, baisser la température "
                        "ou améliorer la précision du top-k pour limiter la distraction."
                    ),
                }
            )
        if gen_err_cnt > 0 or (isinstance(rel, (int, float)) and rel < 0.85):
            recs.append(
                {
                    "severity": "warn",
                    "axis": "Axe 5 — Complétude & Génération",
                    "title": f"{gen_err_cnt} generation_error · Answer Relevance = {float(rel or 0.0) * 100:.1f} %",
                    "detail": (
                        "La bonne page était trouvée mais la réponse reste incomplète ou imprécise. "
                        "Inspecter les chunks tronqués (Axe 2) et les consignes de synthèse."
                    ),
                }
            )
        if wrong_abst_cnt > 0 or (isinstance(abst, (int, float)) and abst < 1.0):
            recs.append(
                {
                    "severity": "err",
                    "axis": "Axe 5 — Abstention hors-corpus",
                    "title": f"{wrong_abst_cnt} wrong_abstention · Abstention = {float(abst or 0.0) * 100:.1f} %",
                    "detail": (
                        "Le chatbot a inventé une réponse sur une question unanswerable. "
                        "Renforcer la consigne d'aveu d'ignorance et ajouter un seuil de similarité."
                    ),
                }
            )
    else:
        recs.append(
            {
                "severity": "info",
                "axis": "Étape 8 — LLM-as-a-Judge en attente",
                "title": "Évaluation exécutée en mode --no-judge",
                "detail": (
                    "Implémente judge_answer() dans src/rag_sc26/eval_judge.py puis relance "
                    "`uv run python -m rag_sc26.cli eval --version v0` pour mesurer Faithfulness, "
                    "Answer Relevance et l'abstention sur les questions unanswerable."
                ),
            }
        )

    return recs


def build_dashboard_payload(report: EvalReport) -> dict:
    """Construit la structure JSON complète consommée par le dashboard HTML."""
    has_judge = any(r.judge is not None for r in report.results)
    answerable_count = sum(1 for r in report.results if not r.sample.is_unanswerable)
    unanswerable_count = report.total_questions - answerable_count
    rank_distribution = _compute_rank_distribution(report.results, report.top_k)
    by_source = _compute_source_breakdown(report.results)

    ops_all = compute_ops_metrics(
        latencies_ms=[r.trace.latency_ms for r in report.results],
        prompt_tokens=[r.trace.prompt_tokens for r in report.results],
        output_tokens=[r.trace.output_tokens for r in report.results],
    )

    items: list[dict] = []
    for r in report.results:
        targets_sorted = sorted(list(r.sample.expected_targets))
        items.append(
            {
                "index": r.index,
                "category": r.sample.category,
                "is_unanswerable": r.sample.is_unanswerable,
                "question": r.sample.question,
                "expected_answer": r.sample.expected_answer,
                "expected_quote": r.sample.expected_quote,
                "source_doc": r.sample.source_doc,
                "expected_pages": r.sample.expected_pages,
                "expected_targets": [[src, pg] for src, pg in targets_sorted],
                "answer": r.trace.answer,
                "latency_ms": round(float(r.trace.latency_ms), 1),
                "prompt_tokens": r.trace.prompt_tokens,
                "output_tokens": r.trace.output_tokens,
                "retrieval": r.retrieval.model_dump() if r.retrieval is not None else None,
                "citations": r.citations.model_dump(),
                "judge": r.judge.model_dump() if r.judge is not None else None,
                "error_bucket": r.error_bucket,
                "chunks": [
                    {
                        "rank": idx,
                        "source": rc.chunk.source,
                        "page": rc.chunk.page,
                        "chunk_index": rc.chunk.chunk_index,
                        "score": round(float(rc.score), 4),
                        "is_hit": (rc.chunk.source, rc.chunk.page) in r.sample.expected_targets,
                        "text": rc.chunk.text,
                    }
                    for idx, rc in enumerate(r.trace.retrieved_chunks, start=1)
                ],
            }
        )

    recommendations = _build_recommendations(report, rank_distribution, by_source)

    return {
        "version": report.version,
        "top_k": report.top_k,
        "total_questions": report.total_questions,
        "answerable_count": answerable_count,
        "unanswerable_count": unanswerable_count,
        "has_judge": has_judge,
        "summary": report.summary,
        "ops": {k: round(float(v), 2) for k, v in ops_all.items()},
        "by_category": report.by_category,
        "by_source": by_source,
        "error_breakdown": dict(Counter(r.error_bucket for r in report.results)),
        "rank_distribution": rank_distribution,
        "recommendations": recommendations,
        "items": items,
    }


def _safe_json_for_html(payload: dict) -> str:
    """Sérialise le JSON en neutralisant les séquences dangereuses dans une balise HTML."""
    raw = json.dumps(payload, ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_dashboard_html(report: EvalReport) -> str:
    """Génère le HTML autonome du dashboard d'évaluation."""
    payload = build_dashboard_payload(report)
    safe_json = _safe_json_for_html(payload)
    # TODO(security): Ce fichier est un artefact local autonome ouvert en file:// sans serveur HTTP ;
    # les styles et le script sont inline pour fonctionner hors-ligne sans CDN, et tout le DOM est
    # construit via createElement / textContent / createElementNS à partir d'un JSON échappé.
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Dashboard Évaluation RAG SC26 — {html.escape(report.version)}</title>
<style>
  :root {{
    --bg: #0b1020;
    --panel: #131a2e;
    --card: #1a2340;
    --card-2: #151d36;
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
    font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    padding: 24px;
  }}
  .container {{ max-width: min(96vw, 1720px); margin: 0 auto; }}
  header {{
    display: flex; justify-content: space-between; align-items: flex-start;
    flex-wrap: wrap; gap: 16px;
    padding-bottom: 18px; border-bottom: 1px solid var(--border);
    margin-bottom: 22px;
  }}
  h1 {{ margin: 0; font-size: 1.55rem; letter-spacing: -0.01em; }}
  h2 {{ margin: 0 0 12px 0; font-size: 1.12rem; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }}
  h3 {{ margin: 0 0 8px 0; font-size: 0.96rem; color: var(--text); }}
  .subtitle {{ color: var(--muted); font-size: 0.9rem; margin-top: 4px; }}
  .badges-row {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .badge {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 11px; border-radius: 999px; font-size: 0.78rem; font-weight: 600;
    border: 1px solid var(--border); background: var(--card); color: var(--text);
  }}
  .badge.ok {{ background: rgba(34,197,94,0.14); color: #4ade80; border-color: rgba(34,197,94,0.38); }}
  .badge.warn {{ background: rgba(245,158,11,0.14); color: #fbbf24; border-color: rgba(245,158,11,0.38); }}
  .badge.err {{ background: rgba(239,68,68,0.14); color: #f87171; border-color: rgba(239,68,68,0.38); }}
  .badge.info {{ background: rgba(99,102,241,0.16); color: #a5b4fc; border-color: rgba(99,102,241,0.4); }}
  .badge.cyan {{ background: rgba(6,182,212,0.14); color: #22d3ee; border-color: rgba(6,182,212,0.38); }}
  .badge.muted {{ background: rgba(147,163,199,0.12); color: var(--muted); border-color: var(--border); }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 12px;
    margin-bottom: 22px;
  }}
  .kpi-card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
  }}
  .kpi-label {{ font-size: 0.78rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi-value {{ font-size: 1.55rem; font-weight: 700; margin-top: 4px; }}
  .kpi-sub {{ font-size: 0.8rem; color: var(--muted); margin-top: 3px; }}

  .grid-2 {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(460px, 1fr));
    gap: 16px;
    margin-bottom: 20px;
  }}
  .panel {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px;
    margin-bottom: 20px;
  }}
  .grid-2 .panel {{ margin-bottom: 0; }}

  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.86rem;
    margin-top: 10px;
  }}
  th, td {{
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
    text-align: left;
    vertical-align: middle;
  }}
  th {{ color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.03em; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr:hover td {{ background: rgba(255,255,255,0.02); }}

  .rec-list {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; }}
  .rec-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-left: 4px solid var(--accent);
    border-radius: 10px;
    padding: 12px 14px;
  }}
  .rec-card.err {{ border-left-color: var(--err); }}
  .rec-card.warn {{ border-left-color: var(--warn); }}
  .rec-card.info {{ border-left-color: var(--cyan); }}
  .rec-axis {{ font-size: 0.74rem; color: var(--muted); font-weight: 600; text-transform: uppercase; }}
  .rec-title {{ font-weight: 700; font-size: 0.92rem; margin: 4px 0; }}
  .rec-detail {{ font-size: 0.84rem; color: var(--muted); }}

  .svg-wrap {{ width: 100%; overflow-x: auto; }}
  svg.chart {{ width: 100%; height: auto; display: block; }}

  .controls {{
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
    margin-bottom: 14px;
    padding: 12px;
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 10px;
  }}
  .controls select, .controls input {{
    background: var(--bg);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 0.85rem;
  }}
  .controls input[type="search"] {{ min-width: 240px; flex: 1; }}
  .filter-pills {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }}
  .pill-btn {{
    background: var(--card);
    color: var(--muted);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 0.8rem;
    cursor: pointer;
    font-weight: 600;
  }}
  .pill-btn.active {{
    background: rgba(99,102,241,0.22);
    color: #c7d2fe;
    border-color: var(--accent);
  }}

  details.q-item {{
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 10px;
    margin-bottom: 10px;
    overflow: hidden;
  }}
  details.q-item[open] {{ border-color: var(--accent); }}
  summary.q-summary {{
    list-style: none;
    cursor: pointer;
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  summary.q-summary::-webkit-details-marker {{ display: none; }}
  .q-top {{
    display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap;
  }}
  .q-title {{ font-weight: 600; font-size: 0.93rem; flex: 1; min-width: 240px; }}
  .q-meta {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
  .q-body {{
    padding: 14px;
    border-top: 1px solid var(--border);
    background: var(--panel);
    display: grid;
    gap: 14px;
  }}
  .compare-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
    gap: 12px;
  }}
  .box {{
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px;
    font-size: 0.86rem;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  .box-title {{ font-size: 0.76rem; color: var(--muted); font-weight: 700; text-transform: uppercase; margin-bottom: 6px; }}
  .chunk-row {{
    border: 1px solid var(--border);
    background: var(--card-2);
    border-radius: 8px;
    padding: 10px 12px;
    margin-bottom: 8px;
  }}
  .chunk-row.hit {{
    border-color: rgba(34,197,94,0.55);
    background: rgba(34,197,94,0.07);
  }}
  .chunk-head {{
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
    font-size: 0.82rem; font-weight: 600; margin-bottom: 6px;
  }}
  .chunk-text {{
    font-size: 0.8rem; color: var(--muted); white-space: pre-wrap; word-break: break-word;
    max-height: 150px; overflow-y: auto;
  }}
  .muted-note {{ color: var(--muted); font-size: 0.83rem; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 0.8rem; color: var(--muted); margin-top: 8px; }}
  .legend-item {{ display: inline-flex; align-items: center; gap: 6px; }}
  .swatch {{ width: 11px; height: 11px; border-radius: 3px; display: inline-block; }}
</style>
</head>
<body>
<div class="container" id="app"></div>
<script type="application/json" id="eval-data">{safe_json}</script>
<script>
(function () {{
  "use strict";
  const SVG_NS = "http://www.w3.org/2000/svg";
  const data = JSON.parse(document.getElementById("eval-data").textContent);
  const app = document.getElementById("app");

  function el(tag, attrs, text) {{
    const node = document.createElement(tag);
    if (attrs) {{
      for (const [k, v] of Object.entries(attrs)) {{
        if (v !== null && v !== undefined) {{
          node.setAttribute(k, String(v));
        }}
      }}
    }}
    if (text !== undefined && text !== null) {{
      node.textContent = String(text);
    }}
    return node;
  }}

  function svgEl(tag, attrs, text) {{
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {{
      for (const [k, v] of Object.entries(attrs)) {{
        if (v !== null && v !== undefined) {{
          node.setAttribute(k, String(v));
        }}
      }}
    }}
    if (text !== undefined && text !== null) {{
      node.textContent = String(text);
    }}
    return node;
  }}

  function fmtPct(v) {{
    if (v === null || v === undefined) return "—";
    return (v * 100).toFixed(1) + " %";
  }}

  function fmtNum(v, digits) {{
    if (v === null || v === undefined) return "—";
    return Number(v).toFixed(digits === undefined ? 3 : digits);
  }}

  function badge(text, cls) {{
    return el("span", {{ class: "badge " + (cls || "") }}, text);
  }}

  function statusClass(val, good, warn) {{
    if (val === null || val === undefined) return "muted";
    if (val >= good) return "ok";
    if (val >= warn) return "warn";
    return "err";
  }}

  // 1. Header
  const header = el("header");
  const titleBlock = el("div");
  titleBlock.appendChild(el("h1", null, "Dashboard d'évaluation RAG SC26 — " + data.version));
  titleBlock.appendChild(
    el(
      "div",
      {{ class: "subtitle" }},
      data.total_questions +
        " questions évaluées (" +
        data.answerable_count +
        " répondables · " +
        data.unanswerable_count +
        " unanswerable) · top_k = " +
        data.top_k
    )
  );
  header.appendChild(titleBlock);

  const hBadges = el("div", {{ class: "badges-row" }});
  hBadges.appendChild(
    badge(
      data.has_judge ? "Mode complet : Retrieval + Citations + LLM-as-a-Judge" : "Mode --no-judge : Étape 7 (Retrieval + Citations + Ops)",
      data.has_judge ? "ok" : "warn"
    )
  );
  hBadges.appendChild(badge("Version : " + data.version, "info"));
  header.appendChild(hBadges);
  app.appendChild(header);

  // 2. KPI Cards
  const s = data.summary || {{}};
  const ops = data.ops || {{}};
  const kpiGrid = el("section", {{ class: "kpi-grid" }});

  function addKpi(label, value, sub, cls) {{
    const card = el("div", {{ class: "kpi-card" }});
    card.appendChild(el("div", {{ class: "kpi-label" }}, label));
    const valEl = el("div", {{ class: "kpi-value" }}, value);
    if (cls === "ok") valEl.style.color = "#4ade80";
    else if (cls === "warn") valEl.style.color = "#fbbf24";
    else if (cls === "err") valEl.style.color = "#f87171";
    else if (cls === "cyan") valEl.style.color = "#22d3ee";
    card.appendChild(valEl);
    if (sub) card.appendChild(el("div", {{ class: "kpi-sub" }}, sub));
    kpiGrid.appendChild(card);
  }}

  const precVal = s.precision_at_k;
  const noiseSub = precVal !== null && precVal !== undefined
    ? "Bruit contexte : " + ((1 - precVal) * 100).toFixed(1) + " %"
    : "Sur questions répondables";

  addKpi("Hit Rate@" + data.top_k, fmtPct(s.hit_rate), "Bonne page présente dans le top-" + data.top_k, statusClass(s.hit_rate, 0.9, 0.75));
  addKpi("Recall@" + data.top_k, fmtPct(s.recall_at_k), "Couverture des pages/sources cibles", statusClass(s.recall_at_k, 0.85, 0.7));
  addKpi("Precision@" + data.top_k, fmtPct(precVal), noiseSub, statusClass(precVal, 0.5, 0.3));
  addKpi("MRR", fmtNum(s.mrr, 3), "1.0 = bonne page toujours au rang 1", statusClass(s.mrr, 0.8, 0.6));
  addKpi("Citations exactes", fmtPct(s.citation_match_rate), "Format [fichier.pdf, p. X] juste", statusClass(s.citation_match_rate, 0.85, 0.65));
  addKpi(
    "Latence P50 / P95",
    fmtNum((ops.latency_p50_ms || 0) / 1000, 2) + " s",
    "P95 : " + fmtNum((ops.latency_p95_ms || 0) / 1000, 2) + " s",
    "cyan"
  );
  addKpi(
    "Tokens moyens",
    Math.round(ops.avg_prompt_tokens || 0) + " in",
    Math.round(ops.avg_output_tokens || 0) + " out / question",
    "cyan"
  );
  if (data.has_judge) {{
    addKpi("Faithfulness", fmtPct(s.faithfulness), "Fidélité stricte aux chunks", statusClass(s.faithfulness, 0.85, 0.7));
    addKpi("Answer Relevance", fmtPct(s.answer_relevance), "Pertinence vs réponse attendue", statusClass(s.answer_relevance, 0.85, 0.7));
    addKpi("Abstention", fmtPct(s.abstention_accuracy), "Sur questions unanswerable", statusClass(s.abstention_accuracy, 0.85, 0.65));
  }} else {{
    addKpi("LLM-as-a-Judge", "En attente", "Étape 8 à coder dans eval_judge.py", "muted");
  }}
  app.appendChild(kpiGrid);

  // 3. Row 1: Category chart + Rank distribution
  const row1 = el("div", {{ class: "grid-2" }});

  // Panel A: By Category
  const catPanel = el("section", {{ class: "panel" }});
  catPanel.appendChild(el("h2", null, "Performance par catégorie"));
  const catEntries = Object.entries(data.by_category || {{}}).sort((a, b) => a[0].localeCompare(b[0]));
  const answerableCats = catEntries.filter(([, st]) => st.hit_rate !== null && st.hit_rate !== undefined);

  if (answerableCats.length > 0) {{
    const svgW = 680;
    const rowH = 44;
    const svgH = 26 + answerableCats.length * rowH;
    const svg = svgEl("svg", {{ class: "chart", viewBox: "0 0 " + svgW + " " + svgH }});
    const labelW = 135;
    const barMaxW = 470;

    answerableCats.forEach(([cat, st], i) => {{
      const y0 = 10 + i * rowH;
      svg.appendChild(svgEl("text", {{ x: 4, y: y0 + 18, fill: "#e6ecff", "font-size": 12, "font-weight": 600 }}, cat + " (" + st.count + ")"));
      const metrics = [
        {{ val: st.hit_rate || 0, color: "#22c55e", dy: 2 }},
        {{ val: st.mrr || 0, color: "#6366f1", dy: 12 }},
        {{ val: st.citation_match_rate || 0, color: "#06b6d4", dy: 22 }},
      ];
      metrics.forEach((m) => {{
        svg.appendChild(svgEl("rect", {{ x: labelW, y: y0 + m.dy, width: barMaxW, height: 7, rx: 3, fill: "#1e294a" }}));
        svg.appendChild(svgEl("rect", {{ x: labelW, y: y0 + m.dy, width: Math.max(2, Math.round(barMaxW * m.val)), height: 7, rx: 3, fill: m.color }}));
      }});
      const summaryTxt = Math.round((st.hit_rate || 0) * 100) + "% · " + Number(st.mrr || 0).toFixed(2) + " · " + Math.round((st.citation_match_rate || 0) * 100) + "%";
      svg.appendChild(svgEl("text", {{ x: labelW + barMaxW + 8, y: y0 + 18, fill: "#93a3c7", "font-size": 11 }}, summaryTxt));
    }});
    const wrap = el("div", {{ class: "svg-wrap" }});
    wrap.appendChild(svg);
    catPanel.appendChild(wrap);

    const leg = el("div", {{ class: "legend" }});
    [
      ["Hit Rate", "#22c55e"],
      ["MRR", "#6366f1"],
      ["Citations exactes", "#06b6d4"],
    ].forEach(([lbl, col]) => {{
      const item = el("span", {{ class: "legend-item" }});
      const sw = el("span", {{ class: "swatch" }});
      sw.style.background = col;
      item.appendChild(sw);
      item.appendChild(document.createTextNode(lbl));
      leg.appendChild(item);
    }});
    catPanel.appendChild(leg);
  }}

  const catTable = el("table");
  const catThead = el("thead");
  const catHr = el("tr");
  const catHeaders = ["Catégorie", "N", "Hit Rate", "Recall", "Precision", "MRR", "Citations"];
  if (data.has_judge) {{
    catHeaders.push("Faithfulness", "Relevance", "Abstention");
  }}
  catHeaders.forEach((h, idx) => {{
    catHr.appendChild(el("th", {{ class: idx > 0 ? "num" : "" }}, h));
  }});
  catThead.appendChild(catHr);
  catTable.appendChild(catThead);
  const catTbody = el("tbody");
  catEntries.forEach(([cat, st]) => {{
    const tr = el("tr");
    tr.appendChild(el("td", null, cat));
    tr.appendChild(el("td", {{ class: "num" }}, st.count));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.hit_rate)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.recall_at_k)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.precision_at_k)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtNum(st.mrr, 3)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.citation_match_rate)));
    if (data.has_judge) {{
      tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.faithfulness)));
      tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.answer_relevance)));
      tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.abstention_accuracy)));
    }}
    catTbody.appendChild(tr);
  }});
  catTable.appendChild(catTbody);
  catPanel.appendChild(catTable);
  row1.appendChild(catPanel);

  // Panel B: Rank Distribution + Error Breakdown
  const rankPanel = el("section", {{ class: "panel" }});
  rankPanel.appendChild(el("h2", null, "Distribution du rang du 1er Hit (potentiel Reranking)"));
  const rankDist = data.rank_distribution || {{}};
  const rankKeys = Object.keys(rankDist);
  const maxRankCount = Math.max(1, ...Object.values(rankDist));

  const rSvgW = 560;
  const rSvgH = 190;
  const rSvg = svgEl("svg", {{ class: "chart", viewBox: "0 0 " + rSvgW + " " + rSvgH }});
  const colW = Math.floor((rSvgW - 40) / Math.max(1, rankKeys.length));
  rankKeys.forEach((k, idx) => {{
    const cnt = rankDist[k] || 0;
    const barH = Math.round((cnt / maxRankCount) * 120);
    const x = 24 + idx * colW + 8;
    const bw = Math.max(24, colW - 20);
    const y = 142 - barH;
    const color = k === "1" ? "#22c55e" : (k === "miss" ? "#ef4444" : "#f59e0b");
    rSvg.appendChild(svgEl("rect", {{ x: x, y: y, width: bw, height: Math.max(2, barH), rx: 5, fill: color }}));
    rSvg.appendChild(svgEl("text", {{ x: x + bw / 2, y: y - 6, "text-anchor": "middle", fill: "#e6ecff", "font-size": 12, "font-weight": 700 }}, String(cnt)));
    const lbl = k === "miss" ? "Miss" : "Rang " + k;
    rSvg.appendChild(svgEl("text", {{ x: x + bw / 2, y: 164, "text-anchor": "middle", fill: "#93a3c7", "font-size": 11 }}, lbl));
  }});
  const rWrap = el("div", {{ class: "svg-wrap" }});
  rWrap.appendChild(rSvg);
  rankPanel.appendChild(rWrap);

  rankPanel.appendChild(el("h3", {{ style: "margin-top:14px;" }}, "Causes racines (Error Buckets)"));
  const ebTable = el("table");
  const ebBody = el("tbody");
  Object.entries(data.error_breakdown || {{}}).sort((a, b) => b[1] - a[1]).forEach(([bucket, cnt]) => {{
    const tr = el("tr");
    const td1 = el("td");
    const bCls = bucket === "ok" ? "ok" : (bucket === "retrieval_miss" ? "err" : "warn");
    td1.appendChild(badge(bucket, bCls));
    tr.appendChild(td1);
    tr.appendChild(el("td", {{ class: "num" }}, cnt + " / " + data.total_questions));
    tr.appendChild(el("td", {{ class: "num" }}, ((cnt / Math.max(1, data.total_questions)) * 100).toFixed(1) + " %"));
    ebBody.appendChild(tr);
  }});
  ebTable.appendChild(ebBody);
  rankPanel.appendChild(ebTable);
  row1.appendChild(rankPanel);

  app.appendChild(row1);

  // 4. Row 2: By Source PDF + Latency Distribution
  const row2 = el("div", {{ class: "grid-2", style: "margin-top:20px;" }});

  const srcPanel = el("section", {{ class: "panel" }});
  srcPanel.appendChild(el("h2", null, "Performance par document PDF"));
  const srcTable = el("table");
  const srcHead = el("thead");
  const srcHr = el("tr");
  ["Document PDF", "N", "Hit Rate", "MRR", "Precision", "Citations", "Lat. moy."].forEach((h, idx) => {{
    srcHr.appendChild(el("th", {{ class: idx > 0 ? "num" : "" }}, h));
  }});
  srcHead.appendChild(srcHr);
  srcTable.appendChild(srcHead);
  const srcBody = el("tbody");
  Object.entries(data.by_source || {{}}).forEach(([src, st]) => {{
    const tr = el("tr");
    tr.appendChild(el("td", null, src));
    tr.appendChild(el("td", {{ class: "num" }}, st.count));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.hit_rate)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtNum(st.mrr, 3)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.precision_at_k)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtPct(st.citation_match_rate)));
    tr.appendChild(el("td", {{ class: "num" }}, fmtNum((st.avg_latency_ms || 0) / 1000, 2) + " s"));
    srcBody.appendChild(tr);
  }});
  srcTable.appendChild(srcBody);
  srcPanel.appendChild(srcTable);
  row2.appendChild(srcPanel);

  // Latency chart
  const latPanel = el("section", {{ class: "panel" }});
  latPanel.appendChild(el("h2", null, "Latence par question (ms)"));
  const lSvgW = 620;
  const lSvgH = 190;
  const lSvg = svgEl("svg", {{ class: "chart", viewBox: "0 0 " + lSvgW + " " + lSvgH }});
  const latencies = (data.items || []).map((it) => it.latency_ms || 0);
  const maxLat = Math.max(1000, ...latencies);
  const p50 = ops.latency_p50_ms || 0;
  const p95 = ops.latency_p95_ms || 0;
  const padL = 48;
  const plotW = lSvgW - padL - 16;
  const plotH = 140;
  const barStep = plotW / Math.max(1, latencies.length);

  latencies.forEach((lat, idx) => {{
    const h = Math.max(2, Math.round((lat / maxLat) * plotH));
    const x = padL + idx * barStep;
    const w = Math.max(2, barStep - 1.5);
    const y = 16 + plotH - h;
    const col = lat >= p95 ? "#ef4444" : (lat >= p50 ? "#f59e0b" : "#06b6d4");
    const rect = svgEl("rect", {{ x: x.toFixed(1), y: y, width: w.toFixed(1), height: h, fill: col }});
    rect.appendChild(svgEl("title", null, "Q#" + (idx + 1) + " : " + Math.round(lat) + " ms"));
    lSvg.appendChild(rect);
  }});

  function addRefLine(val, color, label) {{
    const y = 16 + plotH - Math.round((val / maxLat) * plotH);
    lSvg.appendChild(svgEl("line", {{ x1: padL, y1: y, x2: lSvgW - 12, y2: y, stroke: color, "stroke-width": 1.4, "stroke-dasharray": "4,3" }}));
    lSvg.appendChild(svgEl("text", {{ x: 4, y: y + 4, fill: color, "font-size": 10, "font-weight": 700 }}, label));
  }}
  addRefLine(p50, "#22c55e", "P50");
  addRefLine(p95, "#ef4444", "P95");
  lSvg.appendChild(svgEl("text", {{ x: padL, y: 176, fill: "#93a3c7", "font-size": 11 }}, "Questions #1 → #" + latencies.length + " · Max : " + fmtNum(maxLat / 1000, 2) + " s"));

  const lWrap = el("div", {{ class: "svg-wrap" }});
  lWrap.appendChild(lSvg);
  latPanel.appendChild(lWrap);
  row2.appendChild(latPanel);

  app.appendChild(row2);

  // 5. Recommendations / A/B Levers
  const recPanel = el("section", {{ class: "panel", style: "margin-top:20px;" }});
  recPanel.appendChild(el("h2", null, "Diagnostic & priorités A/B (#132)"));
  const recList = el("div", {{ class: "rec-list" }});
  (data.recommendations || []).forEach((rec) => {{
    const card = el("div", {{ class: "rec-card " + (rec.severity || "info") }});
    card.appendChild(el("div", {{ class: "rec-axis" }}, rec.axis));
    card.appendChild(el("div", {{ class: "rec-title" }}, rec.title));
    card.appendChild(el("div", {{ class: "rec-detail" }}, rec.detail));
    recList.appendChild(card);
  }});
  recPanel.appendChild(recList);
  app.appendChild(recPanel);

  // 6. Interactive Questions Explorer
  const expPanel = el("section", {{ class: "panel" }});
  const expHeader = el("h2");
  expHeader.appendChild(el("span", null, "Explorateur des " + data.total_questions + " questions"));
  const countBadge = badge(data.total_questions + " affichées", "info");
  expHeader.appendChild(countBadge);
  expPanel.appendChild(expHeader);

  const state = {{
    category: "all",
    status: "all",
    source: "all",
    sort: "index",
    query: "",
  }};

  const catPills = el("div", {{ class: "filter-pills" }});
  const allCats = ["all", ...catEntries.map(([c]) => c)];
  allCats.forEach((c) => {{
    const btn = el("button", {{ class: "pill-btn" + (c === "all" ? " active" : ""), type: "button" }}, c === "all" ? "Toutes catégories" : c);
    btn.addEventListener("click", () => {{
      state.category = c;
      catPills.querySelectorAll(".pill-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      renderItems();
    }});
    catPills.appendChild(btn);
  }});
  expPanel.appendChild(catPills);

  const controls = el("div", {{ class: "controls" }});
  const statusSel = el("select");
  const statusOptions = [
    ["all", "Tous les statuts"],
    ["miss", "Retrieval Miss uniquement"],
    ["buried", "Hit hors rang 1 (rang > 1)"],
    ["cit_ko", "Citations KO / absentes"],
    ["unanswerable", "Questions unanswerable"],
    ["ok", "Hit rang 1 + citation OK"],
  ];
  if (data.has_judge) {{
    statusOptions.push(
      ["hallucination", "Cause : hallucination"],
      ["generation_error", "Cause : generation_error"],
      ["wrong_abstention", "Cause : wrong_abstention"]
    );
  }}
  statusOptions.forEach(([val, lbl]) => statusSel.appendChild(el("option", {{ value: val }}, lbl)));
  statusSel.addEventListener("change", () => {{
    state.status = statusSel.value;
    renderItems();
  }});
  controls.appendChild(statusSel);

  const srcSel = el("select");
  srcSel.appendChild(el("option", {{ value: "all" }}, "Tous les PDF"));
  Object.keys(data.by_source || {{}}).forEach((src) => {{
    srcSel.appendChild(el("option", {{ value: src }}, src));
  }});
  srcSel.addEventListener("change", () => {{
    state.source = srcSel.value;
    renderItems();
  }});
  controls.appendChild(srcSel);

  const sortSel = el("select");
  const sortOptions = [
    ["index", "Tri : Ordre dataset"],
    ["mrr_asc", "Tri : Pire MRR / Miss d'abord"],
    ["recall_asc", "Tri : Pire Recall d'abord"],
    ["prec_asc", "Tri : Plus de bruit d'abord"],
    ["lat_desc", "Tri : Plus lent d'abord"],
  ];
  if (data.has_judge) {{
    sortOptions.push(
      ["faith_asc", "Tri : Pire Faithfulness d'abord"],
      ["rel_asc", "Tri : Pire Answer Relevance d'abord"]
    );
  }}
  sortOptions.forEach(([val, lbl]) => sortSel.appendChild(el("option", {{ value: val }}, lbl)));
  sortSel.addEventListener("change", () => {{
    state.sort = sortSel.value;
    renderItems();
  }});
  controls.appendChild(sortSel);

  const searchInput = el("input", {{ type: "search", placeholder: "Rechercher dans question, réponse ou PDF..." }});
  searchInput.addEventListener("input", () => {{
    state.query = searchInput.value.trim().toLowerCase();
    renderItems();
  }});
  controls.appendChild(searchInput);
  expPanel.appendChild(controls);

  const listWrap = el("div");
  expPanel.appendChild(listWrap);
  app.appendChild(expPanel);

  function matchesStatus(it) {{
    const ret = it.retrieval;
    const cit = it.citations;
    if (state.status === "miss") return !it.is_unanswerable && ret && !ret.hit;
    if (state.status === "buried") return !it.is_unanswerable && ret && ret.hit && ret.first_hit_rank > 1;
    if (state.status === "cit_ko") return !it.is_unanswerable && cit && !cit.matches_expected;
    if (state.status === "unanswerable") return it.is_unanswerable;
    if (state.status === "ok") return !it.is_unanswerable && ret && ret.first_hit_rank === 1 && cit && cit.matches_expected;
    if (state.status === "hallucination") return it.error_bucket === "hallucination";
    if (state.status === "generation_error") return it.error_bucket === "generation_error";
    if (state.status === "wrong_abstention") return it.error_bucket === "wrong_abstention";
    return true;
  }}

  function renderItems() {{
    const filtered = (data.items || []).filter((it) => {{
      if (state.category !== "all" && it.category !== state.category) return false;
      if (state.source !== "all" && it.source_doc !== state.source) return false;
      if (!matchesStatus(it)) return false;
      if (state.query) {{
        const haystack = (
          it.question + " " + it.answer + " " + it.expected_answer + " " + it.source_doc
        ).toLowerCase();
        if (!haystack.includes(state.query)) return false;
      }}
      return true;
    }});

    filtered.sort((a, b) => {{
      if (state.sort === "mrr_asc") {{
        const am = a.retrieval ? a.retrieval.mrr : 2;
        const bm = b.retrieval ? b.retrieval.mrr : 2;
        return am - bm || a.index - b.index;
      }}
      if (state.sort === "recall_asc") {{
        const ar = a.retrieval ? a.retrieval.recall_at_k : 2;
        const br = b.retrieval ? b.retrieval.recall_at_k : 2;
        return ar - br || a.index - b.index;
      }}
      if (state.sort === "prec_asc") {{
        const ap = a.retrieval ? a.retrieval.precision_at_k : 2;
        const bp = b.retrieval ? b.retrieval.precision_at_k : 2;
        return ap - bp || a.index - b.index;
      }}
      if (state.sort === "lat_desc") {{
        return (b.latency_ms || 0) - (a.latency_ms || 0);
      }}
      if (state.sort === "faith_asc") {{
        const af = a.judge ? a.judge.faithfulness : 2;
        const bf = b.judge ? b.judge.faithfulness : 2;
        return af - bf || a.index - b.index;
      }}
      if (state.sort === "rel_asc") {{
        const ar = a.judge ? a.judge.answer_relevance : 2;
        const br = b.judge ? b.judge.answer_relevance : 2;
        return ar - br || a.index - b.index;
      }}
      return a.index - b.index;
    }});

    countBadge.textContent = filtered.length + " / " + data.total_questions + " affichées";
    listWrap.replaceChildren();

    if (filtered.length === 0) {{
      listWrap.appendChild(el("div", {{ class: "muted-note" }}, "Aucune question ne correspond aux filtres sélectionnés."));
      return;
    }}

    filtered.forEach((it) => {{
      const det = el("details", {{ class: "q-item" }});
      const sum = el("summary", {{ class: "q-summary" }});
      const top = el("div", {{ class: "q-top" }});
      top.appendChild(el("div", {{ class: "q-title" }}, "#" + it.index + " — " + it.question));

      const meta = el("div", {{ class: "q-meta" }});
      meta.appendChild(badge(it.category, "info"));
      if (it.is_unanswerable) {{
        meta.appendChild(badge("unanswerable", "muted"));
      }} else if (it.retrieval) {{
        if (it.retrieval.hit) {{
          meta.appendChild(
            badge(
              "Hit rang " + it.retrieval.first_hit_rank + " · MRR " + it.retrieval.mrr.toFixed(2),
              it.retrieval.first_hit_rank === 1 ? "ok" : "warn"
            )
          );
        }} else {{
          meta.appendChild(badge("MISS", "err"));
        }}
        meta.appendChild(badge("Recall " + Math.round(it.retrieval.recall_at_k * 100) + "%", it.retrieval.recall_at_k >= 1 ? "ok" : "warn"));
        meta.appendChild(badge("Prec " + Math.round(it.retrieval.precision_at_k * 100) + "%", "muted"));
      }}
      if (!it.is_unanswerable) {{
        meta.appendChild(badge(it.citations.matches_expected ? "Citation OK" : "Citation KO", it.citations.matches_expected ? "ok" : "warn"));
      }}
      if (it.judge) {{
        meta.appendChild(badge("Faith " + it.judge.faithfulness.toFixed(2), statusClass(it.judge.faithfulness, 0.8, 0.7)));
        meta.appendChild(badge("Rel " + it.judge.answer_relevance.toFixed(2), statusClass(it.judge.answer_relevance, 0.8, 0.7)));
        if (it.judge.correct_abstention !== null && it.judge.correct_abstention !== undefined) {{
          meta.appendChild(badge(it.judge.correct_abstention ? "Abst OK" : "Abst KO", it.judge.correct_abstention ? "ok" : "err"));
        }}
      }}
      if (it.error_bucket && it.error_bucket !== "ok") {{
        meta.appendChild(badge(it.error_bucket, it.error_bucket === "retrieval_miss" ? "err" : "warn"));
      }}
      meta.appendChild(badge(fmtNum((it.latency_ms || 0) / 1000, 2) + " s", "cyan"));
      top.appendChild(meta);
      sum.appendChild(top);

      const targetDesc = it.expected_targets.length > 0
        ? it.expected_targets.map(([s, p]) => s + " p." + p).join(" · ")
        : "Hors-corpus (aucune cible attendue)";
      sum.appendChild(el("div", {{ class: "muted-note" }}, "Cible : " + targetDesc));
      det.appendChild(sum);

      const body = el("div", {{ class: "q-body" }});
      const cmp = el("div", {{ class: "compare-grid" }});

      const expBox = el("div", {{ class: "box" }});
      expBox.appendChild(el("div", {{ class: "box-title" }}, "Réponse attendue (Golden Dataset)"));
      expBox.appendChild(document.createTextNode(it.expected_answer));
      if (it.expected_quote) {{
        expBox.appendChild(el("div", {{ class: "muted-note", style: "margin-top:8px;" }}, "Extrait clé : « " + it.expected_quote + " »"));
      }}
      cmp.appendChild(expBox);

      const ansBox = el("div", {{ class: "box" }});
      ansBox.appendChild(el("div", {{ class: "box-title" }}, "Réponse générée par le RAG"));
      ansBox.appendChild(document.createTextNode(it.answer || "(réponse vide)"));
      const citedStr = (it.citations.cited_sources || []).map(([s, p]) => "[" + s + ", p. " + p + "]").join(", ");
      ansBox.appendChild(
        el(
          "div",
          {{ class: "muted-note", style: "margin-top:8px;" }},
          "Citations extraites : " + (citedStr || "aucune") +
          " · Tokens : " + (it.prompt_tokens ?? "—") + " in / " + (it.output_tokens ?? "—") + " out"
        )
      );
      cmp.appendChild(ansBox);
      body.appendChild(cmp);

      if (it.judge) {{
        const jBox = el("div", {{ class: "box" }});
        jBox.appendChild(el("div", {{ class: "box-title" }}, "Verdict LLM-as-a-Judge"));
        jBox.appendChild(
          document.createTextNode(
            "Faithfulness: " + it.judge.faithfulness +
            " | Answer Relevance: " + it.judge.answer_relevance +
            (it.judge.correct_abstention !== null ? " | Correct Abstention: " + it.judge.correct_abstention : "") +
            "\\n" + it.judge.reasoning
          )
        );
        body.appendChild(jBox);
      }}

      const chunksWrap = el("div");
      chunksWrap.appendChild(el("div", {{ class: "box-title" }}, "Chunks récupérés (top-" + it.chunks.length + ")"));
      it.chunks.forEach((ch) => {{
        const row = el("div", {{ class: "chunk-row" + (ch.is_hit ? " hit" : "") }});
        const head = el("div", {{ class: "chunk-head" }});
        head.appendChild(el("span", null, "Rang #" + ch.rank + " · " + ch.source + " (p. " + ch.page + ", chunk " + ch.chunk_index + ")"));
        const right = el("span", {{ class: "q-meta" }});
        right.appendChild(badge("Score " + ch.score.toFixed(3), ch.is_hit ? "ok" : "muted"));
        if (ch.is_hit) right.appendChild(badge("CIBLE", "ok"));
        head.appendChild(right);
        row.appendChild(head);
        row.appendChild(el("div", {{ class: "chunk-text" }}, ch.text));
        chunksWrap.appendChild(row);
      }});
      body.appendChild(chunksWrap);

      det.appendChild(body);
      listWrap.appendChild(det);
    }});
  }}

  renderItems();
}})();
</script>
</body>
</html>
"""


def generate_eval_dashboard(
    report_or_path: EvalReport | Path,
    out_path: Path | None = None,
    open_browser: bool = False,
) -> Path:
    """Écrit le dashboard HTML d'un EvalReport (ou fichier JSON) et l'ouvre en option."""
    if isinstance(report_or_path, Path):
        report = EvalReport.model_validate_json(report_or_path.read_text(encoding="utf-8"))
    else:
        report = report_or_path

    if out_path is None:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out_path = REPORTS_DIR / f"dashboard_{report.version}.html"
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)

    out_path.write_text(render_dashboard_html(report), encoding="utf-8")
    if open_browser:
        open_in_browser(out_path)
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Générer un dashboard HTML depuis un rapport JSON d'évaluation")
    parser.add_argument(
        "report_json",
        type=Path,
        nargs="?",
        default=Settings().reports_dir / "eval_v0-no-judge.json",
        help="Chemin vers reports/eval_<version>.json",
    )
    parser.add_argument("--out", type=Path, default=None, help="Chemin HTML de sortie")
    parser.add_argument("--open", dest="open_browser", action="store_true", help="Ouvrir dans le navigateur")
    parser.add_argument("--no-open", dest="open_browser", action="store_false", help="Ne pas ouvrir le navigateur")
    parser.set_defaults(open_browser=False)

    cli_args = parser.parse_args()
    dashboard = generate_eval_dashboard(
        cli_args.report_json,
        out_path=cli_args.out,
        open_browser=cli_args.open_browser,
    )
    print(f"Dashboard généré : {dashboard}")
