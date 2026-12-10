"""Étape 2 — Chunking fixe avec recouvrement (overlap).

Pourquoi découper avec overlap ?
- Un chunk trop grand dilue le signal sémantique de l'embedding.
- Un chunk trop petit coupe les phrases et perd le contexte.
- L'overlap (15 %) évite qu'une réponse à cheval sur deux morceaux soit perdue.

À TOI DE CODER :
1. Pour chaque `DocumentPage`, découper `page.text` en fenêtres de taille `chunk_size`
   avec un pas de `step = chunk_size - overlap` (vérifier `chunk_size > overlap >= 0`).
2. Nettoyer chaque morceau (`.strip()`), ignorer les morceaux vides.
3. Construire un `Chunk` avec `chunk_id = f"{page.source}::p{page.page}::c{idx}"`.

Pour exécuter ton code et ouvrir automatiquement le visualiseur interactif :
    uv run python -m rag_sc26.chunking
"""

from rag_sc26.models import Chunk, DocumentPage


def chunk_pages(
    pages: list[DocumentPage],
    chunk_size: int = 2400,
    overlap: int = 360,
) -> list[Chunk]:
    """Découpe les pages en chunks de taille fixe avec recouvrement."""
    chunks = []
    step = chunk_size - overlap
    # TODO (Étape 2) : implémenter le découpage en fenêtres glissantes
    for page in pages:
        idx = 0 ;
        for idx in range(0, len(page.text), step):
            chunk_text = page.text[idx:idx + chunk_size].strip()
            if chunk_text:  # Ignorer les chunks vides
                chunks.append(Chunk(
                    chunk_id=f"{page.source}::p{page.page}::c{idx // step}",
                    source=page.source,
                    page=page.page,
                    chunk_index=idx // step,
                    text=chunk_text
                ))
            if idx + chunk_size >= len(page.text): break
    return chunks
    
    raise NotImplementedError("Étape 2 à implémenter dans src/rag_sc26/chunking.py")


    


if __name__ == "__main__":
    from rag_sc26.v0.ingest import load_pdfs
    from rag_sc26.visualize import visualize_step2

    visualize_step2(load_pdfs, chunk_pages)
