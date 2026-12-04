"""Tests unitaires pour l'étape 7 (`eval_metrics.py`).

Lance `uv run pytest tests/test_eval.py` au fur et à mesure que tu codes
les étapes 7a -> 7d. Chaque test passe dès que la fonction correspondante est juste.
"""

from pathlib import Path

import pytest

from rag_sc26.eval_dashboard import generate_eval_dashboard, render_dashboard_html
from rag_sc26.eval_metrics import (
    check_citations,
    classify_error_bucket,
    compute_ops_metrics,
    compute_retrieval_metrics,
)
from rag_sc26.eval_models import (
    CitationCheck,
    EvalReport,
    EvalSample,
    JudgeResult,
    QuestionEvalResult,
    RetrievalMetrics,
)
from rag_sc26.evaluate import load_dataset
from rag_sc26.models import Chunk, GenerationTrace, RetrievedChunk


def _rc(source: str, page: int, idx: int = 0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk=Chunk(
            chunk_id=f"{source}::p{page}::c{idx}",
            source=source,
            page=page,
            chunk_index=idx,
            text="extrait",
        ),
        score=0.8,
    )


def test_retrieval_metrics_hit_at_rank_2() -> None:
    chunks = [
        _rc("autre.pdf", 1, 0),
        _rc("doc.pdf", 8, 0),   # 1er hit -> rang 2 => MRR = 0.5
        _rc("doc.pdf", 9, 0),
        _rc("doc.pdf", 8, 1),   # 2e chunk pertinent sur 4 => Precision = 0.5
    ]
    m = compute_retrieval_metrics(chunks, expected_source="doc.pdf", expected_page=8)
    assert m.hit is True
    assert m.recall_at_k == 1.0
    assert m.precision_at_k == pytest.approx(0.5)
    assert m.mrr == pytest.approx(0.5)
    assert m.first_hit_rank == 2


def test_retrieval_metrics_miss_and_empty() -> None:
    m_miss = compute_retrieval_metrics([_rc("autre.pdf", 1)], "doc.pdf", 8)
    assert m_miss.hit is False
    assert m_miss.recall_at_k == 0.0
    assert m_miss.precision_at_k == 0.0
    assert m_miss.mrr == 0.0
    assert m_miss.first_hit_rank is None

    m_empty = compute_retrieval_metrics([], "doc.pdf", 8)
    assert m_empty.hit is False
    assert m_empty.precision_at_k == 0.0


def test_check_citations_extracts_and_matches() -> None:
    answer = "Le compte ccapi utilise un JWT [DOCUMENTATION-CLUSTERCOCKPIT.pdf, p. 8]."
    c = check_citations(answer, "DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8)
    assert c.has_citations is True
    assert c.matches_expected is True
    assert ("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8) in c.cited_sources

    c_wrong = check_citations("Pas de citation ici.", "DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8)
    assert c_wrong.has_citations is False
    assert c_wrong.matches_expected is False


def test_compute_ops_metrics() -> None:
    ops = compute_ops_metrics(
        latencies_ms=[100.0, 200.0, 300.0, 400.0, 500.0],
        prompt_tokens=[1000, None, 2000],
        output_tokens=[100, 200, None],
    )
    assert ops["latency_p50_ms"] == pytest.approx(300.0)
    assert ops["latency_p95_ms"] == pytest.approx(480.0)
    assert ops["avg_prompt_tokens"] == pytest.approx(1500.0)
    assert ops["avg_output_tokens"] == pytest.approx(150.0)


def test_classify_error_bucket() -> None:
    hit = RetrievalMetrics(hit=True, recall_at_k=1.0, precision_at_k=0.2, mrr=1.0, first_hit_rank=1)
    miss = RetrievalMetrics(hit=False, recall_at_k=0.0, precision_at_k=0.0, mrr=0.0, first_hit_rank=None)

    assert classify_error_bucket(False, miss, None) == "retrieval_miss"
    assert (
        classify_error_bucket(
            False, hit, JudgeResult(faithfulness=0.4, answer_relevance=0.9, reasoning="hallu")
        )
        == "hallucination"
    )
    assert (
        classify_error_bucket(
            False, hit, JudgeResult(faithfulness=0.9, answer_relevance=0.5, reasoning="incomplet")
        )
        == "generation_error"
    )
    assert (
        classify_error_bucket(
            True,
            None,
            JudgeResult(faithfulness=0.2, answer_relevance=0.0, correct_abstention=False, reasoning="inventé"),
        )
        == "wrong_abstention"
    )
    assert (
        classify_error_bucket(
            False, hit, JudgeResult(faithfulness=0.95, answer_relevance=0.9, reasoning="top")
        )
        == "ok"
    )


def test_retrieval_metrics_multipage_and_cross_doc() -> None:
    chunks_partial = [
        _rc("autre.pdf", 1, 0),
        _rc("doc.pdf", 38, 0),
        _rc("doc.pdf", 10, 0),
    ]
    m_partial = compute_retrieval_metrics(
        chunks_partial,
        expected_source="doc.pdf",
        expected_page=26,
        expected_pages=[26, 38],
    )
    assert m_partial.hit is True
    assert m_partial.recall_at_k == pytest.approx(0.5)
    assert m_partial.precision_at_k == pytest.approx(1 / 3)
    assert m_partial.mrr == pytest.approx(0.5)
    assert m_partial.first_hit_rank == 2

    chunks_full = [
        _rc("doc.pdf", 26, 0),
        _rc("other.pdf", 2, 0),
        _rc("doc.pdf", 38, 0),
    ]
    m_full = compute_retrieval_metrics(
        chunks_full,
        expected_source="doc.pdf",
        expected_page=26,
        expected_pages=[26, 38],
        expected_targets={("doc.pdf", 26), ("doc.pdf", 38), ("other.pdf", 2)},
    )
    assert m_full.hit is True
    assert m_full.recall_at_k == pytest.approx(1.0)
    assert m_full.precision_at_k == pytest.approx(1.0)
    assert m_full.mrr == pytest.approx(1.0)
    assert m_full.first_hit_rank == 1


def test_check_citations_multipage_and_cross_doc() -> None:
    c_secondary = check_citations(
        "Détail confirmé [doc.pdf, p. 38].",
        expected_source="doc.pdf",
        expected_page=26,
        expected_pages=[26, 38],
    )
    assert c_secondary.has_citations is True
    assert c_secondary.matches_expected is True

    c_cross = check_citations(
        "Voir aussi [other.pdf, p. 2].",
        expected_source="doc.pdf",
        expected_page=7,
        expected_pages=[6, 7],
        expected_targets={("doc.pdf", 6), ("doc.pdf", 7), ("other.pdf", 1), ("other.pdf", 2)},
    )
    assert c_cross.has_citations is True
    assert c_cross.matches_expected is True

    c_unans = check_citations(
        "Citation inventée [doc.pdf, p. 1].",
        expected_source="doc.pdf",
        expected_page=None,
        expected_pages=[],
        expected_targets=set(),
    )
    assert c_unans.has_citations is True
    assert c_unans.matches_expected is False


def test_load_dataset_multipage_and_cross_doc() -> None:
    dataset_path = Path("data/rag-evaluation-dataset.json")
    if not dataset_path.exists():
        pytest.skip("data/rag-evaluation-dataset.json not present")

    samples = load_dataset(dataset_path)
    assert len(samples) == 61
    assert samples[2].expected_pages == [26, 38]
    assert ("SCC26_Final_Hardware_Architecture__Edit_.pdf", 1) in samples[9].expected_targets
    assert ("SCC26_Final_Hardware_Architecture__Edit_.pdf", 2) in samples[9].expected_targets
    assert samples[55].is_unanswerable is True
    assert samples[55].expected_targets == set()


def _build_sample_report(*, with_judge: bool, xss_payload: str = "") -> EvalReport:
    chunk_hit = _rc("doc.pdf", 8, 0)
    chunk_miss = _rc("autre.pdf", 2, 0)
    r1 = QuestionEvalResult(
        index=1,
        sample=EvalSample(
            category="factual",
            question=f"Question 1 {xss_payload}",
            expected_answer="Réponse attendue 1",
            source_doc="doc.pdf",
            page=8,
        ),
        trace=GenerationTrace(
            question=f"Question 1 {xss_payload}",
            retrieved_chunks=[chunk_hit],
            system_prompt="sys",
            answer=f"Réponse générée [doc.pdf, p. 8] {xss_payload}",
            latency_ms=420.0,
            prompt_tokens=1200,
            output_tokens=150,
        ),
        retrieval=RetrievalMetrics(
            hit=True, recall_at_k=1.0, precision_at_k=1.0, mrr=1.0, first_hit_rank=1
        ),
        citations=CitationCheck(
            cited_sources=[("doc.pdf", 8)], has_citations=True, matches_expected=True
        ),
        judge=(
            JudgeResult(faithfulness=0.95, answer_relevance=0.9, reasoning="OK")
            if with_judge
            else None
        ),
        error_bucket="ok",
    )
    r2 = QuestionEvalResult(
        index=2,
        sample=EvalSample(
            category="table_numeric",
            question="Question 2 miss",
            expected_answer="42",
            source_doc="doc.pdf",
            page=12,
        ),
        trace=GenerationTrace(
            question="Question 2 miss",
            retrieved_chunks=[chunk_miss],
            system_prompt="sys",
            answer="Je ne trouve pas.",
            latency_ms=650.0,
            prompt_tokens=1100,
            output_tokens=80,
        ),
        retrieval=RetrievalMetrics(
            hit=False, recall_at_k=0.0, precision_at_k=0.0, mrr=0.0, first_hit_rank=None
        ),
        citations=CitationCheck(cited_sources=[], has_citations=False, matches_expected=False),
        judge=(
            JudgeResult(faithfulness=0.8, answer_relevance=0.1, reasoning="Miss")
            if with_judge
            else None
        ),
        error_bucket="retrieval_miss",
    )
    r3 = QuestionEvalResult(
        index=3,
        sample=EvalSample(
            category="unanswerable",
            question="Question hors corpus",
            expected_answer="Inconnu",
            source_doc="doc.pdf",
            page=None,
        ),
        trace=GenerationTrace(
            question="Question hors corpus",
            retrieved_chunks=[chunk_miss],
            system_prompt="sys",
            answer="Je ne trouve pas cette information dans les documents fournis.",
            latency_ms=380.0,
            prompt_tokens=1000,
            output_tokens=60,
        ),
        retrieval=None,
        citations=CitationCheck(cited_sources=[], has_citations=False, matches_expected=False),
        judge=(
            JudgeResult(
                faithfulness=1.0,
                answer_relevance=1.0,
                correct_abstention=True,
                reasoning="Bonne abstention",
            )
            if with_judge
            else None
        ),
        error_bucket="ok",
    )
    return EvalReport(
        version="v0-test",
        top_k=5,
        total_questions=3,
        summary={
            "count": 3,
            "hit_rate": 0.5,
            "recall_at_k": 0.5,
            "precision_at_k": 0.5,
            "mrr": 0.5,
            "citation_match_rate": 0.5,
            "faithfulness": 0.92 if with_judge else None,
            "answer_relevance": 0.67 if with_judge else None,
            "abstention_accuracy": 1.0 if with_judge else None,
            "latency_p50_ms": 420.0,
            "latency_p95_ms": 627.0,
            "avg_prompt_tokens": 1100.0,
            "avg_output_tokens": 96.7,
        },
        by_category={},
        error_breakdown={"ok": 2, "retrieval_miss": 1},
        results=[r1, r2, r3],
    )


def test_eval_dashboard_no_judge_and_with_judge(tmp_path: Path) -> None:
    report_no_judge = _build_sample_report(with_judge=False)
    out_file = tmp_path / "dash_no_judge.html"
    written = generate_eval_dashboard(report_no_judge, out_path=out_file, open_browser=False)
    assert written == out_file
    html_no_judge = out_file.read_text(encoding="utf-8")
    assert "v0-test" in html_no_judge
    assert 'id="eval-data"' in html_no_judge
    assert "Question 2 miss" in html_no_judge

    report_judge = _build_sample_report(with_judge=True)
    html_judge = render_dashboard_html(report_judge)
    assert "Bonne abstention" in html_judge


def test_eval_dashboard_xss_escaping_and_safe_dom() -> None:
    payload = "</script><img src=x onerror=alert(1)>"
    report = _build_sample_report(with_judge=False, xss_payload=payload)
    rendered = render_dashboard_html(report)

    assert "</script><img" not in rendered
    assert "\\u003c/script\\u003e\\u003cimg" in rendered
    for forbidden in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML"):
        assert forbidden not in rendered


def test_judge_existing_report_updates_metrics(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from rag_sc26.config import Settings
    from rag_sc26.evaluate import judge_existing_report

    source_report = _build_sample_report(with_judge=False)
    source_json = tmp_path / "eval_v0-no-judge.json"
    source_json.write_text(source_report.model_dump_json(indent=2), encoding="utf-8")

    def fake_judge(sample: EvalSample, trace: GenerationTrace, settings: Settings) -> JudgeResult:
        if sample.is_unanswerable:
            return JudgeResult(
                faithfulness=1.0,
                answer_relevance=1.0,
                correct_abstention=True,
                reasoning="Abstention correcte",
            )
        if sample.page == 12:
            return JudgeResult(
                faithfulness=0.9,
                answer_relevance=0.1,
                correct_abstention=None,
                reasoning="Miss",
            )
        return JudgeResult(
            faithfulness=0.4,
            answer_relevance=0.9,
            correct_abstention=None,
            reasoning="Extrapolation",
        )

    monkeypatch.setattr("rag_sc26.evaluate.judge_answer", fake_judge)
    settings = Settings(reports_dir=tmp_path / "reports")
    report, json_path, md_path = judge_existing_report(source_json, settings=settings, version="v0")

    assert json_path.exists() and md_path.exists()
    assert report.version == "v0"
    assert report.total_questions == 3
    assert report.results[0].error_bucket == "hallucination"
    assert report.results[1].error_bucket == "retrieval_miss"
    assert report.results[2].error_bucket == "ok"
    assert report.summary["faithfulness"] == pytest.approx(round((0.4 + 0.9 + 1.0) / 3, 4))
    assert report.summary["answer_relevance"] == pytest.approx(round((0.9 + 0.1 + 1.0) / 3, 4))
    assert report.summary["abstention_accuracy"] == pytest.approx(1.0)
