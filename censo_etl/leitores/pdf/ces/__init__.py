"""Módulo do Censo da Educação Superior (CES).

O CES não publica Caderno de Conceitos (o pacote traz só o Leia-me e notas
informativas), então as leituras do Caderno devolvem vazio e `tem_caderno` é
falso: a falta dele não é lacuna. Os questionários são os formulários
"MÓDULO" do Anexo II, sem numeração e em duas colunas — ver `questionarios`.

`TRATADOR` cumpre o contrato comum (`leitores/pdf/contrato`). Nada do Censo
Escolar entra aqui.
"""
from __future__ import annotations

import logging
from pathlib import Path

from censo_etl.configuracao import EDUCACAO_SUPERIOR
from censo_etl.leitores.pdf.ces.questionarios import extrair_questionario
from censo_etl.leitores.pdf.contrato import Questao, SecoesCaderno

log = logging.getLogger(__name__)


class TratadorCES:
    """Censo da Educação Superior: sem Caderno; formulários lidos pelo layout."""
    pesquisa = EDUCACAO_SUPERIOR
    nome = "Censo da Educação Superior"
    tem_caderno = False

    def extrair_questionario(self, pdf: Path) -> list[Questao]:
        return extrair_questionario(pdf)

    def extrair_secoes(self, pdf: Path) -> SecoesCaderno:
        log.info("  %s: o Censo da Educação Superior não tem Caderno de Conceitos; PDF ignorado.", pdf.name)
        return {}

    def extrair_conceitos(self, pdf: Path) -> list[dict]:
        return []

    def extrair_quadros(self, pdf: Path) -> list[dict]:
        return []


TRATADOR = TratadorCES()
