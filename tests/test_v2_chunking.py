"""Tests unitaires pour l'Axe 2 (v2 — Chunking Markdown + Contextual Retrieval)."""

from rag_sc26.models import DocumentPage
from rag_sc26.v2.chunking import chunk_pages_contextual


def test_contextual_chunking_propagates_section_and_adds_prefix() -> None:
    pages = [
        DocumentPage(
            source="doc.pdf",
            page=1,
            text="# **1. Architecture Réseau**\n\nLe routeur tourne sous Debian 13.\n\n## 1.2 Pare-feu\n\nRègles nftables actives.",
        ),
        DocumentPage(
            source="doc.pdf",
            page=2,
            text="Suite des règles de filtrage sur le port trunk sans nouveau titre.",
        ),
    ]

    chunks = chunk_pages_contextual(pages, max_chars=1800, overlap=200)
    assert len(chunks) >= 2
    assert all(c.chunk_id.startswith("doc.pdf::p") for c in chunks)
    assert len({c.chunk_id for c in chunks}) == len(chunks)

    # Le préfixe contextuel doit mentionner le document et la section
    assert "[Document: doc.pdf" in chunks[0].text
    assert "Architecture Réseau" in chunks[0].text

    # La page 2 sans titre doit hériter de la dernière section vue ("1.2 Pare-feu")
    page2_chunks = [c for c in chunks if c.page == 2]
    assert len(page2_chunks) == 1
    assert "1.2 Pare-feu" in page2_chunks[0].text


def test_contextual_chunking_splits_oversized_section() -> None:
    long_text = "# Longue section\n\n" + ("Paragraphe détaillé sur le benchmark SC26. " * 60)
    pages = [DocumentPage(source="bench.pdf", page=5, text=long_text)]

    chunks = chunk_pages_contextual(pages, max_chars=500, overlap=80)
    assert len(chunks) >= 3
    assert all("Longue section" in c.text for c in chunks)
