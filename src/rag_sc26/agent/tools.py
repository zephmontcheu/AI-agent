"""Partie 1 (#133) — Les 4 outils dédiés de l'Agent IA SC26 (Tool Calling).

Pourquoi donner plusieurs outils à l'agent plutôt qu'un seul `retrieve()` ?
- Un RAG classique fait toujours 1 seule recherche fixe, même si la question
  nécessite de comparer deux PDF (#10), de lire la page suivante (#42), ou de
  calculer un ratio de speedup (ex. 32.22 / 16.19).
- Avec le **Tool Calling**, le LLM choisit dynamiquement quel(s) outil(s)
  appeler et peut affiner sa recherche si le premier essai ne suffit pas.

À TOI DE CODER (4 fonctions outils propres et sûres) :
1. `list_documents(settings)` :
   - Interroger ChromaDB (`collection.get(include=["metadatas"])`) et retourner
     une chaîne lisible listant chaque `source` unique, son nombre de chunks et
     la plage de pages `[min..max]`.
2. `search_docs(query, settings, source_doc=None, top_k=5)` :
   - Si `source_doc` est fourni, filtrer ChromaDB avec `where={"source": source_doc}`
     (ou filtrer les candidats) et appliquer le reranking `v4b` (`rerank_gemini`)
     quand il y a plus de `top_k` candidats !
   - Formater la sortie avec `[Source: {source}, p. {page}]\n{text}` (comme `format_context`).
3. `read_adjacent_pages(source_doc, page, settings, window=1)` :
   - Récupérer dans ChromaDB tous les chunks de `source_doc` dont la `page` est
     dans `[page - window, page + window]`, triés par `(page, chunk_index)`.
   - Permet à l'agent d'explorer le contexte voisin quand un paragraphe déborde !
4. `calculate(expression)` :
   - Évaluer une expression arithmétique simple (`+`, `-`, `*`, `/`, `**`, `()`)
     **SANS `eval()`** (en utilisant `ast.parse(..., mode="eval")` avec une liste
     blanche stricte d'opérateurs) pour empêcher toute exécution de code arbitraire !

Pour tester tes 4 outils rapidement :
    uv run pytest tests/test_agent.py -k tools
"""

from __future__ import annotations

import ast
import operator
import chromadb
import json
from collections import defaultdict

from google import genai
from rag_sc26.v0.index import embed_texts
from rag_sc26.config import BaseSettings, V5Settings
from rag_sc26.models import Chunk, RetrievedChunk

_SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}
_SAFE_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_MAX_EXPONENT = 100


def calculate(expression: str) -> str:
    """Évalue une expression arithmétique de manière sécurisée (AST, sans eval)."""
    # TODO (133-1a) : parser avec ast.parse(expression, mode="eval") et évaluer récursivement
    evaluation = ast.parse(expression, mode="eval")

    def _eval(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)

        if isinstance(node, ast.Constant):
            # En Python, bool hérite de int : on l'exclut explicitement
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return node.value
            raise ValueError(f"Constante non autorisée : {node.value!r}")

        if isinstance(node, ast.BinOp):
            op_type = type(node.op)
            if op_type not in _SAFE_BINOPS:
                raise ValueError(f"Opérateur binaire non autorisé : {op_type.__name__}")
            left = _eval(node.left)
            right = _eval(node.right)
            if op_type is ast.Pow and abs(right) > _MAX_EXPONENT:
                raise ValueError(f"Exposant trop grand (max {_MAX_EXPONENT}) : {right}")
            return _SAFE_BINOPS[op_type](left, right)

        if isinstance(node, ast.UnaryOp):
            op_type = type(node.op)
            if op_type not in _SAFE_UNARYOPS:
                raise ValueError(f"Opérateur unaire non autorisé : {op_type.__name__}")
            return _SAFE_UNARYOPS[op_type](_eval(node.operand))

        raise ValueError(f"Expression non autorisée : {type(node).__name__}")

    result = _eval(evaluation)
    return str(result)
    # uniquement ast.Constant (int/float), ast.BinOp (_SAFE_BINOPS) et ast.UnaryOp (_SAFE_UNARYOPS).
    raise NotImplementedError("133-1a : implémenter calculate() dans src/rag_sc26/agent/tools.py")


def list_documents(settings: BaseSettings | None = None) -> str:
    """Liste les documents PDF indexés dans ChromaDB (nom, nb chunks, plage de pages)."""
    settings = settings or V5Settings()
    # TODO (133-1b) : lire les métadonnées depuis ChromaDB et résumer chaque source
    client = chromadb.PersistentClient(path= str(settings.chroma_dir))
    
    collection = client.get_collection(settings.collection_name)
    data = collection.get(include=["metadatas"], )
    metadatas = data.get("metadatas") or []

    if not metadatas:
        return "Aucun document indexé."

    docs: dict[str, list[int]] = defaultdict(list)
    for meta in metadatas:
        if not meta:
            continue
        source = meta.get("source", "inconnu")
        docs[source].append(meta.get("page"))
   
    
    
    lines = []
    for source in sorted(docs):
        nb_chunks = len(docs[source])
        pages = [p for p in docs[source] if p is not None]
        if pages:
            page_range = f"[{min(pages)}..{max(pages)}]"
        else:
            page_range = " pages inconnues"
        lines.append(f"- {source} : {nb_chunks} chunks, {page_range}")
    
    return "\n".join(lines)

def read_adjacent_pages(
    source_doc: str,
    page: int,
    settings: BaseSettings | None = None,
    window: int = 1,
) -> str:
    """Lit les chunks des pages [page - window .. page + window] d'un document donné."""
    # TODO (133-1c) : requêter ChromaDB avec where={"source": source_doc}, filtrer les pages et formater
    settings = settings or V5Settings()
    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    collection = client.get_collection(settings.collection_name)
    data = collection.get(
    where={
        "$and": [
            {"source": source_doc},
            {"page": {"$gte": page - window}},
            {"page": {"$lte": page + window}},
        ]
    },
    include=["documents", "metadatas"],
    )

    texts = data.get("documents", [])
    metadatas = data.get("metadatas", [])
    items = [
        (text, meta)
        for text, meta in zip(texts, metadatas)
        if text and meta
    ]
    if not items:
        return f"Aucun extrait trouvé pour '{source_doc}' (pages {page - window}..{page + window})."

    items.sort(key=lambda item: (item[1].get("page", 0), item[1].get("chunk_index", 0)))

    parts = [
        f"[Source: {meta.get('source', 'inconnu')}, p. {meta.get('page', 'inconnu')}]\n{text}"
        for text, meta in items
    ]
    return "\n\n---\n\n".join(parts)

def search_docs(
    query: str,
    settings: BaseSettings | None = None,
    source_doc: str | None = None,
    top_k: int = 5,
) -> str:
    """Recherche sémantique (+ rerank Gemini) optionnellement filtrée sur un `source_doc`."""

    def retrieve_v5(question: str, settings: Settings, source_doc: str | None, top_k: int | None = None) -> list[RetrievedChunk]:
        # TODO (Étape 4) : embedder la question (RETRIEVAL_QUERY) puis requêter ChromaDB
        client = genai.Client()
        question_embedding = embed_texts(client, [question], model=settings.embedding_model, task_type="RETRIEVAL_QUERY")[0]
        chroma_client = chromadb.PersistentClient(path= str(settings.chroma_dir))
        collection = chroma_client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        collection_results = collection.query(
            query_embeddings=[question_embedding],
            n_results= max(top_k * 3 , getattr(settings, "candidate_k", 15)),
            where={"source": source_doc} if source_doc else None,
            include=["documents", "metadatas", "distances"]
        )
        retrieved_chunks = []
        for cid, doc, meta, dist in zip(
            collection_results["ids"][0],
            collection_results["documents"][0],
            collection_results["metadatas"][0],
            collection_results["distances"][0],
        ):
            score = 1.0 - dist  # Convertir la distance cosinus en score de similarité
            retrieved_chunks.append(
                RetrievedChunk(
                    chunk=Chunk(
                        chunk_id=cid,
                        source=meta.get("source", ""),
                        page=meta.get("page", 0),
                        chunk_index=meta.get("chunk_index", 0),
                        text=doc,
                    ),
                    score=score,
                )
            )
        return retrieved_chunks
    retrieved_chunks = retrieve_v5(query, settings or V5Settings(), source_doc, top_k)
    if not retrieved_chunks:
        return "Aucun chunk trouvé pour la requête donnée."
    if len(retrieved_chunks) > top_k:
        from rag_sc26.v4.rerank import rerank_gemini
        candidates = rerank_gemini(
            question=query,
            candidates=retrieved_chunks,
            model_name="gemini-3.8-flash",
            top_k=top_k,
            client=genai.Client(),
        )
    else:
        candidates = retrieved_chunks[:top_k]

    parts = [
        f"[Source: {rc.chunk.source}, p. {rc.chunk.page}]\n{rc.chunk.text}"
        for rc in candidates
    ]
    return "\n\n---\n\n".join(parts)
    # reranker via rerank_gemini si > top_k candidats, et retourner le contexte formaté.
    raise NotImplementedError("133-1d : implémenter search_docs() dans src/rag_sc26/agent/tools.py")
