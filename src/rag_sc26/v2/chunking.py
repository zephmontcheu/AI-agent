"""Axe 2 (v2) — Chunking par structure Markdown + Contextual Retrieval.

Pourquoi ce levier après v1 ?
- En v1, le Markdown `pymupdf4llm` a fait grimper `Hit Rate@5` (94.5 %) et
  `table_numeric` (100 %), mais le chunking fixe aveugle de 2 400 caractères
  coupe encore au milieu des tableaux et des sections, ce qui a réduit le MRR
  sur `edge_case` et `table_numeric`.
- Ici, on combine deux idées simples et puissantes :
  1. **Chunking par structure** : découper d'abord sur les titres Markdown (`#`,
     `##`, `###`) puis sur les paragraphes (`\\n\\n`), sans couper un bloc tableau
     `|...|` en deux quand il tient dans `max_chars`.
  2. **Contextual Retrieval (léger, sans coût LLM)** : propager le dernier titre
     de section vu dans le document (même s'il était sur la page précédente !)
     et préfixer chaque chunk par :
         `[Document: {source} | Page: {page} | Section: {section}]`
     Ainsi l'embedding sait toujours à quel document et à quelle section
     appartient un paragraphe isolé.

À TOI DE CODER :
1. Suivre `current_section: dict[str, str]` (par `page.source`, valeur par défaut
   `"Introduction"`). Dès qu'une ligne commence par `#` (ex. `re.match(r"^#{1,6}\\s+(.+)", line)`),
   nettoyer les `*` éventuels et mettre à jour `current_section[page.source]`.
2. Découper `page.text` en blocs cohérents (une nouvelle section `#` démarre un
   nouveau bloc ; à l'intérieur d'une section, découper par paragraphes `\\n\\n`
   en regroupant jusqu'à `max_chars` caractères ; si un seul bloc dépasse
   `max_chars`, le redécouper en fenêtre glissante avec `overlap`).
3. Préfixer chaque morceau non vide par :
       f"[Document: {page.source} | Page: {page.page} | Section: {section}]\\n\\n{body}"
4. Retourner une `list[Chunk]` avec `chunk_id = f"{page.source}::p{page.page}::c{idx}"`
   et `chunk_index = idx` (numéroté 0, 1, 2... par page).

Pour exécuter ton code et ouvrir automatiquement le comparateur A/B v1 vs v2 :
    uv run python -m rag_sc26.v2.chunking
"""

import re

from rag_sc26.models import Chunk, DocumentPage

_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$")


def _split_oversized_block(text: str, max_chars: int, overlap: int) -> list[str]:
    """Découpe un bloc dépassant `max_chars` en fenêtre glissante avec `overlap`."""
    if max_chars <= overlap or overlap < 0:
        raise ValueError(f"Paramètres invalides : max_chars={max_chars}, overlap={overlap}")
    step = max_chars - overlap
    slices: list[str] = []
    for start in range(0, len(text), step):
        piece = text[start : start + max_chars].strip()
        if piece:
            slices.append(piece)
        if start + max_chars >= len(text):
            break
    return slices


def _split_section_paragraphs(body: str, max_chars: int, overlap: int) -> list[str]:
    """Regroupe les paragraphes (`\\n\\n`) jusqu'à `max_chars`, avec repli glissant."""
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    pieces: list[str] = []
    buffer: list[str] = []
    buffer_len = 0

    for para in paragraphs:
        if len(para) > max_chars:
            if buffer:
                pieces.append("\n\n".join(buffer))
                buffer, buffer_len = [], 0
            pieces.extend(_split_oversized_block(para, max_chars, overlap))
            continue

        added_len = len(para) if not buffer else len(para) + 2  # +2 pour "\n\n"
        if buffer_len + added_len > max_chars:
            pieces.append("\n\n".join(buffer))
            buffer = [para]
            buffer_len = len(para)
        else:
            buffer.append(para)
            buffer_len += added_len

    if buffer:
        pieces.append("\n\n".join(buffer))
    return pieces


def _split_page_into_sections(
    page: DocumentPage,
    current_section: dict[str, str],
) -> list[tuple[str, str]]:
    """Découpe `page.text` en couples `(section, texte)` en propageant le titre courant."""
    active_section = current_section.get(page.source, "Introduction")
    sections: list[tuple[str, str]] = []
    lines_buf: list[str] = []

    for line in page.text.splitlines():
        match = _HEADING_RE.match(line.strip())
        if match:
            body = "\n".join(lines_buf).strip()
            if body:
                sections.append((active_section, body))
            active_section = match.group(1).replace("*", "").strip() or active_section
            current_section[page.source] = active_section
            lines_buf = [line]
        else:
            lines_buf.append(line)

    body = "\n".join(lines_buf).strip()
    if body:
        sections.append((active_section, body))
    current_section.setdefault(page.source, active_section)
    return sections


def chunk_pages_contextual(
    pages: list[DocumentPage],
    max_chars: int = 1800,
    overlap: int = 200,
) -> list[Chunk]:
    """Découpe les pages Markdown par sections/paragraphes avec préfixe contextuel."""
    chunks: list[Chunk] = []
    current_section: dict[str, str] = {}

    for page in pages:
        page_idx = 0
        for section, sec_body in _split_page_into_sections(page, current_section):
            for piece in _split_section_paragraphs(sec_body, max_chars, overlap):
                prefixed = f"[Document: {page.source} | Page: {page.page} | Section: {section}]\n\n{piece}"
                chunks.append(
                    Chunk(
                        chunk_id=f"{page.source}::p{page.page}::c{page_idx}",
                        source=page.source,
                        page=page.page,
                        chunk_index=page_idx,
                        text=prefixed,
                    )
                )
                page_idx += 1

    return chunks


if __name__ == "__main__":
    import sys

    open_browser = "--no-open" not in sys.argv
    if "--ab" in sys.argv:
        from rag_sc26.v0.chunking import chunk_pages
        from rag_sc26.v1.ingest import load_pdfs_markdown
        from rag_sc26.visualize_ab import visualize_v2_chunking

        visualize_v2_chunking(load_pdfs_markdown, chunk_pages, chunk_pages_contextual, open_browser=open_browser)
    else:
        from rag_sc26.v2.visualize_concept import visualize_v2_concept

        visualize_v2_concept(open_browser=open_browser)
