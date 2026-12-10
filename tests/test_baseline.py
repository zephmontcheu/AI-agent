"""Tests unitaires de validation pour les étapes 1, 2 et 5a.

Lance `uv run pytest` au fur et à mesure de ton avancement.
Les tests échoueront avec `NotImplementedError` tant que tu n'as pas codé l'étape.
"""

from pathlib import Path
import fitz
import pytest

from rag_sc26.models import Chunk, DocumentPage, RetrievedChunk
from rag_sc26.v0.ingest import load_pdfs
from rag_sc26.v0.chunking import chunk_pages
from rag_sc26.v0.generate import format_context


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


def test_load_pdfs_printed_page_offset_with_cover(tmp_path: Path) -> None:
    pdf_path = tmp_path / "with_cover.pdf"
    doc = fitz.open()
    p0 = doc.new_page()
    p0.insert_text((72, 72), "Page de couverture")
    for n in range(1, 4):
        p = doc.new_page()
        p.insert_text((72, 72), f"Contenu page {n}\n{n} / 3")
    doc.save(pdf_path)
    doc.close()

    pages = load_pdfs(tmp_path)
    assert [p.page for p in pages] == [0, 1, 2, 3]
    chunks = chunk_pages(pages, chunk_size=2400, overlap=360)
    chunk_ids = [c.chunk_id for c in chunks]
    assert len(chunk_ids) == len(set(chunk_ids))


def test_load_pdfs_real_corpus_printed_pages() -> None:
    pdfs_dir = Path("data/pdfs")
    if not pdfs_dir.exists():
        pytest.skip("data/pdfs not present")

    pages = load_pdfs(pdfs_dir)
    pairs = [(p.source, p.page) for p in pages]
    assert len(pairs) == len(set(pairs))

    by_source: dict[str, dict[int, str]] = {}
    for p in pages:
        by_source.setdefault(p.source, {})[p.page] = p.text

    assert sorted(by_source["DOCUMENTATION-HPC-WORKSPACE.pdf"]) == list(range(0, 59))
    assert "1 / 58" in by_source["DOCUMENTATION-HPC-WORKSPACE.pdf"][1]
    assert "58 / 58" in by_source["DOCUMENTATION-HPC-WORKSPACE.pdf"][58]
    assert sorted(by_source["DOCUMENTATION-CLUSTERCOCKPIT.pdf"]) == list(range(1, 72))
    assert sorted(by_source["DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf"]) == list(range(1, 45))
    assert sorted(by_source["SCC26_Final_Hardware_Architecture__Edit_.pdf"]) == [1, 2]
