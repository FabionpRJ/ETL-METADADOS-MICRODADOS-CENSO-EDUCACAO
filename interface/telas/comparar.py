"""Tela "Comparar edições": o que mudou entre os dicionários de dois anos."""
from __future__ import annotations

import streamlit as st

from censo_etl.analise.comparacao_edicoes import ROTULO_MUDANCA, comparar_dicionarios
from censo_etl.insumos.pacote import inspecionar_zip, ler_membro_zip
from interface import tema
from interface.componentes import baixar
from interface.estado import ArquivoEnviado
from interface.insumos import memo


def _dicionario(rotulo: str, chave: str) -> ArquivoEnviado | None:
    upload = st.file_uploader(rotulo, type=["xlsx", "zip"], key=chave,
                              help="O dicionário (.xlsx) ou o ZIP oficial do INEP, de onde ele é tirado.")
    if upload is None:
        return None
    arquivo = ArquivoEnviado.de_upload(upload)
    if not arquivo.nome.lower().endswith(".zip"):
        return arquivo
    info = memo(f"info:{arquivo.impressao}", lambda: inspecionar_zip(arquivo.arquivo()))
    if info is None or not info.dicionario:
        st.error(f"{arquivo.nome}: zip ilegível ou sem dicionário.")
        return None
    return ArquivoEnviado(info.dicionario, ler_membro_zip(arquivo.arquivo(), info.dicionario))


def tela() -> None:
    """Desenha a página Comparar edições."""
    tema.cabecalho("Comparar edições",
                   "Abas novas, removidas ou renomeadas e variáveis que entraram, saíram ou mudaram entre "
                   "dois dicionários — antes de processar uma edição nova.")
    esquerda, direita = st.columns(2)
    with esquerda:
        antigo = _dicionario("Edição anterior", "cmp_antigo")
    with direita:
        novo = _dicionario("Edição nova", "cmp_novo")
    if not (antigo and novo):
        st.info("Envie os dois dicionários (ou os dois ZIPs).")
        return
    try:
        c = memo(f"cmp:{antigo.impressao}:{novo.impressao}",
                  lambda: comparar_dicionarios(antigo.dados, novo.dados))
    except Exception as exc:
        st.error(f"Não foi possível ler os dicionários: {exc}")
        return

    st.markdown(f"**{c.ano_antigo or '?'} → {c.ano_novo or '?'}**")
    totais = {m: sum(1 for d in c.diferencas if d.mudanca == m) for m in ROTULO_MUDANCA}
    colunas = st.columns(len(totais))
    for coluna, (mudanca, n) in zip(colunas, totais.items(), strict=True):
        coluna.metric(ROTULO_MUDANCA[mudanca], n)

    st.markdown("##### Tabelas")
    st.dataframe([{"Tabela": p.rotulo, "Situação": p.situacao, "Aba anterior": p.aba_antiga or "—",
                   "Aba nova": p.aba_nova or "—", "Variáveis": f"{p.n_antigas} → {p.n_novas}",
                   "Em comum": f"{p.similaridade:.0%}" if p.similaridade is not None else "—",
                   "Como foi pareada": p.como} for p in c.pares], hide_index=True, width="stretch")

    st.markdown("##### Variáveis")
    a, b = st.columns(2)
    tabelas = a.multiselect("Tabelas", [p.rotulo for p in c.pares], placeholder="todas")
    mudancas = b.multiselect("Mudanças", list(ROTULO_MUDANCA), format_func=ROTULO_MUDANCA.get,
                             placeholder="todas")
    linhas = [d for d in c.diferencas
              if (not tabelas or d.tabela in tabelas) and (not mudancas or d.mudanca in mudancas)]
    st.dataframe([{"Tabela": d.tabela, "Variável": d.variavel, "Mudança": ROTULO_MUDANCA[d.mudanca],
                   "Detalhe": d.detalhe} for d in linhas], hide_index=True, width="stretch", height=420)
    baixar("Baixar as diferenças (CSV)", c.csv_bytes(),
           f"comparacao_{c.ano_antigo or 'antiga'}_{c.ano_novo or 'nova'}.csv", chave="baixar_cmp")
