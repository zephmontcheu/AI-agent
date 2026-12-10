"""Axe 5 (v5) — Affinage de la génération (prompt système, citations strictes, temperature=0.0).

Diagnostic réel tiré de `reports/eval_v4b.json` (où Hit Rate@5 = 98.2 % mais
Exactitude citations = 92.7 %, soit 4 écarts sur 55 questions répondables) :
- #24 : Gemini a écrit `[DOCUMENTATION-HPC-WORKSPACE.pdf, p. 7, p. 9]` (deux
  pages dans un même crochet) -> non reconnu par le parseur `[fichier.pdf, p. X]`.
- #15 : citation oubliée alors que la bonne page (p. 66) était dans le contexte.
- #53 : une seule page citée (p. 41) alors que le contexte contenait aussi la p. 38.

À TOI DE CODER :
1. Compléter `SYSTEM_PROMPT_V5` avec les règles strictes de citation :
   - Répondre UNIQUEMENT à partir des extraits fournis (préserver Faithfulness 100 %).
   - Format de citation STRICT : `[nom_du_fichier.pdf, p. X]` avec UN SEUL numéro
     de page par crochet (JAMAIS `[fichier.pdf, p. 7, p. 9]` ni `pp. 7-9`, mais
     `[fichier.pdf, p. 7] [fichier.pdf, p. 9]`).
   - Citer CHAQUE source/page distincte utilisée dans la réponse (en fin de phrase
     ou dans une ligne `Sources : ...`).
   - En cas d'absence d'information dans les extraits, refuser clairement sans
     extrapoler (préserver Abstention 100 %).
2. Implémenter `generate_answer_v5(question, retrieved_chunks, settings, client=None)`
   sur le modèle de `v0/generate.py`, en utilisant `SYSTEM_PROMPT_V5`,
   `settings.temperature` (`0.0` en `V5Settings`), et en sauvegardant la trace JSON
   dans `settings.traces_dir`.
"""

import time
from google import genai
from google.genai import types

from rag_sc26.config import BaseSettings
from rag_sc26.models import GenerationTrace, RetrievedChunk
from rag_sc26.v0.generate import format_context

# TODO (v5a) : affiner SYSTEM_PROMPT_V5 pour imposer 1 page par crochet [fichier.pdf, p. X]
SYSTEM_PROMPT_V5 = """Tu es un assistant factuel expert chargé de répondre aux questions sur les documents SC26.
Règles impératives :
1. Réponds UNIQUEMENT à partir des extraits fournis dans le contexte, sans rien inventer ni extrapoler.
2. Cite systématiquement a la fin de ta reponse  CHAQUE source utilisée au format exact [nom_du_fichier.pdf, p. X] avec UN SEUL numéro de page par crochet.
   - Exemple valide : [DOCUMENTATION-HPC-WORKSPACE.pdf, p. 7] [DOCUMENTATION-HPC-WORKSPACE.pdf, p. 9]
   - Exemple INTERDIT : [DOCUMENTATION-HPC-WORKSPACE.pdf, p. 7, p. 9] ou [DOCUMENTATION-HPC-WORKSPACE.pdf, pp. 7-9]
3. Si plusieurs extraits pertinents confirment ta réponse, cite chacun de leurs couples [nom_du_fichier.pdf, p. X].
4. Si les extraits ne permettent pas de répondre avec certitude, dis-le clairement (« Je ne trouve pas cette information dans les documents fournis. ») sans citer de sources hors sujet.
"""


def generate_answer_v5(
    question: str,
    retrieved_chunks: list[RetrievedChunk],
    settings: BaseSettings,
    client: genai.Client | None = None,
) -> GenerationTrace:
    """Génère une réponse ancrée avec `SYSTEM_PROMPT_V5` et journalise la trace JSON."""
    # TODO (v5b) : appeler Gemini avec SYSTEM_PROMPT_V5 et settings.temperature, puis sauvegarder GenerationTrace

    client = client or genai.Client()
    context = format_context(retrieved_chunks)
    prompt = f"Contexte :\n{context}\n\nQuestion :\n{question}"

    start_time = time.perf_counter()
    response = client.models.generate_content(
        model=settings.generation_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT_V5,
            temperature=settings.temperature,
        ),
    )
    end_time = time.perf_counter()

    usage = response.usage_metadata
    trace = GenerationTrace(
        question=question,
        retrieved_chunks=retrieved_chunks,
        system_prompt=SYSTEM_PROMPT_V5,
        answer=response.text or "",
        latency_ms=(end_time - start_time) * 1000,
        prompt_tokens=usage.prompt_token_count if usage else None,
        output_tokens=usage.candidates_token_count if usage else None,
    )

    settings.traces_dir.mkdir(parents=True, exist_ok=True)
    trace_path = settings.traces_dir / f"trace_{int(time.time() * 1000)}.json"
    trace_path.write_text(trace.model_dump_json(indent=2), encoding="utf-8")

    return trace
    raise NotImplementedError("Axe 5 (v5) à implémenter dans src/rag_sc26/v5/generate.py")
