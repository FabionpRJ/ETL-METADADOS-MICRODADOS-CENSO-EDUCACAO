"""Memo da extração de questionários por caminho, para qualquer tipo de material.

O que este módulo NÃO faz: ler PDF (recebe a função do módulo do material).
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from censo_etl.leitores.pdf.contrato import Questao


class LeitorQuestionarios:
    """Memoriza a extração por caminho: o PDF de Turma serve turma,
    curso_tecnico e o censo.html."""

    def __init__(self, extrair: Callable[[Path], list[Questao]]) -> None:
        self._extrair = extrair
        self._cache: dict[Path, list[Questao]] = {}

    def perguntas(self, pdf_path: Path) -> list[Questao]:
        if pdf_path not in self._cache:
            self._cache[pdf_path] = self._extrair(pdf_path)
        return self._cache[pdf_path]
