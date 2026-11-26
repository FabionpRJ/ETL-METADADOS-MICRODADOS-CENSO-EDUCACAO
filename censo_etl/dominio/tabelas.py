"""Registro das tabelas conhecidas, lido de `config/tabelas.toml`.

Não é a lista do que existe: as tabelas de uma edição são as abas do seu
dicionário (`leitores.dicionario.descobrir_abas`). Este registro só dá, às
tabelas que já conhecemos, o `fid`, o(s) questionário(s) e as seções do
Caderno. Uma aba que não casa com nenhuma vira tabela nova, sem eles.

O NOME da tabela (exibição e arquivos de saída) é o nome da aba, não o daqui:
"Cadastro_Escolas" em 2022 sai "Cadastro Escolas" / `cadastro_escolas`.
`rotulo` e `base_saida` só valem para uma TabelaDicionario montada à mão e
para as mensagens que citam a tabela sem ter o dicionário.

A ordem do arquivo é a ordem canônica: define a ordem das abas lidas, dos
JSONs gerados e o desempate da identificação por nome. Tabelas novas vêm
depois, na ordem do dicionário.

As funções leem a configuração ATIVA (`censo_etl.configuracao.ativa`), então
um perfil de edição que acrescente um apelido vale em todo o pacote.
"""
from __future__ import annotations

from censo_etl.configuracao import TabelaConhecida, ativa

Tabela = TabelaConhecida   # nome usado no ETL_1.0


def tabelas() -> tuple[TabelaConhecida, ...]:
    """As tabelas conhecidas, na ordem canônica."""
    return ativa().tabelas


def por_chave() -> dict[str, TabelaConhecida]:
    """`{chave: TabelaConhecida}`."""
    return ativa().por_chave


def chaves() -> tuple[str, ...]:
    """Chaves das tabelas conhecidas, na ordem canônica."""
    return ativa().chaves


def primeiro_fid_novo() -> int:
    """fid das tabelas novas: F7, F8, … na ordem do dicionário."""
    return ativa().primeiro_fid_novo


def rotulo(chave: str) -> str:
    """Nome de exibição de uma tabela conhecida (a própria chave, se não for)."""
    tabela = por_chave().get(chave)
    return tabela.rotulo if tabela else chave
