"""Axe 1 (v1) — Parsing PDF structuré en Markdown avec `pymupdf4llm`.

Pourquoi tester `pymupdf4llm` face à `PyMuPDF` brut (v0) ?
- En v0, `page.get_text("text")` aplatit les tableaux en lignes séparées et perd
  la hiérarchie des titres (ex. la question #28 `table_numeric` sur les seuils
  de coloration p. 13 de ClusterCockpit).
- `pymupdf4llm.to_markdown(doc, page_chunks=True)` convertit chaque page en
  Markdown propre : titres `#`, `##`, listes, blocs de code et tableaux `| col |`.
- Règle A/B : on garde EXACTEMENT le même alignement de numéros de page que v0
  (`detect_printed_page_offset(doc)`), le même chunking, les mêmes embeddings et
  le même prompt pour isoler l'effet pur du parsing !

À TOI DE CODER :
1. Parcourir `sorted(pdfs_dir.glob("*.pdf"))`.
2. Ouvrir chaque PDF avec `with pymupdf.open(file) as doc:` et calculer
   `offset = detect_printed_page_offset(doc)`.
3. Appeler `md_pages = pymupdf4llm.to_markdown(doc, page_chunks=True)` :
   cela renvoie une liste de dictionnaires (un par page physique), où le texte
   Markdown est dans `item.get("text", "")`.
4. Pour chaque `(page_number, item)` via `enumerate(md_pages)`, nettoyer
   `text = (item.get("text") or "").strip()`, ignorer les pages vides, et créer
   `DocumentPage(source=file.name, page=page_number + 1 + offset, text=text)`.

Pour exécuter ton code et ouvrir automatiquement le comparateur A/B v0 vs v1 :
    uv run python -m rag_sc26.v1.ingest
"""

from pathlib import Path
import pymupdf
import pymupdf4llm

from rag_sc26.models import DocumentPage
from rag_sc26.v0.ingest import detect_printed_page_offset


def load_pdfs_markdown(pdfs_dir: Path) -> list[DocumentPage]:
    """Extrait chaque page des PDF en Markdown structuré (titres + tableaux)."""
    pages= []
    for file in sorted(pdfs_dir.glob("*.pdf")):
        with pymupdf.open(file) as doc:
            offset = detect_printed_page_offset(doc)
            md_pages = pymupdf4llm.to_markdown(doc, page_chunks=True)
            for page_number, item in enumerate(md_pages):
                text = (item.get("text") or "").strip()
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
    import sys

    open_browser = "--no-open" not in sys.argv
    if "--ab" in sys.argv:
        from rag_sc26.v0.ingest import load_pdfs
        from rag_sc26.visualize_ab import visualize_v1_parsing

        visualize_v1_parsing(load_pdfs, load_pdfs_markdown, open_browser=open_browser)
    else:
        from rag_sc26.v1.visualize_concept import visualize_v1_concept

        visualize_v1_concept(open_browser=open_browser)
