"""Tests unitaires de validation pour les étapes 1, 2 et 5a.

Lance `uv run pytest` au fur et à mesure de ton avancement.
Les tests échoueront avec `NotImplementedError` tant que tu n'as pas codé l'étape.
"""

from pathlib import Path
import fitz

from rag_sc26.models import Chunk, DocumentPage, RetrievedChunk
from rag_sc26.ingest import load_pdfs
from rag_sc26.chunking import chunk_pages
from rag_sc26.generate import format_context


def test_load_pdfs_extracts_pages_and_skips_empty(tmp_path: Path) -> None:
    pdf_path = tmp_path / "demo.pdf"
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Page 1 contenu SC26")
    doc.new_page()  # Page 2 vide -> doit être ignorée
    p3 = doc.new_page()
    p3.insert_text((72, 72), "Page 3 autre contenu")
    doc.save(pdf_path)
    doc.close()

    pages = load_pdfs(tmp_path)
    assert len(pages) == 2
    assert pages[0].source == "demo.pdf"
    assert pages[0].page == 1
    assert "SC26" in pages[0].text
    assert pages[1].page == 3


def test_chunk_pages_with_overlap() -> None:
    pages = [DocumentPage(source="a.pdf", page=2, text="0123456789" * 3)]  # 30 chars
    chunks = chunk_pages(pages, chunk_size=12, overlap=2)

    assert len(chunks) >= 3
    assert chunks[0].chunk_id == "a.pdf::p2::c0"
    assert chunks[0].text == "012345678901"
    # L'overlap de 2 caractères fait démarrer le 2e chunk à l'index 10 ("01...")
    assert chunks[1].text.startswith("01")


def test_format_context_includes_source_and_page() -> None:
    rc = RetrievedChunk(
        chunk=Chunk(
            chunk_id="doc.pdf::p4::c0",
            source="doc.pdf",
            page=4,
            chunk_index=0,
            text="Règle importante SC26.",
        ),
        score=0.91,
    )
    ctx = format_context([rc])
    assert "doc.pdf" in ctx
    assert "4" in ctx
    assert "Règle importante SC26." in ctx
