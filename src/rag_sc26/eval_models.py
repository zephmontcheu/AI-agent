"""Modèles Pydantic pour la suite d'évaluation automatisée (#131).

Déjà prêts à l'emploi : ils structurent le Golden Dataset, les métriques
déterministes (Retrieval, Citations, Ops), le verdict LLM-as-a-Judge et le
rapport final sauvegardé dans `reports/`.
"""

from typing import Literal
from pydantic import BaseModel, Field

from rag_sc26.models import GenerationTrace


ErrorBucket = Literal[
    "ok",
    "retrieval_miss",
    "hallucination",
    "wrong_abstention",
    "generation_error",
]


class CrossDocRef(BaseModel):
    """Référence secondaire dans un autre PDF pour les questions multi-documents."""

    source_doc: str
    pages: list[int] = Field(default_factory=list)


class EvalSample(BaseModel):
    """Une question du Golden Dataset (`data/rag-evaluation-dataset.json`)."""

    category: str  # factual | table_numeric | multi_hop | field | edge_case | unanswerable
    question: str
    expected_answer: str
    source_doc: str
    page: int | None = None  # None pour les questions `unanswerable`
    pages: list[int] | None = None
    cross_doc_refs: list[CrossDocRef] = Field(default_factory=list)
    expected_quote: str | None = None

    @property
    def is_unanswerable(self) -> bool:
        return self.category == "unanswerable" or self.page is None

    @property
    def expected_pages(self) -> list[int]:
        if self.pages:
            merged = set(self.pages)
            if self.page is not None:
                merged.add(self.page)
            return sorted(merged)
        return [self.page] if self.page is not None else []

    @property
    def expected_targets(self) -> set[tuple[str, int]]:
        targets = {(self.source_doc, p) for p in self.expected_pages}
        for ref in self.cross_doc_refs:
            targets.update((ref.source_doc, p) for p in ref.pages)
        return targets


class RetrievalMetrics(BaseModel):
    """Métriques de recherche vectorielle pour une question (sans LLM)."""

    hit: bool  # Au moins 1 chunk provient de la bonne (source_doc, page)
    recall_at_k: float  # 1.0 si la page cible est trouvée dans le top-k, sinon 0.0
    precision_at_k: float  # Proportion des k chunks qui viennent de la bonne (source, page)
    mrr: float  # 1 / rang du 1er chunk pertinent (0.0 si absent)
    first_hit_rank: int | None = None  # Rang 1-indexé du premier bon chunk


class CitationCheck(BaseModel):
    """Vérification déterministe des citations `[fichier.pdf, p. X]` dans la réponse."""

    cited_sources: list[tuple[str, int]] = Field(default_factory=list)
    has_citations: bool
    matches_expected: bool


class JudgeResult(BaseModel):
    """Verdict structuré renvoyé par le LLM-as-a-Judge (scores entre 0.0 et 1.0)."""

    faithfulness: float = Field(ge=0.0, le=1.0)
    answer_relevance: float = Field(ge=0.0, le=1.0)
    correct_abstention: bool | None = None  # Uniquement renseigné pour `unanswerable`
    reasoning: str


class QuestionEvalResult(BaseModel):
    """Résultat complet d'évaluation pour une question du dataset."""

    index: int
    sample: EvalSample
    trace: GenerationTrace
    retrieval: RetrievalMetrics | None = None  # None pour `unanswerable`
    citations: CitationCheck
    judge: JudgeResult | None = None  # None si lancé avec `--no-judge`
    error_bucket: ErrorBucket


class EvalReport(BaseModel):
    """Rapport complet d'une version du RAG (ex: v0, v1, ..., v5)."""

    version: str
    top_k: int
    total_questions: int
    summary: dict[str, float | int | None]
    by_category: dict[str, dict[str, float | int | None]]
    error_breakdown: dict[str, int]
    results: list[QuestionEvalResult]
