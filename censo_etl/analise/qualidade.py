"""Indicadores de qualidade de um processamento, para a tela "Explorar resultado".

Por tabela: quantas variáveis receberam cada metadado semântico. Por variável:
o que cada fonte deu e com que pontuação, para filtrar o que merece revisão
("sem conceito", "casamento abaixo de X", "tem valor especial").

Só lê o `ResultadoExecucao` em memória; não toca em disco.
"""
from __future__ import annotations

from dataclasses import dataclass

from censo_etl.enriquecimento.casamento import (
    CONCEITO_DEFINICAO,
    CONCEITO_ORIENTACAO,
    PONTOS_DEFINICAO,
    PONTOS_ORIENTACAO,
    rotulo_conceito,
)
from censo_etl.enriquecimento.valores_especiais import separar_codigos_especiais
from censo_etl.pipeline import ResultadoExecucao
from censo_etl.saidas.metadata_editor import (
    EnriquecimentoVariavel,
    fid_da_tabela,
    montar_variavel,
    universo_publicacao,
)


@dataclass
class QualidadeTabela:
    """Quantas variáveis de uma tabela receberam cada metadado semântico."""
    chave: str
    rotulo: str
    fid: str
    n_variaveis: int
    n_questoes: int
    com_questao: int
    com_conceito: int
    com_definicao: int
    com_orientacao: int
    com_especiais: int
    questionarios: list[str]

    def pct(self, n: int) -> float:
        return n / self.n_variaveis if self.n_variaveis else 0.0


def qualidade(resultado: ResultadoExecucao) -> list[QualidadeTabela]:
    """Indicadores por tabela de um processamento."""
    saida = []
    for r in resultado.tabelas:
        caderno = [e.caderno or {} for e in r.enriquecimento.values()]
        com_especiais = sum(1 for v in (r.tabela.variaveis if r.tabela else [])
                            if separar_codigos_especiais(v.rotulos_valor)[1])
        saida.append(QualidadeTabela(
            chave=r.chave, rotulo=r.rotulo, fid=fid_da_tabela(r.tabela) if r.tabela else "",
            n_variaveis=r.n_variaveis, n_questoes=r.n_questoes, com_questao=r.n_com_questao,
            com_conceito=r.n_com_conceito,
            com_definicao=sum(1 for c in caderno if c.get("var_txt")),
            com_orientacao=sum(1 for c in caderno if c.get("var_qstn_ivuinstr")),
            com_especiais=com_especiais, questionarios=list(r.questionarios),
        ))
    return saida


def linhas_variaveis(resultado: ResultadoExecucao) -> list[dict]:
    """Uma linha por variável de todas as tabelas processadas, com a origem e a
    pontuação de cada metadado semântico (pontuação None = sem casamento)."""
    linhas = []
    for r in resultado.tabelas:
        if r.tabela is None:
            continue
        for v in r.tabela.variaveis:
            extra = r.enriquecimento.get(v.nome) or EnriquecimentoVariavel()
            caderno = extra.caderno or {}
            _, especiais = separar_codigos_especiais(v.rotulos_valor)
            linhas.append({
                "tabela": r.chave,
                "tabela_rotulo": r.rotulo,
                "variavel": v.nome,
                "descricao": v.descricao,
                "tipo": v.tipo,
                "conceito": rotulo_conceito((extra.conceito or {}).get("conceito", "")),
                "pontos_conceito": r.pontos_conceito.get(v.nome),
                "questao": extra.questao,
                "pontos_questao": r.pontos_questao.get(v.nome),
                "definicao": caderno.get("var_txt", ""),
                "definicao_titulo": caderno.get(CONCEITO_DEFINICAO, ""),
                "pontos_definicao": caderno.get(PONTOS_DEFINICAO),
                "orientacao": caderno.get("var_qstn_ivuinstr", ""),
                "orientacao_titulo": caderno.get(CONCEITO_ORIENTACAO, ""),
                "pontos_orientacao": caderno.get(PONTOS_ORIENTACAO),
                "especiais": " ".join(f"{c}={tipo}" for c, (tipo, _) in sorted(especiais.items())),
            })
    return linhas


def menor_pontuacao(linha: dict) -> float | None:
    """A pior pontuação entre os casamentos da variável (None se não teve nenhum)."""
    pontos = [linha[c] for c in ("pontos_conceito", "pontos_questao", "pontos_definicao", "pontos_orientacao")
              if linha.get(c) is not None]
    return min(pontos) if pontos else None


def json_da_variavel(resultado: ResultadoExecucao, tabela: str, variavel: str) -> dict | None:
    """O objeto da variável como sai no JSON de importação."""
    for r in resultado.tabelas:
        if r.chave != tabela or r.tabela is None:
            continue
        for i, v in enumerate(r.tabela.variaveis, start=1):
            if v.nome == variavel:
                universo = universo_publicacao(r.tabela.ano_dicionario or resultado.ano, r.tabela.pesquisa)
                return montar_variavel(v, i, fid_da_tabela(r.tabela), universo, r.tabela.ano_dicionario,
                                       r.enriquecimento.get(v.nome), r.tabela.saida_completa)
    return None
