"""Axe 3 (v3) — Recherche hybride (BM25 lexical + Dense vectoriel) avec fusion RRF.

Pourquoi ce levier après v2 ?
- En v2, le chunking Markdown + Contextual Retrieval a boosté le MRR (0.846),
  la Precision@5 (42.2 %) et divisé les tokens d'entrée par 2 (3346 -> 1731).
- En revanche, les 4 misses restants (#2 `UID/GID 1551` / `hpc-workspace`,
  #28 `seuils de coloration` / `680 Go`, #42 `orphelin`, #22 `sous-réseaux`)
  contiennent des **mots-clés techniques exacts** où la recherche dense seule
  peut hésiter.
- Solution : combiner deux moteurs complémentaires sur la MÊME collection `sc26_v2` :
  1. **Dense (ChromaDB + Gemini)** : excelle sur le sens, les paraphrases et le multilingue.
  2. **BM25 (`rank_bm25.BM25Okapi`)** : excelle sur les identifiants exacts, chiffres,
     noms de commandes (`hpc-workspace`, `1551`, `680`, `posix_fadvise`, `ccapi`).
  3. **Fusion RRF (Reciprocal Rank Fusion)** : fusionne les deux classements
     indépendamment de leurs échelles de scores :
         score_RRF(d) = 1 / (rrf_k + rang_dense(d)) + 1 / (rrf_k + rang_bm25(d))
     avec `rrf_k = 60` (constante standard de Cormack et al., 2009).

À TOI DE CODER (4 petites fonctions très claires) :
1. `tokenize(text)` : passer en minuscules et extraire les mots/nombres
   (ex. `re.findall(r"[a-z0-9àâäéèêëïîôöùûüç_-]+", text.lower())`).
2. `bm25_search(question, corpus_chunks, top_k)` : construire `BM25Okapi`,
   calculer `bm25.get_scores(tokenize(question))`, trier par score décroissant
   et retourner les `top_k` meilleurs `RetrievedChunk` (avec score > 0).
3. `reciprocal_rank_fusion(dense_results, bm25_results, rrf_k=60, top_k=5)` :
   pour chaque liste (rangs 1..N), additionner `1.0 / (rrf_k + rank)` par
   `chunk_id`, trier par score RRF décroissant et retourner les `top_k` premiers.
4. `retrieve_hybrid(question, settings, top_k=None)` :
   - récupérer `dense_results = retrieve(question, settings, top_k=settings.candidate_k)`
   - charger les chunks du corpus depuis ChromaDB (`collection.get(include=["documents", "metadatas"])`)
   - lancer `bm25_results = bm25_search(question, corpus_chunks, top_k=settings.candidate_k)`
   - fusionner via `reciprocal_rank_fusion(dense_results, bm25_results, rrf_k=settings.rrf_k, top_k=k)`.

Pour exécuter ton code et ouvrir automatiquement le comparateur A/B v2 vs v3 :
    uv run python -m rag_sc26.v3.retrieve
"""

import re
import chromadb
from rank_bm25 import BM25Okapi
from collections import defaultdict

from rag_sc26.config import BaseSettings
from rag_sc26.models import Chunk, RetrievedChunk
from rag_sc26.v0.retrieve import retrieve

_TOKEN_RE = re.compile(r"[a-z0-9àâäéèêëïîôöùûüç_-]+")

STOPWORDS = {"le", "la", "les", "un", "une", "des", "de", "du", "d", "l", "et", "ou", "en", "dans", "sur",
            "pour", "par", "avec", "sans", "est", "sont", "qui", "que", "quoi", "quel", "quels", "quelle", "quelles",     
            "comment", "il", "elle", "ils", "elles", "ce", "ces", "au", "aux", "à", "a", "se", "ne", "pas",
            "plus", "the", "of", "and", "to", "in", "for", "on", "is", "are", "with", "by", "as", "an", "or"} 
def tokenize(text: str) -> list[str]:

    """Découpe un texte en tokens normalisés pour BM25 (garde chiffres et termes techniques)."""
    tokens = [m.group(0) for m in _TOKEN_RE.finditer(text.lower()) if m.group(0) not in STOPWORDS]
    # TODO (v3a) : normaliser en minuscules et extraire les tokens avec _TOKEN_RE
    return tokens


def bm25_search(
    question: str,
    corpus_chunks: list[Chunk],
    top_k: int = 20,
) -> list[RetrievedChunk]:
    """Recherche lexicale BM25 sur la liste des chunks du corpus."""
    # TODO (v3b) : construire BM25Okapi, scorer `question` et retourner les top_k RetrievedChunk
    BM25 = BM25Okapi([tokenize(chunk.text) for chunk in corpus_chunks])
    scores = BM25.get_scores(tokenize(question))
    bm25_results =[]
    for chunk, score in zip(corpus_chunks, scores):
        if score > 0:
            bm25_results.append(RetrievedChunk(
                chunk=chunk,
                score=score
            ))
    bm25_results.sort(key=lambda x: x.score, reverse=True)
    return bm25_results[:top_k]
    



def reciprocal_rank_fusion(
    dense_results: list[RetrievedChunk],
    bm25_results: list[RetrievedChunk],
    rrf_k: int = 60,
    top_k: int = 5,
    dense_weight: float = 1.0,
    bm25_weight: float = 1.0,
) -> list[RetrievedChunk]:
    """Fusionne les classements Dense et BM25 via Reciprocal Rank Fusion (RRF)."""
    # TODO (v3c) : additionner 1 / (rrf_k + rank) pour chaque chunk_id et retourner top_k
    combined_results = []
    final_scores = defaultdict(float)
    chunk_by_id : dict[str, Chunk] = {}
    for  rank , result in enumerate(dense_results, start=1):
        final_scores[result.chunk.chunk_id] += dense_weight / (rrf_k + rank)
        chunk_by_id[result.chunk.chunk_id] = result.chunk
    for rank, result in enumerate(bm25_results, start=1):
        final_scores[result.chunk.chunk_id] += bm25_weight / (rrf_k + rank)
        chunk_by_id[result.chunk.chunk_id] = result.chunk
    combined_results = [RetrievedChunk(chunk=chunk_by_id[chunk_id], score=score) for chunk_id, score in final_scores.items()]
    combined_results.sort(key=lambda x: x.score, reverse=True)
    return combined_results[:top_k]


def load_corpus_from_chroma(settings: BaseSettings) -> list[Chunk]:
    """Helper fourni : relit tous les chunks stockés dans la collection ChromaDB."""
    chroma_client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    collection = chroma_client.get_collection(name=settings.collection_name)
    raw = collection.get(include=["documents", "metadatas"])
    ids = raw.get("ids") or []
    docs = raw.get("documents") or []
    metas = raw.get("metadatas") or []

    chunks: list[Chunk] = []
    for cid, doc, meta in zip(ids, docs, metas):
        m = meta if isinstance(meta, dict) else {}
        chunks.append(
            Chunk(
                chunk_id=cid,
                source=str(m.get("source", "")),
                page=int(m.get("page", 0)),
                chunk_index=int(m.get("chunk_index", 0)),
                text=doc or "",
            )
        )
    return chunks


def retrieve_hybrid(
    question: str,
    settings: BaseSettings,
    top_k: int | None = None,
) -> list[RetrievedChunk]:
    """Pipeline de retrieval hybride : Dense top-20 + BM25 top-20 -> RRF top-k."""
    # TODO (v3d) : combiner retrieve() + load_corpus_from_chroma() + bm25_search() + reciprocal_rank_fusion()
    dense_results = retrieve(question, settings, top_k=settings.candidate_k)
    corpus_chunks = load_corpus_from_chroma(settings)
    bm25_results = bm25_search(question, corpus_chunks, top_k=settings.candidate_k)
    return reciprocal_rank_fusion(dense_results, bm25_results, rrf_k=settings.rrf_k, top_k=top_k or settings.top_k, dense_weight=settings.dense_weight, bm25_weight=settings.bm25_weight)
    raise NotImplementedError("Axe 3 (v3d) à implémenter dans src/rag_sc26/v3/retrieve.py")


if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    from rag_sc26.visualize_ab import visualize_v3_retrieval

    load_dotenv()
    open_browser = "--no-open" not in sys.argv
    visualize_v3_retrieval(retrieve, retrieve_hybrid, open_browser=open_browser)
