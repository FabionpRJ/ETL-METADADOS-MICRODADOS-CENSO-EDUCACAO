"""Configuração do ETL: o conhecimento de domínio que muda entre edições.

Tudo o que, no ETL_1.0, era constante no código (tabelas conhecidas, palavras
de ruído, marcadores de valor especial, sinônimos de cabeçalho, limiares,
textos fixos) vem de `config/*.toml`, com perfis por edição por cima
(`carga.py`). A configuração padrão reproduz o 1.0 byte a byte.

Os módulos não recebem a configuração por parâmetro: leem a **ativa**, que é
a padrão até alguém fazer

    with usar(carregar(ano="2026")):
        gerar_metadados(...)

A ativa vive numa `ContextVar`, então cada sessão do Streamlit (uma thread por
execução de script) enxerga a sua, sem estado global compartilhado.
"""
from __future__ import annotations

import contextlib
from contextvars import ContextVar
from functools import cache

from censo_etl.configuracao.carga import (  # noqa: F401
    CHAVE_ACRESCENTAR,
    PASTA_PADRAO,
    aplicar_perfil,
    carregar,
    ler_padrao,
    ler_toml,
    para_pesquisa,
    perfil_da_edicao,
    perfil_da_pesquisa,
)
from censo_etl.configuracao.escrita import para_toml  # noqa: F401
from censo_etl.configuracao.modelo import (  # noqa: F401
    EDUCACAO_SUPERIOR,
    ESCOLAR,
    PESQUISAS,
    Configuracao,
    ConfiguracaoInvalida,
    TabelaConhecida,
)

_ATIVA: ContextVar[Configuracao | None] = ContextVar("censo_etl_configuracao", default=None)


@cache
def padrao() -> Configuracao:
    """A configuração de `config/*.toml`, sem perfil (lida uma vez por processo)."""
    return carregar()


@cache
def padrao_da_pesquisa(pesquisa: str) -> Configuracao:
    """O padrão com o perfil da `pesquisa` (o próprio padrão, para o Censo Escolar)."""
    return padrao() if pesquisa == ESCOLAR else carregar(pesquisa=pesquisa)


def ativa() -> Configuracao:
    """A configuração em uso neste contexto (a padrão, se ninguém fez `usar`)."""
    return _ATIVA.get() or padrao()


@contextlib.contextmanager
def usar(configuracao: Configuracao | None):
    """Torna `configuracao` a ativa dentro do bloco (None = não muda nada)."""
    if configuracao is None:
        yield ativa()
        return
    token = _ATIVA.set(configuracao)
    try:
        yield configuracao
    finally:
        _ATIVA.reset(token)


def e_padrao(configuracao: Configuracao, *secoes: str) -> bool:
    """As `secoes` (todas, sem argumento) são iguais às do padrão?"""
    return configuracao.impressao(*secoes) == padrao().impressao(*secoes)
