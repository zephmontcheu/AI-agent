"""Modèles de données partagés entre toutes les briques du RAG.

Pourquoi Pydantic ?
- Garantit que chaque brique (ingestion, chunking, retrieval, génération, trace)
  échange des structures typées et validées.
"""

from pydantic import BaseModel, Field


class DocumentPage(BaseModel):
    """Représente une page brute extraite d'un PDF."""

    source: str  # Nom du fichier PDF (ex: "reglement_sc26.pdf")
    page: int  # Numéro de page (1-indexé, comme affiché au lecteur)
    text: str


class Chunk(BaseModel):
    """Représente un morceau de texte prêt à être indexé."""

    chunk_id: str  # Identifiant unique et déterministe (ex: "reglement.pdf::p3::c0")
    source: str
    page: int
    chunk_index: int
    text: str


class RetrievedChunk(BaseModel):
    """Chunk retourné par la base vectorielle avec son score de similarité."""

    chunk: Chunk
    score: float  # Plus le score est élevé (ou la distance faible), plus c'est pertinent


class GenerationTrace(BaseModel):
    """Journal complet d'une requête pour l'observabilité et le débogage."""

    question: str
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    system_prompt: str
    answer: str
    latency_ms: float
    prompt_tokens: int | None = None
    output_tokens: int | None = None
