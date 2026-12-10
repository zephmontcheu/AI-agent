"""Étape 4 — Retrieval (recherche sémantique top-k).

Pourquoi un module séparé pour le retrieval ?
- En évaluation (#131), on mesure d'abord le Retrieval SEUL (`Recall@k`, `MRR`)
  indépendamment du LLM générateur.
- En optimisation (#132), on remplacera ou combinera cette fonction avec BM25 + RRF
  et un reranker sans casser le reste du pipeline.

À TOI DE CODER :
1. Calculer l'embedding de `question` avec `task_type="RETRIEVAL_QUERY"` (important :
   Gemini distingue l'embedding de document et l'embedding de requête !).
2. Interroger ChromaDB avec `collection.query(query_embeddings=[...], n_results=top_k,
   include=["documents", "metadatas", "distances"])`.
3. Convertir `distance` cosinus en score de similarité (`score = 1.0 - distance`)
   et retourner une `list[RetrievedChunk]`.
   (Astuce : `chunk_index` peut être extrait de `chunk_id` ou mis à `0` si absent des métadonnées.)

Pour exécuter ton code et ouvrir automatiquement le visualiseur interactif :
    uv run python -m rag_sc26.retrieve
    # ou avec ta propre question :
    uv run python -m rag_sc26.retrieve "Ta question sur SC26 ?"
"""

from google import genai
import chromadb

from rag_sc26.config import Settings
from rag_sc26.v0.index import embed_texts
from rag_sc26.models import Chunk, RetrievedChunk


def retrieve(question: str, settings: Settings, top_k: int | None = None) -> list[RetrievedChunk]:
    """Retourne les `top_k` chunks les plus proches de la question."""
    # TODO (Étape 4) : embedder la question (RETRIEVAL_QUERY) puis requêter ChromaDB
    client = genai.Client()
    question_embedding = embed_texts(client, [question], model=settings.embedding_model, task_type="RETRIEVAL_QUERY")[0]
    chroma_client = chromadb.PersistentClient(path=settings.chroma_dir)
    collection = chroma_client.get_or_create_collection(
        name=settings.collection_name,
        metadata={"hnsw:space": "cosine"}
    )
    collection_results = collection.query(
        query_embeddings=[question_embedding],
        n_results=top_k or settings.top_k,
        include=["documents", "metadatas", "distances"]
    )
    retrieved_chunks = []
    for cid, doc, meta, dist in zip(
    collection_results["ids"][0],
    collection_results["documents"][0],
    collection_results["metadatas"][0],
    collection_results["distances"][0],
):
      score = 1.0 - dist  # Convertir la distance cosinus en score de similarité
      retrieved_chunks.append(
        RetrievedChunk(
            chunk=Chunk(
                chunk_id=cid,
                source=meta.get("source", ""),
                page=meta.get("page", 0),
                chunk_index=meta.get("chunk_index", 0),
                text=doc,
            ),
            score=score,
        )
      )
    return retrieved_chunks
    raise NotImplementedError("Étape 4 à implémenter dans src/rag_sc26/retrieve.py")


if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    from rag_sc26.visualize import visualize_step4

    load_dotenv()
    custom_q = " ".join(sys.argv[1:]).strip() or None
    visualize_step4(retrieve, custom_question=custom_q)
