"""Étape 1 — Ingestion PDF (v0 avec PyMuPDF).

Pourquoi PyMuPDF (`import pymupdf`) pour la baseline v0 ?
- Très rapide, zéro GPU requis, extrait le texte page par page avec le numéro
  de page exact (indispensable pour les citations [fichier, p. X]).
- Limite connue (qu'on mesurera en #132) : gère mal les tableaux complexes et
  la mise en page multi-colonnes.

À TOI DE CODER :
1. Parcourir tous les fichiers `*.pdf` dans `pdfs_dir` (triés par nom).
2. Ouvrir chaque PDF avec `pymupdf.open(pdf_path)`.
3. Pour chaque page (numérotée à partir de 1), extraire le texte (`page.get_text("text")`).
4. Ignorer les pages vides (après `.strip()`), puis retourner une `list[DocumentPage]`.

Pour exécuter ton code et ouvrir automatiquement le visualiseur interactif :
    uv run python -m rag_sc26.ingest
"""

from pathlib import Path
import pymupdf

from rag_sc26.models import DocumentPage


def load_pdfs(pdfs_dir: Path) -> list[DocumentPage]:
    """Extrait le texte page par page de tous les PDF d'un dossier."""
    # TODO (Étape 1) : implémenter l'extraction avec pymupdf.open(...)
    pages = []
    for file in pdfs_dir.glob("*.pdf"):
        doc = pymupdf.open(file)
        for page_number in range(len(doc)):
            page = doc[page_number]
            text = page.get_text("text").strip()
            if text:  # Ignorer les pages vides
                pages.append(DocumentPage(source=file.name, page=page_number + 1, text=text))
    return pages
    raise NotImplementedError("Étape 1 à implémenter dans src/rag_sc26/ingest.py")


if __name__ == "__main__":
    from rag_sc26.visualize import visualize_step1

    visualize_step1(load_pdfs)
