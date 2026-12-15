"""Módulo do Censo Escolar da Educação Básica (CEB): Caderno de Conceitos e questionários.

Os leitores daqui são os do ETL_1.0 (paridade byte a byte, docs/decisoes.md):

- `questionarios` — questões numeradas ("1 - Nome") e, no formulário de Turma,
  rótulos por corpo de fonte;
- `caderno_secoes` — blocos CONCEITOS/ORIENTAÇÕES por seção (escola, turma, pessoa física);
- `caderno_conceitos` — conceitos pela tipografia, para o censo.html e var_concept;
- `caderno_quadros` — os seis quadros de referência do anexo.

`TRATADOR` os expõe pelo contrato comum (`leitores/pdf/contrato`). Nada do
Censo da Educação Superior entra aqui.
"""
from __future__ import annotations

from pathlib import Path

from censo_etl.configuracao import ESCOLAR
from censo_etl.leitores.pdf.ceb.caderno_conceitos import extrair_conceitos
from censo_etl.leitores.pdf.ceb.caderno_quadros import extrair_quadros
from censo_etl.leitores.pdf.ceb.caderno_secoes import extrair_secoes
from censo_etl.leitores.pdf.ceb.questionarios import extrair_questionario
from censo_etl.leitores.pdf.contrato import Questao, SecoesCaderno


class TratadorCEB:
    """Censo Escolar: tem Caderno de Conceitos e questionários numerados."""
    pesquisa = ESCOLAR
    nome = "Censo Escolar"
    tem_caderno = True

    def extrair_questionario(self, pdf: Path) -> list[Questao]:
        return extrair_questionario(pdf)

    def extrair_secoes(self, pdf: Path) -> SecoesCaderno:
        return extrair_secoes(pdf)

    def extrair_conceitos(self, pdf: Path) -> list[dict]:
        return extrair_conceitos(pdf)

    def extrair_quadros(self, pdf: Path) -> list[dict]:
        return extrair_quadros(pdf)


TRATADOR = TratadorCEB()
