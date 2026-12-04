"""Configuration centralisée du pipeline RAG SC26.

Pourquoi centraliser ici ?
- Pour comparer proprement v0 -> v5 (A/B testing), on doit pouvoir changer un seul
  paramètre (taille de chunk, modèle, top_k) sans toucher au reste du code.
"""

from pathlib import Path
from pydantic import BaseModel


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    """Paramètres par défaut de la baseline v0."""

    # Chemins
    pdfs_dir: Path = ROOT_DIR / "data" / "pdfs"
    golden_dataset_path: Path = ROOT_DIR / "data" / "rag-evaluation-dataset.json"
    chroma_dir: Path = ROOT_DIR / "chroma_db"
    traces_dir: Path = ROOT_DIR / "traces"
    reports_dir: Path = ROOT_DIR / "reports"
    collection_name: str = "sc26_v0"

    # Modèles Gemini (Google AI Studio)
    # - gemini-embedding-001 : modèle d'embeddings Gemini
    # - gemini-3.8-flash : rapide et économique pour la génération et l'itération
    embedding_model: str = "gemini-embedding-001"
    generation_model: str = "gemini-3.8-flash"
    judge_model: str = "gemini-3.8-flash"

    # Chunking v0 (découpage fixe en caractères ~ 500-800 tokens, ~15% overlap)
    # Règle empirique : 1 token ≈ 4 caractères en anglais/français.
    chunk_size_chars: int = 2400  # ~600 tokens
    chunk_overlap_chars: int = 360  # 15 % d'overlap

    # Retrieval & Génération
    top_k: int = 5
    temperature: float = 0.1  # Basse température = réponses factuelles et reproductibles
