"""Despacho: qual módulo trata os PDFs de cada tipo de material.

    tratador = tratador_para(pesquisa)      # pesquisa: edicao.PESQUISAS
    tratador.extrair_questionario(pdf)

É o único lugar que conhece os módulos. Para um tipo de material novo: crie
`leitores/pdf/<tipo>/` com um `TRATADOR` que cumpra `contrato.TratadorMaterial`
e acrescente-o a `_TRATADORES` (receita em
docs/desenvolvimento/04_receitas_de_manutencao.md).

O que este módulo NÃO faz: identificar o material (`leitores/material`) nem ler PDF.
"""
from __future__ import annotations

from censo_etl.erros import EntradaInvalida
from censo_etl.leitores.pdf import ceb, ces
from censo_etl.leitores.pdf.contrato import TratadorMaterial

_TRATADORES: dict[str, TratadorMaterial] = {t.pesquisa: t for t in (ceb.TRATADOR, ces.TRATADOR)}


def tratador_para(pesquisa: str) -> TratadorMaterial:
    """O módulo que trata os PDFs da `pesquisa`; `EntradaInvalida` se não houver."""
    try:
        return _TRATADORES[pesquisa]
    except KeyError:
        raise EntradaInvalida(
            f"Nenhum módulo trata os PDFs do material {pesquisa!r} "
            f"(registrados: {', '.join(sorted(_TRATADORES))}).") from None


def pesquisas_registradas() -> tuple[str, ...]:
    """As pesquisas que têm módulo (para conferir que nenhuma ficou sem)."""
    return tuple(_TRATADORES)
