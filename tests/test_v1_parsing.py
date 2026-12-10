"""Tests unitaires pour l'Axe 1 (v1 — Parsing PDF Markdown)."""

from pathlib import Path
import pymupdf

from rag_sc26.v1.ingest import load_pdfs_markdown


def test_load_pdfs_markdown_extracts_non_empty_pages(tmp_path: Path) -> None:
    pdf_path = tmp_path / "demo_v1.pdf"
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Titre SC26\nContenu de la page 1")
    doc.new_page()  # Page 2 vide -> doit être ignorée
    p3 = doc.new_page()
    p3.insert_text((72, 72), "Page 3 autre texte")
    doc.save(pdf_path)
    doc.close()

    pages = load_pdfs_markdown(tmp_path)
    assert len(pages) == 2
    assert pages[0].source == "demo_v1.pdf"
    assert pages[0].page == 1
    assert "SC26" in pages[0].text
    assert pages[1].page == 3
