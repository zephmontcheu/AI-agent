"""Axe 4 (v4a & v4b) — Reranking `top-20 -> top-5` par-dessus le Dense Retrieval de v2.

Pourquoi le Reranking est un levier majeur après v2 ?
- Un bi-encoder (embeddings `gemini-embedding-001`) encode la question et chaque
  chunk SÉPARÉMENT : c'est ultra rapide pour fouiller toute la base (`top-20`),
  mais il ne peut pas comparer finement chaque mot de la question avec chaque
  cellule d'un tableau ou un détail technique précis.
- Un **Reranker** relit `(question, chunk)` ENSEMBLE sur les 20 meilleurs
  candidats pour ne garder que les 5 vrais meilleurs :
  - **v4a — Cross-Encoder local ONNX (`FlashRank`, `ms-marco-MultiBERT-L-12`)** :
    gratuit, tourne sur CPU en local, multilingue FR/EN, zéro quota API.
  - **v4b — LLM Listwise Reranker (`Gemini`, JSON structuré)** :
    lit les 20 candidats d'un coup, comprend les tableaux Markdown et le
    cross-lingue FR↔EN, sans aucune dépendance locale supplémentaire.

À TOI DE CODER (3 fonctions claires) :
1. `rerank_flashrank(question, candidates, model_name, top_k)` (FAIT) :
   - Utiliser `_get_flashrank_ranker(model_name)` (helper fourni avec cache pour
     ne pas recharger le modèle ONNX à chaque question !).
   - Construire `passages = [{"id": i, "text": rc.chunk.text} for i, rc in enumerate(candidates)]`.
   - Appeler `results = ranker.rerank(RerankRequest(query=question, passages=passages))`.
   - Reconstruire une `list[RetrievedChunk]` avec `candidates[r["id"]].chunk` et
     `score=float(r["score"])`, tronquée à `[:top_k]`.
2. `rerank_gemini(question, candidates, model_name, top_k, client=None)` (FAIT) :
   - Formater les candidats numérotés `[0] (source, p.X): <chunk entier>` : tronqué à
     600 car., la réponse de #22 et #28 tombait hors de l'extrait.
   - Appeler `client.models.generate_content(...)` avec `temperature=0.0`,
     `response_mime_type="application/json"`, `response_schema=RerankSelection` et
     `thinking_level=LOW` (avec la réflexion par défaut : 6,5 à 10,5 s par appel).
   - Parser `RerankSelection.model_validate_json(response.text)` et retourner les
     `candidates[idx]` valides et uniques dans l'ordre choisi par Gemini (jusqu'à `top_k`),
     en complétant si besoin avec les premiers candidats non encore sélectionnés.
3. `retrieve_and_rerank(question, settings, top_k=None)` (FAIT) :
   - Récupérer `candidates = retrieve(question, settings, top_k=settings.candidate_k)` (Dense v2).
   - Selon `settings.reranker_strategy` (`"flashrank"` ou `"gemini"`), appeler
     `rerank_flashrank(...)` ou `rerank_gemini(...)`, sinon retourner `candidates[:k]`.

Pour exécuter ton code et ouvrir automatiquement le comparateur A/B v2 vs v4a vs v4b :
    uv run python -m rag_sc26.v4.rerank
"""

from functools import lru_cache
from flashrank import Ranker, RerankRequest
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from rag_sc26.config import BaseSettings
from rag_sc26.models import RetrievedChunk
from rag_sc26.v0.retrieve import retrieve


class RerankSelection(BaseModel):
    """Schéma JSON strict retourné par Gemini pour v4b (indices triés du plus au moins pertinent)."""

    selected_indices: list[int] = Field(
        description="Indices (0-indexés) des chunks les plus pertinents, triés du meilleur au moins bon."
    )


@lru_cache(maxsize=4)
def _get_flashrank_ranker(model_name: str) -> Ranker:
    """Charge le modèle ONNX FlashRank une seule fois en mémoire (cache LRU)."""
    return Ranker(model_name=model_name)


def rerank_flashrank(
    question: str,
    candidates: list[RetrievedChunk],
    model_name: str = "ms-marco-MultiBERT-L-12",
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Reranking local CPU par Cross-Encoder ONNX multilingue (v4a)."""
    passages = [{"id": i, "text": rc.chunk.text} for i, rc in enumerate(candidates)]
    results = _get_flashrank_ranker(model_name).rerank(RerankRequest(query=question, passages=passages))
    return [RetrievedChunk(chunk=candidates[r["id"]].chunk, score=float(r["score"])) for r in results[:top_k]]


def rerank_gemini(
    question: str,
    candidates: list[RetrievedChunk],
    model_name: str = "gemini-3.8-flash",
    top_k: int = 5,
    client: genai.Client | None = None,
) -> list[RetrievedChunk]:
    """Reranking listwise via Gemini en sortie JSON structurée (v4b)."""
    client = client or genai.Client()
    extraits = "\n\n".join(
        f"[{i}] ({rc.chunk.source}, p.{rc.chunk.page}):\n{rc.chunk.text}" for i, rc in enumerate(candidates)
    )
    prompt = (
        "Classe ces extraits selon leur utilité pour répondre à la question. "
        f"Renvoie uniquement les indices des {top_k} meilleurs, du meilleur au moins bon.\n\n"
        f"Question : {question}\n\nExtraits :\n{extraits}"
    )
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=RerankSelection,
            # ponytail: LOW (MINIMAL refusé par gemini-3.8-flash) ; la réflexion par défaut coûtait 6,5-10,5 s
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
        ),
    )
    chosen = RerankSelection.model_validate_json(response.text).selected_indices
    # dict.fromkeys : dédoublonne en gardant l'ordre ; puis complète avec l'ordre dense
    order = [i for i in dict.fromkeys(chosen) if 0 <= i < len(candidates)]
    order += [i for i in range(len(candidates)) if i not in order]
    return [candidates[i] for i in order[:top_k]]


def retrieve_and_rerank(
    question: str,
    settings: BaseSettings,
    top_k: int | None = None,
) -> list[RetrievedChunk]:
    """Pipeline complet : Dense top-20 (sc26_v2) -> Reranker (v4a ou v4b) -> top-k."""
    k = top_k or settings.top_k
    candidates = retrieve(question, settings, top_k=settings.candidate_k)
    if settings.reranker_strategy == "gemini":
        return rerank_gemini(question, candidates, settings.reranker_model, k)
    if settings.reranker_strategy == "flashrank":
        return rerank_flashrank(question, candidates, settings.reranker_model, k)
    return candidates[:k]


if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    from rag_sc26.visualize_ab import visualize_v4_rerank

    load_dotenv()
    open_browser = "--no-open" not in sys.argv
    visualize_v4_rerank(retrieve, retrieve_and_rerank, open_browser=open_browser)
