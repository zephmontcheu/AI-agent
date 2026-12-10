"""Tests unitaires pour la couche Agent IA (#133 — outils sécurisés & boucle)."""

import pytest
from rag_sc26.agent.tools import calculate


def test_tools_calculate_basic_arithmetic() -> None:
    assert abs(float(calculate("32.22 / 16.19")) - 1.9901) < 0.01
    assert float(calculate("(8 * 600) + 500")) == 5300.0
    assert float(calculate("-10 + 3 ** 2")) == -1.0


def test_tools_calculate_blocks_code_injection() -> None:
    with pytest.raises(ValueError):
        calculate("__import__('os').system('echo hacked')")
    with pytest.raises(ValueError):
        calculate("open('/etc/passwd').read()")
