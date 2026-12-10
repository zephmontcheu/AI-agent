"""Tests unitaires pour l'Axe 5 (v5 — Génération & citations strictes)."""

from pathlib import Path
from types import SimpleNamespace

from rag_sc26.config import V5Settings
from rag_sc26.models import Chunk, RetrievedChunk
from rag_sc26.v5.generate import SYSTEM_PROMPT_V5, generate_answer_v5


def test_generate_answer_v5_uses_strict_prompt_and_saves_trace(tmp_path: Path) -> None:
    captured: dict = {}

    class _FakeModels:
        def generate_content(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                text="Les commandes sont ws_allocate [doc.pdf, p. 7] [doc.pdf, p. 9].",
                usage_metadata=SimpleNamespace(prompt_token_count=120, candidates_token_count=18),
            )

    fake_client = SimpleNamespace(models=_FakeModels())
    settings = V5Settings(traces_dir=tmp_path)
    chunks = [
        RetrievedChunk(
            chunk=Chunk(chunk_id="doc.pdf::p7::c0", source="doc.pdf", page=7, chunk_index=0, text="ws_allocate mode 4755"),
            score=0.95,
        )
    ]

    trace = generate_answer_v5("Quelles commandes ?", chunks, settings, client=fake_client)  # type: ignore[arg-type]
    assert trace.system_prompt == SYSTEM_PROMPT_V5
    assert trace.prompt_tokens == 120
    assert trace.output_tokens == 18
    assert captured["config"].temperature == 0.0
    assert len(list(tmp_path.glob("*.json"))) == 1
