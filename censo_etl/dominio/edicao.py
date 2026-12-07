"""Ano da edição e nomes dos artefatos de saída.

A saída segue a convenção da publicação do INEP, qualquer que seja o formato
do insumo:

    ceb2025_microdados_tabela_de_gestor_import_metadata_editor.json
    └┬┘└─┬┘ └────┬───┘ └───────┬───────┘
     │   │       │             └─ nome da aba do dicionário ("Tabela_de_Gestor");
     │   │       │                numa tabela montada à mão, Tabela.base_saida
     │   │       └─ fixo
     │   └─ ano da edição (vazio se não determinado — nunca inventado)
     └─ prefixo da edição (config/textos.toml, `prefixo_edicao`)
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from censo_etl.configuracao import (  # noqa: F401 (PESQUISAS: reexportado)
    EDUCACAO_SUPERIOR,
    ESCOLAR,
    PESQUISAS,
    ativa,
)
from censo_etl.dominio.tabelas import por_chave
from censo_etl.insumos.leitura_csv import primeiras_linhas
from censo_etl.texto import sem_acento

ANO_VALIDO = range(1990, 2101)

# Qual censo do INEP publicou os insumos: ESCOLAR ou EDUCACAO_SUPERIOR
# (PESQUISAS). Definidos na configuração, que aplica o perfil de cada pesquisa.


def detectar_pesquisa(nomes) -> str:
    """`EDUCACAO_SUPERIOR` se algum nome (dicionário, zip…) traz um marcador de
    `textos.marcadores_educacao_superior`; senão `ESCOLAR`.

    Ex.: "dicionário_dados_educação_superior_2023.xlsx",
    "microdados_censo_da_educacao_superior_2023.zip"."""
    marcadores = [_nome_comparavel(m) for m in ativa().textos.marcadores_educacao_superior]
    for nome in nomes:
        if nome is None:
            continue
        texto = _nome_comparavel(Path(str(nome)).name)
        if any(m and m in texto for m in marcadores):
            return EDUCACAO_SUPERIOR
    return ESCOLAR


def _nome_comparavel(texto: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sem_acento(texto).lower()).split())


def prefixo_edicao(ano: str | int | None) -> str:
    """`ceb2025_`, ou `ceb_` sem ano."""
    prefixo = ativa().textos.prefixo_edicao
    return f"{prefixo}{ano}_" if ano else f"{prefixo}_"


def base_saida_de_aba(aba: str) -> str | None:
    """Nome da aba em forma de arquivo: "Tabela_de_Matrícula" → "tabela_de_matricula",
    "Cadastro Escolas" → "cadastro_escolas". Sem o "microdados_" inicial, que o
    nome de saída já tem."""
    base = re.sub(r"[^a-z0-9]+", "_", sem_acento(aba).lower()).strip("_")
    return re.sub(r"^microdados_", "", base) or None


def nome_saida(tabela: str, ano: str | int | None, base: str | None = None) -> str:
    """Nome-base do artefato de uma tabela, ex. `ceb2025_microdados_tabela_de_gestor`.

    `base` é o nome da aba (`base_saida_de_aba`); sem ela, o do registro."""
    if not base:
        conhecida = por_chave().get(tabela)
        base = conhecida.base_saida if conhecida else f"tabela_{tabela}"
    return f"{prefixo_edicao(ano)}microdados_{base}"


def nome_saida_json(tabela: str, ano: str | int | None, base: str | None = None) -> str:
    """Nome do JSON de importação de uma tabela."""
    return f"{nome_saida(tabela, ano, base)}_import_metadata_editor.json"


def nome_saida_sav(tabela: str, ano: str | int | None, base: str | None = None) -> str:
    """Nome do `.sav` que o JSON declara em `datafile.file_name`."""
    return f"{nome_saida(tabela, ano, base)}.sav"


def nome_censo_html(ano: str | int | None) -> str:
    """`ceb<ano>_censo.html`."""
    return f"{prefixo_edicao(ano)}censo.html"


def nome_relatorio(ano: str | int | None) -> str:
    """`ceb<ano>_relatorio_casamento.csv`."""
    return f"{prefixo_edicao(ano)}relatorio_casamento.csv"


def ano_de_texto(texto: str) -> str | None:
    """Último ano plausível no texto."""
    achados = [a for a in re.findall(r"(?:19|20)\d{2}", str(texto)) if int(a) in ANO_VALIDO]
    return achados[-1] if achados else None


def ano_do_csv(caminho: Path) -> str | None:
    """Valor de `NU_ANO_CENSO` (ou coluna com `ANO_CENSO`) na 1ª linha de dados."""
    try:
        colunas, valores = primeiras_linhas(caminho)
    except OSError:
        return None
    for i, coluna in enumerate(colunas):
        if "ANO_CENSO" in coluna and i < len(valores):
            valor = valores[i]
            if valor.isdigit() and int(valor) in ANO_VALIDO:
                return valor
    return None


def detectar_ano_censo(pasta_csv: Path | None = None, nomes_extra=None) -> str | None:
    """Ano da edição, na ordem: `NU_ANO_CENSO` nos dados → nome dos CSVs →
    `nomes_extra`. Entre vários candidatos vence o mais frequente; sem nenhum,
    None."""
    candidatos: list[str] = []
    if pasta_csv and pasta_csv.is_dir():
        csvs = sorted(pasta_csv.rglob("*.csv"))
        candidatos = [a for c in csvs if (a := ano_do_csv(c))]
        if not candidatos:
            candidatos = [a for c in csvs if (a := ano_de_texto(c.stem))]
    if not candidatos:
        candidatos = [a for n in (nomes_extra or [])
                      if n and (a := ano_de_texto(Path(str(n)).stem))]
    if not candidatos:
        return None
    return Counter(candidatos).most_common(1)[0][0]


def detectar_ano_em_cascata(dicionario: Path, outros_nomes) -> str | None:
    """O dicionário decide sozinho; os demais insumos só entram se ele não tiver ano.

    Por maioria simples, um dicionário de 2026 com Caderno e questionários de
    2025 sairia carimbado 2025.
    """
    return (detectar_ano_censo(nomes_extra=[dicionario])
            or detectar_ano_censo(nomes_extra=list(outros_nomes)))
