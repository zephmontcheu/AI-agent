"""Configuration commune partagée entre toutes les versions (v0, v1, ..., v5).

Pourquoi séparer `base.py` et `versions.py` ?
- Toutes les valeurs invariantes (chemins, modèles Gemini, top_k, température)
  vivent ici en un seul endroit.
- Chaque version (`V0Settings`, `V1Settings`...) ne surcharge QUE le levier
  qu'elle teste en A/B, ce qui rend les différences immédiatement lisibles.
"""

from pathlib import Path
from pydantic import BaseModel


ROOT_DIR = Path(__file__).resolve().parents[3]


class BaseSettings(BaseModel):
    """Paramètres communs à toutes les versions du pipeline RAG SC26."""

    # Chemins partagés
    pdfs_dir: Path = ROOT_DIR / "data" / "pdfs"
    golden_dataset_path: Path = ROOT_DIR / "data" / "rag-evaluation-dataset.json"
    chroma_dir: Path = ROOT_DIR / "chroma_db"
    traces_dir: Path = ROOT_DIR / "traces"
    reports_dir: Path = ROOT_DIR / "reports"

    # Modèles Gemini (Google AI Studio)
    embedding_model: str = "gemini-embedding-001"
    generation_model: str = "gemini-3.8-flash"
    judge_model: str = "gemini-3.8-flash"

    # Chunking par défaut (~600 tokens, 15 % d'overlap)
    chunk_size_chars: int = 2400
    chunk_overlap_chars: int = 360

    # Retrieval & Génération par défaut
    top_k: int = 5
    temperature: float = 0.1

    # Identifiant de version et collection ChromaDB (surchargés par chaque version)
    version: str = "v0"
    collection_name: str = "sc26_v0"
    parser: str = "raw"
    chunking_strategy: str = "fixed"
    retrieval_strategy: str = "dense"
    candidate_k: int = 20
    rrf_k: int = 60
    dense_weight: float = 1.0
    bm25_weight: float = 1.0
    reranker_strategy: str = "none"  # "none" | "flashrank" | "gemini"
    reranker_model: str = "ms-marco-MultiBERT-L-12"
    generation_strategy: str = "baseline"  # "baseline" | "strict_citations"
