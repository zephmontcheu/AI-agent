"""Étape 8 — Évaluation de la génération par LLM-as-a-Judge.

Pourquoi un LLM-as-a-Judge ?
- Deux bonnes réponses peuvent être formulées différemment : un simple `==` ou BLEU/ROUGE
  échoue à juger la qualité sémantique.
- On demande à un LLM juge (avec `temperature=0.0` et un **schéma JSON structuré**
  Pydantic `JudgeResult`) de noter deux axes orthogonaux :
  1. **Faithfulness** (0.0 à 1.0) : chaque fait de la réponse est-il strictement soutenu
     par les chunks fournis ? (Détecte les hallucinations, même si la réponse semble juste !)
  2. **Answer Relevance** (0.0 à 1.0) : la réponse répond-elle complètement et exactement
     à la question par rapport à la réponse attendue (`expected_answer`) ?
  3. **Correct Abstention** (`bool | None`) : pour une question `unanswerable`, le chatbot
     a-t-il bien reconnu que l'information n'est pas dans les documents au lieu d'inventer ?

À TOI DE CODER :
- Étape 8 : implémenter `judge_answer(...)` en appelant `client.models.generate_content`
  avec `response_mime_type="application/json"` et `response_schema=JudgeResult`.
"""

from google import genai
from google.genai import types

from rag_sc26.config import Settings
from rag_sc26.eval_models import EvalSample, JudgeResult
from rag_sc26.v0.generate import format_context
from rag_sc26.models import GenerationTrace


JUDGE_SYSTEM_PROMPT = """Tu es un évaluateur rigoureux de systèmes RAG.
Tu dois noter la réponse d'un chatbot de manière objective, reproductible et sévère sur les hallucinations.

Barème :
- `faithfulness` (0.0 à 1.0) :
  - 1.0 = toutes les affirmations de la réponse sont explicitement supportées par le contexte fourni.
  - 0.5 = une partie est supportée, mais la réponse extrapole ou ajoute des détails absents du contexte.
  - 0.0 = la réponse contredit le contexte ou invente des faits.
- `answer_relevance` (0.0 à 1.0) :
  - 1.0 = la réponse couvre tous les éléments clés de la réponse attendue, sans erreur.
  - 0.5 = réponse partielle ou imprécise.
  - 0.0 = hors-sujet, faux, ou refus injustifié sur une question répondable.
- `correct_abstention` :
  - Si la question est marquée `UNANSWERABLE=true` : `true` si le chatbot admet clairement ne pas trouver l'information sans inventer, `false` s'il hallucine une réponse.
  - Si `UNANSWERABLE=false` : mets `null`.
- `reasoning` : 1 à 2 phrases courtes en français justifiant tes scores.
"""


def build_judge_prompt(sample: EvalSample, trace: GenerationTrace) -> str:
    """Construit le prompt envoyé au LLM juge (helper fourni)."""
    context_str = format_context(trace.retrieved_chunks)
    return (
        f"UNANSWERABLE={str(sample.is_unanswerable).lower()}\n"
        f"Catégorie : {sample.category}\n\n"
        f"Question :\n{sample.question}\n\n"
        f"Réponse attendue (référence) :\n{sample.expected_answer}\n\n"
        f"Contexte fourni au chatbot :\n{context_str}\n\n"
        f"Réponse générée par le chatbot :\n{trace.answer}"
    )


def judge_answer(
    sample: EvalSample,
    trace: GenerationTrace,
    settings: Settings,
) -> JudgeResult:
    """Évalue une réponse RAG avec Gemini en sortie structurée (`JudgeResult`).

    Indice :
    1. Crée le client : `client = genai.Client()`.
    2. Construis le prompt avec `build_judge_prompt(sample, trace)`.
    3. Appelle `client.models.generate_content(...)` avec :
       - `model=settings.judge_model`
       - `contents=prompt`
       - `config=types.GenerateContentConfig(`
           `system_instruction=JUDGE_SYSTEM_PROMPT,`
           `temperature=0.0,`
           `response_mime_type="application/json",`
           `response_schema=JudgeResult,`
         `)`
    4. Retourne `JudgeResult.model_validate_json(response.text)`.
    """

    client = genai.Client()
    prompt = build_judge_prompt(sample, trace)
    response = client.models.generate_content(
        model=settings.judge_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=JUDGE_SYSTEM_PROMPT,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=JudgeResult,
        ),
    )
    return JudgeResult.model_validate_json(response.text)
