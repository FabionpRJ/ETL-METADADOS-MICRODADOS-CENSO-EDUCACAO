"""Contrato entre os módulos de PDF (um por tipo de material) e o resto do ETL.

Todo módulo — `leitores/pdf/ceb`, `leitores/pdf/ces`, … — entrega exatamente
estas estruturas; `pipeline`, `enriquecimento/`, `saidas/` e `interface/` só
conhecem o contrato, nunca o módulo que o cumpriu. As formas são as que o ETL
sempre gravou (dicts com estas chaves), para que os JSONs, os caches e o
censo.html não mudem um byte.

O que este módulo NÃO faz: ler PDF, escolher o módulo (`despacho`) nem casar
textos com variáveis (`enriquecimento/casamento`).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypedDict, runtime_checkable


class Questao(TypedDict):
    """Uma pergunta (ou rótulo de campo) de questionário. `numero` vazio quando o
    documento não numera: inventar seria enganoso."""
    numero: str
    texto: str


# {"escola" | "turma" | …: {"conceitos": [(titulo, definicao, destaque)],
#                          "orientacoes": [(titulo, texto)]}}
SecoesCaderno = dict[str, dict[str, list]]


@dataclass
class FontesCaderno:
    """O que o Caderno de Conceitos rende, já casado por seção."""
    secoes_por_variavel: dict[str, dict[str, dict]]   # var_txt / var_qstn_ivuinstr
    conceitos: list[dict]                             # censo.html e var_concept
    quadros: list[dict]


@runtime_checkable
class TratadorMaterial(Protocol):
    """O que um módulo de tipo de material oferece ao pipeline.

    `tem_caderno` diz se esse material publica um Caderno de Conceitos: quando
    não publica, a falta dele não é lacuna e não vira alerta.
    """
    pesquisa: str
    nome: str
    tem_caderno: bool

    def extrair_questionario(self, pdf: Path) -> list[Questao]: ...

    def extrair_secoes(self, pdf: Path) -> SecoesCaderno: ...

    def extrair_conceitos(self, pdf: Path) -> list[dict]: ...

    def extrair_quadros(self, pdf: Path) -> list[dict]: ...
