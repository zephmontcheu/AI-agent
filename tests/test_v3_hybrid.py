"""Tests unitaires pour l'Axe 3 (v3 — Recherche hybride BM25 + Dense + RRF)."""

from rag_sc26.models import Chunk, RetrievedChunk
from rag_sc26.v3.retrieve import bm25_search, reciprocal_rank_fusion, tokenize


def test_tokenize_preserves_technical_terms_and_numbers() -> None:
    tokens = tokenize("Compte hpc-workspace (UID/GID 1551) sur Debian 13 !")
    assert "hpc-workspace" in tokens
    assert "1551" in tokens
    assert "debian" in tokens


def test_bm25_search_ranks_exact_keyword_chunk_first() -> None:
    corpus = [
        Chunk(chunk_id="a::p1::c0", source="a.pdf", page=1, chunk_index=0, text="Configuration générale du réseau."),
        Chunk(chunk_id="b::p9::c0", source="b.pdf", page=9, chunk_index=0, text="Le compte hpc-workspace possède l'UID/GID 1551."),
        Chunk(chunk_id="c::p3::c0", source="c.pdf", page=3, chunk_index=0, text="Benchmark LLaMA 2 sur 8 GPU H100."),
    ]
    res = bm25_search("Quel est l'UID du compte hpc-workspace ?", corpus, top_k=2)
    assert len(res) >= 1
    assert res[0].chunk.chunk_id == "b::p9::c0"
    assert res[0].score > 0


def test_reciprocal_rank_fusion_boosts_chunk_present_in_both_lists() -> None:
    c1 = Chunk(chunk_id="c1", source="a.pdf", page=1, chunk_index=0, text="Un")
    c2 = Chunk(chunk_id="c2", source="a.pdf", page=2, chunk_index=0, text="Deux")
    c3 = Chunk(chunk_id="c3", source="a.pdf", page=3, chunk_index=0, text="Trois")

    # c2 est #2 dans dense ET #1 dans BM25 -> doit battre c1 (#1 dense seulement) et c3 (#2 BM25 seulement)
    dense = [RetrievedChunk(chunk=c1, score=0.9), RetrievedChunk(chunk=c2, score=0.8)]
    bm25 = [RetrievedChunk(chunk=c2, score=8.5), RetrievedChunk(chunk=c3, score=4.0)]

    fused = reciprocal_rank_fusion(dense, bm25, rrf_k=60, top_k=3)
    assert [r.chunk.chunk_id for r in fused] == ["c2", "c1", "c3"]
    assert fused[0].score > fused[1].score > fused[2].score


def test_tokenize_removes_stopwords() -> None:
    tokens = tokenize("Quels sont les quatre sous-réseaux dans le commutateur ?")
    assert "les" not in tokens
    assert "dans" not in tokens
    assert "le" not in tokens
    assert "sont" not in tokens
    assert "sous-réseaux" in tokens
    assert "commutateur" in tokens


def test_weighted_rrf_prefers_dense_over_bm25_on_tie() -> None:
    c_dense = Chunk(chunk_id="dense_1", source="a.pdf", page=1, chunk_index=0, text="Dense")
    c_bm25 = Chunk(chunk_id="bm25_1", source="a.pdf", page=2, chunk_index=0, text="BM25")

    fused = reciprocal_rank_fusion(
        [RetrievedChunk(chunk=c_dense, score=0.9)],
        [RetrievedChunk(chunk=c_bm25, score=9.0)],
        rrf_k=60,
        top_k=2,
        dense_weight=0.75,
        bm25_weight=0.25,
    )
    assert [r.chunk.chunk_id for r in fused] == ["dense_1", "bm25_1"]
    assert fused[0].score > fused[1].score
