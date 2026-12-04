"""Étape 7 — Métriques d'évaluation déterministes (sans LLM).

Pourquoi commencer par des métriques SANS LLM ?
- Elles sont 100 % reproductibles, gratuites et instantanées.
- Elles séparent la qualité du **Retriever** (est-ce qu'on a trouvé la bonne page ?)
  de celle du **Générateur** (est-ce que le LLM a bien répondu et bien cité ?).

Rappel des 4 métriques Retrieval pour une question avec 1 page cible `(source_doc, page)` :
1. **Hit** : `True` si au moins 1 chunk du top-k vient de `(source_doc, page)`.
   (Sur l'ensemble du dataset, la moyenne des `hit` = **Hit Rate@k**.)
2. **Recall@k** : part des documents/pages pertinents retrouvés dans le top-k.
   Avec une seule page cible par question, `Recall@k` vaut `1.0` si `hit` sinon `0.0`.
3. **Precision@k** : part des chunks retournés qui sont pertinents :
   `nb_chunks_pertinents / len(retrieved_chunks)` (ou `0.0` si liste vide).
   Mesure le « bruit » envoyé au LLM.
4. **MRR (Mean Reciprocal Rank)** : récompense le fait d'avoir le bon chunk tout en haut :
   `1 / rang` du premier chunk pertinent (1-indexé : rang 1 -> `1.0`, rang 2 -> `0.5`,
   rang 3 -> `0.333...`, absent -> `0.0`).

À TOI DE CODER (4 petites fonctions pures, validées par `uv run pytest tests/test_eval.py`) :
- Étape 7a : `compute_retrieval_metrics(...)`
- Étape 7b : `check_citations(...)`
- Étape 7c : `compute_ops_metrics(...)`
- Étape 7d : `classify_error_bucket(...)`
"""

from collections.abc import Collection, Sequence
import re
from statistics import mean

from rag_sc26.eval_models import (
    CitationCheck,
    ErrorBucket,
    JudgeResult,
    RetrievalMetrics,
)
from rag_sc26.models import RetrievedChunk


# Regex pour extraire les citations au format [nom_du_fichier.pdf, p. 12]
# Tolère des espaces variables et "p." ou "page".
CITATION_PATTERN = re.compile(r"\[([^,\[\]]+\.pdf)\s*,\s*p(?:age)?\.?\s*(\d+)\]", re.IGNORECASE)


def _resolve_targets(
    expected_source: str,
    expected_page: int | None,
    expected_pages: Sequence[int] | None = None,
    expected_targets: Collection[tuple[str, int]] | None = None,
) -> set[tuple[str, int]]:
    targets: set[tuple[str, int]] = set(expected_targets) if expected_targets is not None else set()
    if expected_pages:
        targets.update((expected_source, p) for p in expected_pages)
    if expected_page is not None:
        targets.add((expected_source, expected_page))
    return targets


def compute_retrieval_metrics(
    retrieved_chunks: list[RetrievedChunk],
    expected_source: str,
    expected_page: int,
    expected_pages: Sequence[int] | None = None,
    expected_targets: Collection[tuple[str, int]] | None = None,
) -> RetrievalMetrics:
    """Calcule Hit, Recall@k, Precision@k et MRR pour une question.

    Un chunk est considéré pertinent si son couple `(chunk.source, chunk.page)`
    appartient aux cibles attendues (page principale, `expected_pages` ou
    `expected_targets` multi-documents).
    """
    if not retrieved_chunks:
        return RetrievalMetrics(hit=False, recall_at_k=0.0, precision_at_k=0.0, mrr=0.0, first_hit_rank=None)

    targets = _resolve_targets(expected_source, expected_page, expected_pages, expected_targets)
    relevant_count = 0
    found_targets: set[tuple[str, int]] = set()
    first_hit_rank = None

    for i, rc in enumerate(retrieved_chunks, start=1):
        pair = (rc.chunk.source, rc.chunk.page)
        if pair in targets:
            relevant_count += 1
            found_targets.add(pair)
            if first_hit_rank is None:
                first_hit_rank = i

    return RetrievalMetrics(
        hit=relevant_count > 0,
        recall_at_k=len(found_targets) / len(targets) if targets else 0.0,
        precision_at_k=relevant_count / len(retrieved_chunks),
        mrr=1.0 / first_hit_rank if first_hit_rank is not None else 0.0,
        first_hit_rank=first_hit_rank,
    )


def check_citations(
    answer: str,
    expected_source: str,
    expected_page: int | None,
    expected_pages: Sequence[int] | None = None,
    expected_targets: Collection[tuple[str, int]] | None = None,
) -> CitationCheck:
    """Extrait les citations `[fichier.pdf, p. X]` de la réponse et vérifie la cible."""
    cited_sources = [(source.strip(), int(page_str)) for source, page_str in CITATION_PATTERN.findall(answer)]
    targets = _resolve_targets(expected_source, expected_page, expected_pages, expected_targets)
    return CitationCheck(
        cited_sources=cited_sources,
        has_citations=len(cited_sources) > 0,
        matches_expected=bool(targets) and any(pair in targets for pair in cited_sources),
    )


def _percentile(sorted_values: list[float], p: float) -> float:
    """Helper fourni : calcule le percentile p (0..100) d'une liste triée."""
    if not sorted_values:
        return 0.0
    idx = (len(sorted_values) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = idx - lo
    return sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac


def compute_ops_metrics(
    latencies_ms: list[float],
    prompt_tokens: list[int | None],
    output_tokens: list[int | None],
) -> dict[str, float]:
    """Agrège les métriques opérationnelles : latence P50/P95 et tokens moyens.

    Clés attendues dans le dictionnaire retourné :
    - `"latency_p50_ms"` : médiane des latences (utilise `_percentile(sorted(latencies_ms), 50)`)
    - `"latency_p95_ms"` : 95e percentile (`_percentile(sorted(latencies_ms), 95)`)
    - `"avg_prompt_tokens"` : moyenne des `prompt_tokens` non-None (0.0 si aucun)
    - `"avg_output_tokens"` : moyenne des `output_tokens` non-None (0.0 si aucun)
    """
    return {
        "latency_p50_ms": _percentile(sorted(latencies_ms), 50),
        "latency_p95_ms": _percentile(sorted(latencies_ms), 95),
        "avg_prompt_tokens": mean(t for t in prompt_tokens if t is not None) if any(t is not None for t in prompt_tokens) else 0.0,
        "avg_output_tokens": mean(t for t in output_tokens if t is not None) if any(t is not None for t in output_tokens) else 0.0,
    }


def classify_error_bucket(
    is_unanswerable: bool,
    retrieval: RetrievalMetrics | None,
    judge: JudgeResult | None,
    faithfulness_threshold: float = 0.7,
    relevance_threshold: float = 0.7,
) -> ErrorBucket:
    """Classe une question en cause racine pour guider les optimisations A/B (#132).

    Arbre de décision (dans cet ordre précis) :
    1. Si `is_unanswerable` :
       - Si `judge` est présent et `judge.correct_abstention is False` -> `"wrong_abstention"`
       - Sinon -> `"ok"`
    2. Si `retrieval` est présent et `not retrieval.hit` :
       - Le retriever n'a même pas trouvé la bonne page -> `"retrieval_miss"`
    3. Si `judge` est présent :
       - Si `judge.faithfulness < faithfulness_threshold` -> `"hallucination"`
       - Si `judge.answer_relevance < relevance_threshold` -> `"generation_error"`
    4. Sinon -> `"ok"`
    """
    # TODO (Étape 7d) : implémenter l'arbre de décision de cause racine

    if is_unanswerable:
        if judge is not None and judge.correct_abstention is False:
            return "wrong_abstention"
        else:
            return "ok"
    if retrieval is not None and not retrieval.hit:
        return "retrieval_miss"
    if judge is not None:
        if judge.faithfulness < faithfulness_threshold:
            return "hallucination"
        if judge.answer_relevance < relevance_threshold:
            return "generation_error"
    return "ok" 
    

if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    from rag_sc26.visualize_eval import visualize_step7

    load_dotenv()
    run_live = "--no-live" not in sys.argv
    live_limit = None if "--all" in sys.argv else 10
    open_browser = "--no-open" not in sys.argv
    visualize_step7(
        compute_retrieval_metrics,
        check_citations,
        compute_ops_metrics,
        classify_error_bucket,
        run_live=run_live,
        live_limit=live_limit,
        open_browser=open_browser,
    )
