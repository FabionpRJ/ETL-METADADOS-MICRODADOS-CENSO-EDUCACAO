"""Relatório de casamento: uma linha por variável, para revisão antes de publicar.

Boa parte dos metadados semânticos vem de casamento por similaridade; o
relatório mostra o que foi atribuído a cada variável e com que pontuação, e
quais códigos saíram de categoria (`88888=imputacao`).

A coluna `revisao` só existe quando o usuário revisou casamentos na interface
(`analise.revisao`); sem revisão, o arquivo é o mesmo do ETL_1.0.
"""
from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass
from pathlib import Path

from censo_etl.dominio.edicao import nome_relatorio

log = logging.getLogger(__name__)


@dataclass
class LinhaRelatorio:
    """Uma linha do relatório de casamento (uma variável)."""
    tabela: str
    variavel: str
    descricao: str
    conceito: str
    tem_var_txt: str          # "sim" ou ""
    questao: str
    score_questao: str        # 3 casas, vazio sem questão
    valores_especiais: str    # "88888=imputacao 9=nao_resposta"
    revisao: str | None = None   # o que a revisão manual rejeitou; None = sem revisão


COLUNAS = [c for c in LinhaRelatorio.__dataclass_fields__ if c != "revisao"]


def relatorio_bytes(linhas: list[LinhaRelatorio]) -> bytes:
    """CSV `;` em utf-8-sig (abre direto no Excel pt-BR)."""
    revisado = any(linha.revisao is not None for linha in linhas)
    colunas = [*COLUNAS, "revisao"] if revisado else COLUNAS
    texto = io.StringIO(newline="")
    writer = csv.writer(texto, delimiter=";")
    writer.writerow(colunas)
    for linha in linhas:
        writer.writerow(["" if (v := getattr(linha, c)) is None else v for c in colunas])
    return texto.getvalue().encode("utf-8-sig")


def gravar_relatorio(linhas: list[LinhaRelatorio], pasta_saida: Path, ano: str | None) -> Path | None:
    """Grava o relatório; None se não houver linhas ou a gravação falhar."""
    if not linhas:
        return None
    caminho = pasta_saida / nome_relatorio(ano)
    try:
        caminho.write_bytes(relatorio_bytes(linhas))
    except OSError as exc:
        log.warning("Não foi possível gravar o relatório de casamento: %s", exc)
        return None
    return caminho
