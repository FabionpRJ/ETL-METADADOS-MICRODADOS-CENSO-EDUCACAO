"""Tela inicial: o que o app faz, o fluxo e por onde começar."""
from __future__ import annotations

import streamlit as st

from interface import tema
from interface.estado import sessao

PAGINAS = {
    "gerar": "interface/paginas/gerar.py",
    "explorar": "interface/paginas/explorar.py",
    "assistente": "interface/paginas/assistente.py",
    "comparar": "interface/paginas/comparar.py",
    "ajuda": "interface/paginas/ajuda.py",
}


def tela() -> None:
    """Desenha a página Início."""
    a = tema.aparencia()
    tema.cabecalho(a.titulo, a.subtitulo)
    s = sessao()
    if s.resultado is not None:
        st.success(f"Há um resultado nesta sessão: {s.resultado.n_json} JSON(s) da edição "
                   f"{s.ano or 'sem ano'}.")
        st.page_link(PAGINAS["explorar"], label="Explorar e revisar o resultado", icon=":material/search:")

    st.markdown("#### Como funciona")
    passos = st.columns(4)
    for coluna, (titulo, texto) in zip(passos, [
        ("1. Envie", "O ZIP oficial do INEP, ou o dicionário com o Caderno e os questionários que tiver."),
        ("2. Confira", "Veja o que cada arquivo e cada aba do dicionário virou — e o que ficou de fora."),
        ("3. Gere", "Escolha as tabelas. Sai um JSON por tabela, o censo.html e o relatório de casamento."),
        ("4. Revise", "Explore o resultado, rejeite casamentos duvidosos e baixe o pacote final."),
    ], strict=True):
        with coluna.container(border=True):
            st.markdown(f"**{titulo}**")
            st.caption(texto)
    st.page_link(PAGINAS["gerar"], label="Começar: Gerar metadados", icon=":material/play_circle:")

    st.markdown("#### Chegou uma edição nova?")
    st.markdown(
        "O INEP muda o pacote a cada ano: nomes, pastas, abas, até as tabelas. Antes de processar:\n"
        "- **Comparar edições** mostra o que mudou entre o dicionário do ano passado e o novo;\n"
        "- o **Assistente de nova edição** lista o que o ETL estranhou no pacote novo e gera um *perfil de "
        "edição* com as suas decisões — sem mexer no código.")
    c1, c2 = st.columns(2)
    c1.page_link(PAGINAS["comparar"], label="Comparar edições", icon=":material/compare_arrows:")
    c2.page_link(PAGINAS["assistente"], label="Assistente de nova edição", icon=":material/auto_fix_high:")

    with st.container(border=True):
        st.markdown("**Bom saber**")
        st.markdown(
            "- Só o **dicionário de variáveis** é obrigatório; Caderno e questionários enriquecem os metadados.\n"
            "- Os **microdados (CSVs) não são lidos**: por isso `case_count` sai 0.\n"
            "- Boa parte dos metadados semânticos vem de **casamento por similaridade**: revise antes de publicar.\n"
            "- Nada fica gravado no servidor; cada processamento usa uma pasta temporária.")
    st.page_link(PAGINAS["ajuda"], label="Ajuda: glossário dos campos e perguntas frequentes", icon=":material/help:")
