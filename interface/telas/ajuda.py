"""Tela "Ajuda": a mesma documentação de docs/, para não duplicar texto.

Três abas para quem usa o app (glossário, perguntas frequentes, roteiro de
edição nova) e uma para quem mantém o código, "Documentação para
desenvolvedores", com os guias de docs/desenvolvimento/ e as decisões de
domínio (docs/decisoes.md) no mesmo seletor (a lógica de leitura, busca e
links está em `interface/documentacao.py`).
"""
from __future__ import annotations

import re
from pathlib import Path

import streamlit as st

from interface import documentacao, tema
from interface.estado import ligar, sessao

DOCS = Path(__file__).resolve().parents[2] / "docs"
ABAS = (
    ("Glossário dos campos", "glossario.md"),
    ("Perguntas frequentes", "perguntas_frequentes.md"),
    ("Chegou uma edição nova", "nova_edicao.md"),
)
ABA_DESENVOLVEDORES = "Documentação para desenvolvedores"
_LINK_RELATIVO = re.compile(r"\[([^\]]+)\]\((?!https?://|#)[^)]+\)")


def _markdown(nome: str) -> str:
    caminho = DOCS / nome
    if not caminho.is_file():
        return f"_Documento `docs/{nome}` não encontrado._"
    texto = caminho.read_text(encoding="utf-8")
    # Links entre arquivos de docs/ não funcionam dentro do app: fica o texto.
    return _LINK_RELATIVO.sub(r"**\1**", texto)


def _abrir_guia(arquivo: str) -> None:
    """Callback da busca: troca o guia sem recarregar a página e limpa a busca."""
    sessao().guia_dev = arquivo
    st.session_state["w_guia_dev"] = arquivo
    st.session_state["busca_dev"] = ""


def _busca(lista: list[documentacao.Guia]) -> None:
    termo = st.text_input("Buscar na documentação", key="busca_dev",
                          placeholder="ex.: ContextVar, paridade, perfil, AppTest")
    if not termo:
        return
    resultados = documentacao.buscar(lista, termo)
    if not resultados:
        st.caption(f"Nada encontrado para “{termo}”.")
        return
    st.caption(f"{len(resultados)} trecho(s) — clique para abrir o guia.")
    for i, r in enumerate(resultados):
        st.button(f"{r.titulo} › {r.secao}", key=f"busca_dev_{i}", on_click=_abrir_guia, args=(r.arquivo,),
                  type="tertiary", icon=":material/article:")
        st.caption(r.trecho)
    st.divider()


def _documentacao_desenvolvedores() -> None:
    lista = documentacao.guias()
    if not lista:
        st.info("A pasta docs/desenvolvimento/ não foi encontrada.")
        return
    st.caption("Para quem mantém o código: como o ETL funciona, como mudar com segurança e as decisões de "
               "domínio que não se mudam sem o dono do conteúdo. O mesmo texto está em docs/desenvolvimento/ "
               "e docs/decisoes.md no repositório (com os diagramas renderizados no GitHub).")
    s = sessao()
    titulos = {g.arquivo: g.titulo for g in lista}
    if s.guia_dev not in titulos:
        s.guia_dev = lista[0].arquivo
        st.session_state.pop("w_guia_dev", None)
    _busca(lista)
    arquivo = ligar("guia_dev", st.selectbox, "Guia", options=list(titulos), format_func=titulos.get)
    guia = next(g for g in lista if g.arquivo == arquivo)
    if sumario := documentacao.sumario(guia.texto):
        with st.expander("Nesta página"):
            st.markdown(sumario)
    repositorio = tema.aparencia().repositorio_url
    for parte in documentacao.preparar(guia, lista, repositorio):
        if parte.tipo == "mermaid":
            with st.expander("Diagrama (renderizado no GitHub)", icon=":material/account_tree:"):
                st.code(parte.conteudo, language="mermaid")
                if repositorio:
                    st.markdown(f"[Ver o diagrama no GitHub]"
                                f"({repositorio.rstrip('/')}/blob/main/{guia.pasta}/{guia.arquivo})")
        else:
            st.markdown(parte.conteudo)


def tela() -> None:
    """Desenha a página Ajuda."""
    tema.cabecalho("Ajuda", "Glossário dos campos do Metadata Editor, perguntas frequentes, o roteiro para "
                            "uma edição nova e a documentação para quem mantém o código (com as "
                            "decisões de domínio). O mesmo conteúdo "
                            "está em docs/, no repositório.")
    abas = st.tabs([titulo for titulo, _ in ABAS] + [ABA_DESENVOLVEDORES])
    for aba, (_, nome) in zip(abas, ABAS, strict=False):
        with aba:
            st.markdown(_markdown(nome))
    with abas[-1]:
        _documentacao_desenvolvedores()
