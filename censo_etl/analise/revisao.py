"""Revisão manual dos casamentos por similaridade, antes de publicar.

Depois de processar, quem revisa pode REJEITAR o que um casamento atribuiu a
uma variável: a pergunta literal, o conceito, a definição do Caderno ou a
orientação de preenchimento. Rejeitar só remove; nada é inventado no lugar.

As rejeições são aplicadas sobre o resultado em memória (`ResultadoTabela`
guarda a tabela lida e o enriquecimento), sem rodar o pipeline de novo, e
podem ser exportadas/importadas como um JSON pequeno para continuar depois.
Sem rejeição, nada muda: os artefatos são os do processamento.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass

from censo_etl.pipeline import ResultadoExecucao, linhas_do_relatorio
from censo_etl.saidas.censo_html import retirar_conceitos
from censo_etl.saidas.metadata_editor import (
    EnriquecimentoVariavel,
    montar_payload,
    nome_json,
    serializar_json,
)
from censo_etl.saidas.relatorio import relatorio_bytes

QUESTAO, CONCEITO, DEFINICAO, ORIENTACAO = "questao", "conceito", "definicao", "orientacao"
CAMPOS: dict[str, str] = {
    QUESTAO: "pergunta literal (var_qstn_qstnlit)",
    CONCEITO: "conceito (var_concept)",
    DEFINICAO: "definição e destaques do Caderno (var_txt, var_qstn_ivuinstr)",
    ORIENTACAO: "orientação de preenchimento (var_qstn_ivuinstr)",
}
VERSAO_ARQUIVO = 1


@dataclass(frozen=True, order=True)
class Rejeicao:
    """Um campo de uma variável cujo casamento foi rejeitado na revisão."""
    tabela: str
    variavel: str
    campo: str      # QUESTAO, CONCEITO, DEFINICAO ou ORIENTACAO

    def __post_init__(self) -> None:
        if self.campo not in CAMPOS:
            raise ValueError(f"campo de revisão desconhecido: {self.campo!r}")


def aplicar(extra: EnriquecimentoVariavel, campos: set[str]) -> EnriquecimentoVariavel:
    """Cópia do enriquecimento sem os `campos` rejeitados."""
    caderno = copy.deepcopy(extra.caderno) if extra.caderno else None
    if caderno is not None:
        if DEFINICAO in campos:
            caderno.pop("var_txt", None)
            caderno.pop("var_destaque", None)
        if ORIENTACAO in campos:
            caderno.pop("var_qstn_ivuinstr", None)
    return EnriquecimentoVariavel(
        questao="" if QUESTAO in campos else extra.questao,
        caderno=caderno or None,
        conceito=None if CONCEITO in campos else extra.conceito,
    )


def _por_variavel(rejeicoes: set[Rejeicao], tabela: str) -> dict[str, set[str]]:
    campos: dict[str, set[str]] = {}
    for r in rejeicoes:
        if r.tabela == tabela:
            campos.setdefault(r.variavel, set()).add(r.campo)
    return campos


def regerar(resultado: ResultadoExecucao, rejeicoes: set[Rejeicao],
            censo_html: bytes | None = None) -> dict[str, bytes]:
    """`{nome do arquivo: bytes}` dos JSONs e do relatório com as rejeições aplicadas.

    O relatório ganha a coluna `revisao` ("rejeitado: questao, conceito").
    `censo_html`, os bytes originais da página: com conceito rejeitado, ela
    volta sem ele no cartão da variável (`meta.ligacoes`); o resto não muda.
    Precisa do resultado completo do pipeline (com `tabela` e `enriquecimento`).
    """
    arquivos: dict[str, bytes] = {}
    conceitos = {}
    for r in rejeicoes:
        if r.campo == CONCEITO:
            conceitos.setdefault(r.tabela, set()).add(r.variavel)
    if censo_html is not None and conceitos and resultado.censo_html is not None:
        arquivos[resultado.censo_html.name] = retirar_conceitos(censo_html, conceitos)
    linhas = []
    for r in resultado.tabelas:
        if r.tabela is None:
            raise ValueError(f"{r.chave}: resultado sem a tabela lida; não dá para regerar.")
        campos = _por_variavel(rejeicoes, r.chave)
        enriquecimento = {nome: aplicar(extra, campos.get(nome, set())) for nome, extra in r.enriquecimento.items()}
        arquivos[nome_json(r.tabela, resultado.ano)] = serializar_json(montar_payload(r.tabela, resultado.ano,
                                                                                      enriquecimento))
        # Sem nenhuma rejeição, o relatório é o original (sem a coluna de revisão).
        revisao = {nome: "rejeitado: " + ", ".join(sorted(c)) for nome, c in campos.items()} if rejeicoes else None
        linhas += linhas_do_relatorio(r.tabela, enriquecimento, r.pontos_questao, revisao)
    if resultado.relatorio is not None and linhas:
        arquivos[resultado.relatorio.name] = relatorio_bytes(linhas)
    return arquivos


def para_json(rejeicoes: set[Rejeicao], ano: str | None = None) -> bytes:
    """Arquivo de revisão para guardar e retomar depois."""
    return json.dumps({
        "versao": VERSAO_ARQUIVO, "ano": ano,
        "rejeicoes": [{"tabela": r.tabela, "variavel": r.variavel, "campo": r.campo} for r in sorted(rejeicoes)],
    }, ensure_ascii=False, indent=2).encode("utf-8")


def de_json(conteudo: bytes) -> set[Rejeicao]:
    """Lê um arquivo de `para_json`. Erro de formato → ValueError com a causa."""
    try:
        dados = json.loads(conteudo.decode("utf-8"))
        return {Rejeicao(str(r["tabela"]), str(r["variavel"]), str(r["campo"])) for r in dados["rejeicoes"]}
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError(f"arquivo de revisão inválido ({type(exc).__name__}: {exc})") from None
