"""Tests unitaires pour l'Axe 4 (v4a FlashRank & v4b Gemini Listwise Reranker)."""

from types import SimpleNamespace
from rag_sc26.models import Chunk, RetrievedChunk
from rag_sc26.v4.rerank import rerank_flashrank, rerank_gemini


def _make_candidates() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk=Chunk(chunk_id="c0", source="a.pdf", page=1, chunk_index=0, text="Introduction générale au cluster."),
            score=0.88,
        ),
        RetrievedChunk(
            chunk=Chunk(chunk_id="c1", source="b.pdf", page=13, chunk_index=0, text="Seuils de coloration mémoire : normal 453 Go, caution 604 Go, alerte 680 Go sur 755 Go."),
            score=0.79,
        ),
        RetrievedChunk(
            chunk=Chunk(chunk_id="c2", source="c.pdf", page=9, chunk_index=0, text="Le compte technique hpc-workspace utilise UID/GID 1551."),
            score=0.75,
        ),
    ]


def test_rerank_gemini_reorders_candidates_and_handles_dedup() -> None:
    candidates = _make_candidates()

    class _FakeModels:
        def generate_content(self, **kwargs):
            # Gemini choisit c1 en premier, puis c2 (et duplique/met un indice hors borne pour tester la robustesse)
            return SimpleNamespace(text='{"selected_indices": [1, 1, 99, 2]}')

    fake_client = SimpleNamespace(models=_FakeModels())
    ranked = rerank_gemini(
        "Quels sont les seuils de coloration mémoire ?",
        candidates,
        top_k=2,
        client=fake_client,  # type: ignore[arg-type]
    )
    assert [r.chunk.chunk_id for r in ranked] == ["c1", "c2"]


def test_rerank_flashrank_promotes_exact_answer_chunk() -> None:
    candidates = _make_candidates()
    ranked = rerank_flashrank(
        "Quel est l'UID/GID du compte technique hpc-workspace ?",
        candidates,
        model_name="ms-marco-MultiBERT-L-12",
        top_k=2,
    )
    assert len(ranked) == 2
    assert ranked[0].chunk.chunk_id == "c2"
    assert ranked[0].score >= ranked[1].score
