"""Configurations spécifiques à chaque version A/B (v0, v1, v2, v3, v3b, v4a, v4b, ...).

Chaque classe hérite de la version validée précédente et ne modifie que le
levier testé sur son axe d'optimisation.
"""

from rag_sc26.config.base import BaseSettings


class V0Settings(BaseSettings):
    """Baseline v0 — Extraction PyMuPDF brute, chunking fixe, dense retrieval."""

    version: str = "v0"
    collection_name: str = "sc26_v0"
    parser: str = "raw"
    chunking_strategy: str = "fixed"
    retrieval_strategy: str = "dense"


class V1Settings(V0Settings):
    """Axe 1 (v1) — Parsing PDF structuré en Markdown (`pymupdf4llm`)."""

    version: str = "v1"
    collection_name: str = "sc26_v1"
    parser: str = "markdown"


class V2Settings(V1Settings):
    """Axe 2 (v2) — Chunking par sections Markdown + préfixe contextuel (Contextual Retrieval)."""

    version: str = "v2"
    collection_name: str = "sc26_v2"
    chunking_strategy: str = "markdown_contextual"
    chunk_size_chars: int = 1800
    chunk_overlap_chars: int = 200


class V3Settings(V2Settings):
    """Axe 3 (v3) — Recherche hybride BM25 + Dense avec fusion RRF 50/50 (non retenue)."""

    version: str = "v3"
    collection_name: str = "sc26_v2"
    retrieval_strategy: str = "hybrid_rrf"
    candidate_k: int = 20
    rrf_k: int = 60
    dense_weight: float = 1.0
    bm25_weight: float = 1.0


class V3bSettings(V3Settings):
    """Axe 3b (v3b) — Hybride corrigé : stop-words FR/EN + RRF pondéré 75/25 (non retenue)."""

    version: str = "v3b"
    dense_weight: float = 0.75
    bm25_weight: float = 0.25


class V4aSettings(V2Settings):
    """Axe 4a (v4a) — Reranking Cross-Encoder local ONNX multilingue (FlashRank) sur top-20 Dense v2."""

    version: str = "v4a"
    collection_name: str = "sc26_v2"  # Réutilise sc26_v2 : zéro ré-indexation !
    retrieval_strategy: str = "dense"
    reranker_strategy: str = "flashrank"
    reranker_model: str = "ms-marco-MultiBERT-L-12"
    candidate_k: int = 20


class V4bSettings(V2Settings):
    """Axe 4b (v4b) — Reranking listwise via Gemini (JSON structuré) sur top-20 Dense v2."""

    version: str = "v4b"
    collection_name: str = "sc26_v2"  # Réutilise sc26_v2 : zéro ré-indexation !
    retrieval_strategy: str = "dense"
    reranker_strategy: str = "gemini"
    reranker_model: str = "gemini-3.8-flash"
    candidate_k: int = 20


class V5Settings(V4bSettings):
    """Axe 5 (v5) — Prompt système affiné (citations strictes 1 page/crochet) + temperature=0.0 sur v4b."""

    version: str = "v5"
    generation_strategy: str = "strict_citations"
    temperature: float = 0.0


VERSIONS: dict[str, type[BaseSettings]] = {
    "v0": V0Settings,
    "v1": V1Settings,
    "v2": V2Settings,
    "v3": V3Settings,
    "v3b": V3bSettings,
    "v4a": V4aSettings,
    "v4b": V4bSettings,
    "v5": V5Settings,
}


def get_settings(version: str = "v0") -> BaseSettings:
    """Retourne la configuration typée pour une version donnée (`v0`..`v4b`)."""
    cls = VERSIONS.get(version)
    if cls is None:
        return BaseSettings(version=version, collection_name=f"sc26_{version}")
    return cls()
