"""Modèles de données pour la traçabilité de l'Agent IA (#133)."""

from typing import Any
from pydantic import BaseModel, Field


class ToolCallRecord(BaseModel):
    """Enregistre un appel d'outil effectué par l'agent."""

    step: int
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    output_preview: str


class AgentTurnTrace(BaseModel):
    """Trace complète d'un tour de conversation de l'agent."""

    question: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    answer: str
    steps_used: int
    latency_ms: float
