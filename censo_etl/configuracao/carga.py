"""Leitura dos arquivos de configuração e aplicação dos perfis de edição.

Ordem de precedência (a de baixo sobrescreve a de cima):

1. `config/<seção>.toml` — o padrão (Censo Escolar), igual ao comportamento do ETL_1.0;
2. `config/pesquisas/<pesquisa>.toml` — perfil da pesquisa, quando não é o Censo
   Escolar (ex.: `educacao_superior.toml`). A seção `[tabelas]` dele SUBSTITUI o
   registro inteiro: as tabelas de outra pesquisa não são as do Censo Escolar;
3. `config/edicoes/<ano>.toml` — perfil da edição, se existir para o ano detectado;
4. perfis passados por quem chama (o arquivo enviado na interface, `--perfil` na CLI).

Num perfil, o nome da tabela TOML é a seção (`[identificacao]`,
`[tabelas.escola]`, `[dicionario.colunas.categoria]`). O que vem nele
SUBSTITUI o valor anterior; para ACRESCENTAR a uma lista ou tabela sem
repeti-la inteira, use a mesma chave sob `[acrescentar...]`:

    [acrescentar.tabelas.escola]
    apelidos = [["cadastro", "escolar"]]

Uma tabela que não existia (`[tabelas.avaliacao]`) é acrescentada no fim, com
todos os campos obrigatórios.
"""
from __future__ import annotations

import copy
import os
import tomllib
from pathlib import Path

from censo_etl.configuracao.modelo import (
    ARQUIVOS,
    ESCOLAR,
    PESQUISAS,
    Configuracao,
    ConfiguracaoInvalida,
    montar,
)

PASTA_PADRAO = Path(os.environ.get("CENSO_ETL_CONFIG", Path(__file__).resolve().parents[2] / "config"))
CHAVE_ACRESCENTAR = "acrescentar"


def ler_toml(fonte: Path | str | bytes, nome: str = "") -> dict:
    """TOML de um caminho, texto ou bytes, com o erro dizendo o arquivo e a linha."""
    try:
        if isinstance(fonte, Path):
            nome = nome or str(fonte)
            return tomllib.loads(fonte.read_text(encoding="utf-8"))
        texto = fonte.decode("utf-8") if isinstance(fonte, bytes) else fonte
        return tomllib.loads(texto)
    except tomllib.TOMLDecodeError as exc:
        raise ConfiguracaoInvalida(f"{nome or 'perfil'}: TOML inválido ({exc}).") from None
    except UnicodeDecodeError:
        raise ConfiguracaoInvalida(f"{nome or 'perfil'}: o arquivo precisa estar em UTF-8.") from None
    except OSError as exc:
        raise ConfiguracaoInvalida(f"{nome}: não foi possível ler ({exc}).") from None


def ler_padrao(pasta: Path = PASTA_PADRAO) -> dict:
    """`{seção: conteúdo}` dos arquivos padrão."""
    bruto = {}
    for secao in ARQUIVOS:
        caminho = pasta / f"{secao}.toml"
        if not caminho.is_file():
            raise ConfiguracaoInvalida(f"arquivo de configuração ausente: {caminho}")
        bruto[secao] = ler_toml(caminho)
    return bruto


def _mesclar(base: dict, novo: dict, onde: str) -> None:
    """Substitui em `base` o que `novo` traz; tabelas TOML são mescladas chave a chave."""
    for chave, valor in novo.items():
        if isinstance(valor, dict) and isinstance(base.get(chave), dict):
            _mesclar(base[chave], valor, f"{onde}.{chave}")
        else:
            base[chave] = copy.deepcopy(valor)


def _acrescentar(base: dict, novo: dict, onde: str) -> None:
    """Estende listas e tabelas de `base` com as de `novo`, sem duplicar itens."""
    for chave, valor in novo.items():
        atual = base.get(chave)
        if isinstance(valor, dict):
            if atual is None:
                base[chave] = atual = {}
            if not isinstance(atual, dict):
                raise ConfiguracaoInvalida(f"{onde}.{chave}: só se acrescenta a lista ou tabela.")
            _acrescentar(atual, valor, f"{onde}.{chave}")
        elif isinstance(valor, list):
            if atual is None:
                base[chave] = atual = []
            if not isinstance(atual, list):
                raise ConfiguracaoInvalida(f"{onde}.{chave}: só se acrescenta a lista ou tabela.")
            atual.extend(copy.deepcopy(v) for v in valor if v not in atual)
        else:
            raise ConfiguracaoInvalida(f"{onde}.{chave}: em [{CHAVE_ACRESCENTAR}] só entram listas e "
                                       "tabelas; para trocar um valor, use a seção sem "
                                       f"'{CHAVE_ACRESCENTAR}'.")


def aplicar_perfil(bruto: dict, perfil: dict, nome: str) -> None:
    """Aplica um perfil (já lido do TOML) sobre `bruto`, no lugar."""
    perfil = dict(perfil)
    acrescimos = perfil.pop(CHAVE_ACRESCENTAR, {})
    if extras := sorted(set(perfil) - set(ARQUIVOS)):
        raise ConfiguracaoInvalida(f"{nome}: seção(ões) desconhecida(s): {', '.join(extras)}. "
                                   f"Seções válidas: {', '.join(ARQUIVOS)} e {CHAVE_ACRESCENTAR}.")
    _mesclar(bruto, perfil, nome)
    if not isinstance(acrescimos, dict):
        raise ConfiguracaoInvalida(f"{nome}: [{CHAVE_ACRESCENTAR}] precisa ser uma tabela.")
    if extras := sorted(set(acrescimos) - set(ARQUIVOS)):
        raise ConfiguracaoInvalida(f"{nome}: [{CHAVE_ACRESCENTAR}] com seção desconhecida: {', '.join(extras)}.")
    _acrescentar(bruto, acrescimos, f"{nome}:{CHAVE_ACRESCENTAR}")


def perfil_da_edicao(ano: str | None, pasta: Path = PASTA_PADRAO) -> Path | None:
    """`config/edicoes/<ano>.toml`, se existir."""
    if not ano:
        return None
    caminho = pasta / "edicoes" / f"{ano}.toml"
    return caminho if caminho.is_file() else None


def perfil_da_pesquisa(pesquisa: str, pasta: Path = PASTA_PADRAO) -> Path | None:
    """`config/pesquisas/<pesquisa>.toml`, se existir (o Censo Escolar é o padrão, sem perfil)."""
    if pesquisa not in PESQUISAS:
        raise ConfiguracaoInvalida(f"pesquisa desconhecida: {pesquisa!r} (use {', '.join(PESQUISAS)}).")
    caminho = pasta / "pesquisas" / f"{pesquisa}.toml"
    return caminho if pesquisa != ESCOLAR and caminho.is_file() else None


def aplicar_perfil_da_pesquisa(bruto: dict, perfil: dict, nome: str) -> None:
    """Como `aplicar_perfil`, mas `[tabelas]` troca o registro inteiro."""
    perfil = dict(perfil)
    if "tabelas" in perfil:
        bruto["tabelas"] = copy.deepcopy(perfil.pop("tabelas"))
    aplicar_perfil(bruto, perfil, nome)


def carregar(
    ano: str | None = None,
    perfis: list[tuple[str, bytes | str | Path]] | None = None,
    pasta: Path = PASTA_PADRAO,
    pesquisa: str = ESCOLAR,
) -> Configuracao:
    """Configuração do padrão + perfil da `pesquisa` + perfil da edição `ano` + `perfis` [(nome, conteúdo)]."""
    bruto = ler_padrao(pasta)
    origens = [str(pasta)]
    if caminho := perfil_da_pesquisa(pesquisa, pasta):
        aplicar_perfil_da_pesquisa(bruto, ler_toml(caminho), str(caminho))
        origens.append(str(caminho))
    if caminho := perfil_da_edicao(ano, pasta):
        aplicar_perfil(bruto, ler_toml(caminho), str(caminho))
        origens.append(str(caminho))
    for nome, conteudo in perfis or []:
        aplicar_perfil(bruto, ler_toml(conteudo, nome) if not isinstance(conteudo, Path)
                       else ler_toml(conteudo), nome)
        origens.append(nome)
    try:
        return montar(bruto, tuple(origens), pesquisa=pesquisa, ano=ano,
                      perfis=tuple(perfis or ()), pasta=pasta)
    except ConfiguracaoInvalida as exc:
        aplicados = ", ".join(Path(o).name for o in origens[1:])
        raise ConfiguracaoInvalida(f"{exc}" + (f" (perfis aplicados: {aplicados})" if aplicados else "")) from None


def para_pesquisa(cfg: Configuracao, pesquisa: str) -> Configuracao:
    """A mesma configuração (edição e perfis enviados) recarregada para `pesquisa`."""
    if cfg.pesquisa == pesquisa:
        return cfg
    return carregar(ano=cfg.ano, perfis=list(cfg.perfis), pasta=cfg.pasta or PASTA_PADRAO, pesquisa=pesquisa)
