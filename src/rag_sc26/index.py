"""Étape 3 — Embeddings Gemini + Indexation dans ChromaDB.

Pourquoi ChromaDB en local ?
- Base vectorielle persistante sur disque (sans serveur à lancer), avec filtrage
  natif sur les métadonnées (`source`, `page`) qui servira dès la couche Agent (#133).

Pourquoi google-genai ?
- C'est le SDK officiel actuel de Google pour Gemini (`from google import genai`).
- Utilise la variable d'environnement `GEMINI_API_KEY`.

À TOI DE CODER :
1. Créer un client `genai.Client()` et appeler `client.models.embed_content(...)`
   par lots (batchs, ex. 50 textes à la fois) pour obtenir les vecteurs.
   Indice : pour l'indexation, `task_type="RETRIEVAL_DOCUMENT"`.
2. Ouvrir une collection persistante ChromaDB (`chromadb.PersistentClient(path=...)`,
   `get_or_create_collection(name=..., metadata={"hnsw:space": "cosine"})`).
3. Insérer avec `collection.upsert(ids=..., embeddings=..., documents=..., metadatas=...)`
   afin de rendre l'indexation idempotente (relançable sans doublons).

Pour exécuter ton code et ouvrir automatiquement le visualiseur interactif :
    uv run python -m rag_sc26.index
"""

from google import genai
from google.genai import types
import chromadb

from rag_sc26.config import Settings
from rag_sc26.models import Chunk


def embed_texts(
    client: genai.Client,
    texts: list[str],
    model: str,
    task_type: str = "RETRIEVAL_DOCUMENT",
    batch_size: int = 50,
) -> list[list[float]]:
    """Calcule les embeddings d'une liste de textes via l'API Gemini."""
    # TODO (Étape 3a) : appeler client.models.embed_content par lots
    embeddings = []
    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i:i + batch_size]
        result = client.models.embed_content(
            model=model,
            contents=batch_texts,
            config=types.EmbedContentConfig(task_type=task_type)
        )
        embeddings.extend([e.values for e in result.embeddings])
    return embeddings
    raise NotImplementedError("Étape 3a à implémenter dans src/rag_sc26/index.py")


def index_chunks(chunks: list[Chunk], settings: Settings) -> int:

    """Indexe tous les chunks dans ChromaDB et retourne le nombre indexé."""
    # TODO (Étape 3b) : calculer les embeddings puis faire collection.upsert(...)
    client = genai.Client()
    texts = [chunk.text for chunk in chunks]
    embeddings = embed_texts(client, texts, model=settings.embedding_model)
    chroma_client = chromadb.PersistentClient(path=settings.chroma_dir)
    collection = chroma_client.get_or_create_collection(
        name=settings.collection_name,
        metadata={"hnsw:space": "cosine"}
    )
    collection.upsert(
        ids=[chunk.chunk_id for chunk in chunks],
        embeddings=embeddings,
        documents=texts,
        metadatas=[{"source": chunk.source, "page": chunk.page, "chunk_index": chunk.chunk_index} for chunk in chunks]
    )

    return len(chunks)
    raise NotImplementedError("Étape 3b à implémenter dans src/rag_sc26/index.py")
    

if __name__ == "__main__":
    from dotenv import load_dotenv
    from rag_sc26.ingest import load_pdfs
    from rag_sc26.chunking import chunk_pages
    from rag_sc26.visualize import visualize_step3

    load_dotenv()
    visualize_step3(load_pdfs, chunk_pages, index_chunks)
