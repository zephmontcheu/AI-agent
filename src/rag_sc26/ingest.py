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

from collections import Counter
from pathlib import Path
import re
import pymupdf

from rag_sc26.models import DocumentPage

_PAGE_COUNTER_RE = re.compile(r"^(?:page\s+)?(\d+)\s*/\s*(\d+)$", re.IGNORECASE)


def detect_printed_page_offset(doc: pymupdf.Document) -> int:
    """Détecte le décalage (printed - physical) via les compteurs `X / N` en en-tête/pied."""
    offsets: list[int] = []
    total_pages = len(doc)
    for idx in range(total_pages):
        physical = idx + 1
        lines = [ln.strip() for ln in doc[idx].get_text("text").splitlines() if ln.strip()]
        for ln in lines[:3] + lines[-3:]:
            m = _PAGE_COUNTER_RE.match(ln)
            if m:
                printed, total = int(m.group(1)), int(m.group(2))
                if 1 <= printed <= total <= total_pages:
                    offsets.append(printed - physical)
                    break

    if len(offsets) < 2:
        return 0
    most_common_offset, count = Counter(offsets).most_common(1)[0]
    return most_common_offset if count * 2 >= len(offsets) else 0


def load_pdfs(pdfs_dir: Path) -> list[DocumentPage]:
    """Extrait le texte page par page de tous les PDF d'un dossier."""
    pages: list[DocumentPage] = []
    for file in sorted(pdfs_dir.glob("*.pdf")):
        with pymupdf.open(file) as doc:
            offset = detect_printed_page_offset(doc)
            for page_number in range(len(doc)):
                page = doc[page_number]
                text = page.get_text("text").strip()
                if text:  # Ignorer les pages vides
                    pages.append(
                        DocumentPage(
                            source=file.name,
                            page=page_number + 1 + offset,
                            text=text,
                        )
                    )
    return pages


if __name__ == "__main__":
    from rag_sc26.visualize import visualize_step1

    visualize_step1(load_pdfs)
