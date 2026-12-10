"""Étape 5 — Génération ancrée, citations et traçabilité.

Pourquoi ces trois règles strictes ?
1. Ancrage + aveu d'ignorance : réduit les hallucinations en forçant le modèle
   à ne répondre qu'à partir des extraits fournis.
2. Citations `[fichier, p. X]` : permet de vérifier chaque affirmation en 2 secondes.
3. Traçabilité JSON : indispensable pour diagnostiquer si une mauvaise réponse
   vient du retrieval (mauvais chunks) ou de la génération (mauvais résumé).

À TOI DE CODER :
1. Formater les `retrieved_chunks` en un bloc contexte lisible, avec pour chaque
   extrait : `[Source: {source}, p. {page}]\n{text}`.
2. Appeler `client.models.generate_content(...)` avec `SYSTEM_PROMPT`, la question
   et le contexte formaté, en mesurant le temps (`time.perf_counter()`).
3. Extraire `response.text` et les compteurs de tokens (`response.usage_metadata`).
4. Sauvegarder un `GenerationTrace` au format JSON dans `settings.traces_dir`.
"""

import time
from pathlib import Path
from google import genai
from google.genai import types

from rag_sc26.config import Settings
from rag_sc26.models import GenerationTrace, RetrievedChunk


SYSTEM_PROMPT = """Tu es un assistant factuel chargé de répondre aux questions sur les documents SC26.
Règles impératives :
1. Réponds UNIQUEMENT à partir des extraits fournis dans le contexte.
2. Cite systématiquement tes sources au format exact [nom_du_fichier.pdf, p. X] après chaque fait important.
3. Si les extraits ne permettent pas de répondre avec certitude, dis-le clairement (« Je ne trouve pas cette information dans les documents fournis. ») sans inventer ni extrapoler.
"""


def format_context(retrieved_chunks: list[RetrievedChunk]) -> str:
    """Formate les chunks récupérés pour le prompt du LLM."""
    # TODO (Étape 5a) : formater chaque chunk avec son fichier et sa page
    parts = []
    for retrieved in retrieved_chunks:
      formatted_text = f"[Source: {retrieved.chunk.source}, p. {retrieved.chunk.page}] \n\n{retrieved.chunk.text}"
      parts.append(formatted_text)
    return "\n\n---\n\n".join(parts)
    raise NotImplementedError("Étape 5a à implémenter dans src/rag_sc26/generate.py")


def generate_answer(
    question: str,
    retrieved_chunks: list[RetrievedChunk],
    settings: Settings,
) -> GenerationTrace:
    """Génère une réponse ancrée et journalise la trace complète."""
    client = genai.Client()
    context = format_context(retrieved_chunks)
    prompt = f"Contexte :\n{context}\n\nQuestion :\n{question}"

    start_time = time.perf_counter()
    response = client.models.generate_content(
        model=settings.generation_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=settings.temperature,
        ),
    )
    end_time = time.perf_counter()

    usage = response.usage_metadata
    trace = GenerationTrace(
        question=question,
        retrieved_chunks=retrieved_chunks,
        system_prompt=SYSTEM_PROMPT,
        answer=response.text or "",
        latency_ms=(end_time - start_time) * 1000,
        prompt_tokens=usage.prompt_token_count if usage else None,
        output_tokens=usage.candidates_token_count if usage else None,
    )

    settings.traces_dir.mkdir(parents=True, exist_ok=True)
    trace_path = settings.traces_dir / f"trace_{int(time.time() * 1000)}.json"
    trace_path.write_text(trace.model_dump_json(indent=2), encoding="utf-8")

    return trace


if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    from rag_sc26.v0.retrieve import retrieve
    from rag_sc26.visualize import visualize_step5

    load_dotenv()
    custom_q = " ".join(sys.argv[1:]).strip() or None
    visualize_step5(retrieve, format_context, generate_answer, custom_question=custom_q)
