"""Orchestrateur de la suite d'évaluation automatisée (#131).

Exécute le pipeline RAG complet sur `data/rag-evaluation-dataset.json`, calcule :
- Les métriques Retrieval sans LLM (`eval_metrics.py`)
- La vérification des citations `[fichier, p. X]` (`eval_metrics.py`)
- Les scores LLM-as-a-Judge (`eval_judge.py`, désactivable avec `--no-judge`)
- Les métriques Ops (latence P50/P95, tokens moyens)
- Un rapport JSON + un rapport Markdown lisible dans `reports/eval_<version>.{json,md}`
"""

import json
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from statistics import mean
from typing import TypeVar

from rag_sc26.config import Settings
from rag_sc26.eval_judge import judge_answer
from rag_sc26.eval_metrics import (
    check_citations,
    classify_error_bucket,
    compute_ops_metrics,
    compute_retrieval_metrics,
)
from rag_sc26.eval_models import EvalReport, EvalSample, QuestionEvalResult
from rag_sc26.v0.generate import generate_answer
from rag_sc26.v5.generate import generate_answer_v5
from rag_sc26.v0.retrieve import retrieve
from rag_sc26.v3.retrieve import retrieve_hybrid
from rag_sc26.v4.rerank import retrieve_and_rerank


_T = TypeVar("_T")
_TRANSIENT_MARKERS = ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "TIMEOUT", "CONNECTION")


def _is_transient_error(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, ConnectionError, OSError)):
        return True
    msg = str(exc).upper()
    return any(marker in msg for marker in _TRANSIENT_MARKERS)


def _call_with_retry(
    fn: Callable[..., _T],
    *args: object,
    max_retries: int = 4,
    base_delay: float = 4.0,
    **kwargs: object,
) -> _T:
    """Exécute un appel avec backoff exponentiel sur les erreurs transitoires API/réseau."""
    for attempt in range(max_retries + 1):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            if attempt >= max_retries or not _is_transient_error(exc):
                raise
            delay = base_delay * (2**attempt)
            print(
                f"  [retry {attempt + 1}/{max_retries}] Erreur transitoire ({type(exc).__name__}: {exc}) — attente {delay:.0f}s...",
                flush=True,
            )
            time.sleep(delay)
    raise RuntimeError("Unreachable")


def load_dataset(path: Path) -> list[EvalSample]:
    """Charge et valide le Golden Dataset JSON."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [EvalSample.model_validate(item) for item in raw]


def _safe_mean(values: list[float]) -> float | None:
    return round(mean(values), 4) if values else None


def _aggregate_subset(results: list[QuestionEvalResult]) -> dict[str, float | int | None]:
    """Agrège les métriques sur un ensemble de résultats (global ou par catégorie)."""
    ret = [r.retrieval for r in results if r.retrieval is not None]
    judged = [r.judge for r in results if r.judge is not None]
    answerable = [r for r in results if not r.sample.is_unanswerable]
    unanswerable_judged = [
        r.judge.correct_abstention
        for r in results
        if r.sample.is_unanswerable and r.judge is not None and r.judge.correct_abstention is not None
    ]

    ops = compute_ops_metrics(
        latencies_ms=[r.trace.latency_ms for r in results],
        prompt_tokens=[r.trace.prompt_tokens for r in results],
        output_tokens=[r.trace.output_tokens for r in results],
    )

    return {
        "count": len(results),
        "hit_rate": _safe_mean([1.0 if m.hit else 0.0 for m in ret]),
        "recall_at_k": _safe_mean([m.recall_at_k for m in ret]),
        "precision_at_k": _safe_mean([m.precision_at_k for m in ret]),
        "mrr": _safe_mean([m.mrr for m in ret]),
        "citation_match_rate": _safe_mean(
            [1.0 if r.citations.matches_expected else 0.0 for r in answerable]
        ),
        "faithfulness": _safe_mean([j.faithfulness for j in judged]),
        "answer_relevance": _safe_mean([j.answer_relevance for j in judged]),
        "abstention_accuracy": _safe_mean([1.0 if ok else 0.0 for ok in unanswerable_judged]),
        **{k: round(v, 2) for k, v in ops.items()},
    }


def _fmt(val: float | int | None, pct: bool = False) -> str:
    if val is None:
        return "—"
    if pct:
        return f"{val * 100:.1f} %"
    if isinstance(val, float):
        return f"{val:.3f}"
    return str(val)


def render_markdown_report(report: EvalReport) -> str:
    """Génère un rapport Markdown lisible avec scores globaux, par catégorie et erreurs."""
    s = report.summary
    lines = [
        f"# Rapport d'évaluation RAG SC26 — `{report.version}`",
        "",
        f"- **Questions évaluées** : {report.total_questions} | **top_k** : {report.top_k}",
        "",
        "## 1. Score global",
        "",
        "| Métrique | Score |",
        "| :--- | ---: |",
        f"| Hit Rate@{report.top_k} | {_fmt(s['hit_rate'], pct=True)} |",
        f"| Recall@{report.top_k} | {_fmt(s['recall_at_k'], pct=True)} |",
        f"| Precision@{report.top_k} | {_fmt(s['precision_at_k'], pct=True)} |",
        f"| MRR | {_fmt(s['mrr'])} |",
        f"| Exactitude citations | {_fmt(s['citation_match_rate'], pct=True)} |",
        f"| Faithfulness (Judge) | {_fmt(s['faithfulness'], pct=True)} |",
        f"| Answer Relevance (Judge) | {_fmt(s['answer_relevance'], pct=True)} |",
        f"| Abstention (unanswerable) | {_fmt(s['abstention_accuracy'], pct=True)} |",
        f"| Latence P50 / P95 (ms) | {s['latency_p50_ms']} / {s['latency_p95_ms']} |",
        f"| Tokens moyens (in / out) | {s['avg_prompt_tokens']} / {s['avg_output_tokens']} |",
        "",
        "## 2. Scores par catégorie",
        "",
        "| Catégorie | N | Hit Rate | MRR | Citations | Faithfulness | Relevance | Abstention |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for cat, stats in sorted(report.by_category.items()):
        lines.append(
            f"| `{cat}` | {stats['count']} | {_fmt(stats['hit_rate'], pct=True)} | "
            f"{_fmt(stats['mrr'])} | {_fmt(stats['citation_match_rate'], pct=True)} | "
            f"{_fmt(stats['faithfulness'], pct=True)} | {_fmt(stats['answer_relevance'], pct=True)} | "
            f"{_fmt(stats['abstention_accuracy'], pct=True)} |"
        )

    lines += [
        "",
        "## 3. Diagnostic des erreurs (causes racines)",
        "",
        "| Cause racine | Nombre |",
        "| :--- | ---: |",
    ]
    for bucket, count in sorted(report.error_breakdown.items()):
        lines.append(f"| `{bucket}` | {count} |")

    errors = [r for r in report.results if r.error_bucket != "ok"]
    if errors:
        lines += [
            "",
            "### Détail des questions en échec",
            "",
            "| # | Catégorie | Cause | Source cible | Question | Notes juge |",
            "| ---: | :--- | :--- | :--- | :--- | :--- |",
        ]
        for r in errors:
            pages_list = r.sample.expected_pages
            if len(pages_list) > 1:
                target = f"{r.sample.source_doc} pp.{', '.join(str(p) for p in pages_list)}"
            elif len(pages_list) == 1:
                target = f"{r.sample.source_doc} p.{pages_list[0]}"
            else:
                target = r.sample.source_doc
            q_short = r.sample.question[:80].replace("|", "/") + ("…" if len(r.sample.question) > 80 else "")
            reason = (r.judge.reasoning if r.judge else "—").replace("|", "/").replace("\n", " ")
            lines.append(
                f"| {r.index} | `{r.sample.category}` | `{r.error_bucket}` | {target} | {q_short} | {reason} |"
            )

    return "\n".join(lines) + "\n"


def run_evaluation(
    settings: Settings,
    version: str = "v0",
    limit: int | None = None,
    use_judge: bool = True,
    top_k: int | None = None,
) -> tuple[EvalReport, Path, Path]:
    """Lance l'évaluation complète et sauvegarde les rapports JSON & Markdown."""
    k = top_k or settings.top_k
    samples = load_dataset(settings.golden_dataset_path)
    if limit is not None:
        samples = samples[:limit]

    if getattr(settings, "reranker_strategy", "none") != "none":
        retriever = retrieve_and_rerank
    elif getattr(settings, "retrieval_strategy", "dense") == "hybrid_rrf":
        retriever = retrieve_hybrid
    else:
        retriever = retrieve
    generator = (
        generate_answer_v5
        if getattr(settings, "generation_strategy", "baseline") == "strict_citations"
        else generate_answer
    )
    results: list[QuestionEvalResult] = []
    for idx, sample in enumerate(samples, start=1):
        print(f"[{idx}/{len(samples)}] ({sample.category}) {sample.question[:70]}...", flush=True)
        chunks = _call_with_retry(retriever, sample.question, settings, top_k=k)
        trace = _call_with_retry(generator, sample.question, chunks, settings)

        retrieval = (
            None
            if sample.is_unanswerable
            else compute_retrieval_metrics(
                chunks,
                sample.source_doc,
                sample.page,  # type: ignore[arg-type]
                expected_pages=sample.expected_pages,
                expected_targets=sample.expected_targets,
            )
        )
        citations = check_citations(
            trace.answer,
            sample.source_doc,
            sample.page,
            expected_pages=sample.expected_pages,
            expected_targets=sample.expected_targets,
        )
        judge = _call_with_retry(judge_answer, sample, trace, settings) if use_judge else None
        bucket = classify_error_bucket(sample.is_unanswerable, retrieval, judge)

        results.append(
            QuestionEvalResult(
                index=idx,
                sample=sample,
                trace=trace,
                retrieval=retrieval,
                citations=citations,
                judge=judge,
                error_bucket=bucket,
            )
        )

    return _build_and_save_report(results, version=version, top_k=k, settings=settings)


def _build_and_save_report(
    results: list[QuestionEvalResult],
    version: str,
    top_k: int,
    settings: Settings,
) -> tuple[EvalReport, Path, Path]:
    """Agrège les résultats, construit EvalReport et écrit JSON + Markdown."""
    grouped: dict[str, list[QuestionEvalResult]] = defaultdict(list)
    for r in results:
        grouped[r.sample.category].append(r)

    report = EvalReport(
        version=version,
        top_k=top_k,
        total_questions=len(results),
        summary=_aggregate_subset(results),
        by_category={cat: _aggregate_subset(items) for cat, items in grouped.items()},
        error_breakdown=dict(Counter(r.error_bucket for r in results)),
        results=results,
    )

    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = settings.reports_dir / f"eval_{version}.json"
    md_path = settings.reports_dir / f"eval_{version}.md"
    json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    md_path.write_text(render_markdown_report(report), encoding="utf-8")

    return report, json_path, md_path


def judge_existing_report(
    source_json: Path,
    settings: Settings,
    version: str = "v0",
) -> tuple[EvalReport, Path, Path]:
    """Applique le LLM-as-a-Judge sur les traces déjà générées d'un rapport JSON."""
    source_report = EvalReport.model_validate_json(source_json.read_text(encoding="utf-8"))
    total = len(source_report.results)
    updated_results: list[QuestionEvalResult] = []

    for r in source_report.results:
        print(f"[{r.index}/{total}] Judge ({r.sample.category}) {r.sample.question[:70]}...", flush=True)
        judge = _call_with_retry(judge_answer, r.sample, r.trace, settings)
        bucket = classify_error_bucket(r.sample.is_unanswerable, r.retrieval, judge)
        updated_results.append(
            r.model_copy(update={"judge": judge, "error_bucket": bucket})
        )

    return _build_and_save_report(
        updated_results,
        version=version,
        top_k=source_report.top_k,
        settings=settings,
    )
