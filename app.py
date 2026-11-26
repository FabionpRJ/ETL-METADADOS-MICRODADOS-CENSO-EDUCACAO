"""Interface Streamlit do gerador de metadados do Censo Escolar (ETL_2.0).

    streamlit run app.py

Só monta a navegação; cada tela está em `interface/telas/`. A lógica está em
`censo_etl` (pipeline, configuração, análise) e em `censo_etl.servico`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Permite `streamlit run` a partir de outro diretório.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from interface import tema  # noqa: E402

st.set_page_config(page_title="Censo Escolar — Gerador de metadados", page_icon="📊", layout="wide",
                   initial_sidebar_state="expanded")
tema.aplicar_estilo()

PAGINAS = {
    "": [
        st.Page("interface/paginas/inicio.py", title="Início", icon=":material/home:", default=True),
    ],
    "Metadados": [
        st.Page("interface/paginas/gerar.py", title="Gerar metadados", icon=":material/play_circle:"),
        st.Page("interface/paginas/explorar.py", title="Explorar resultado", icon=":material/search:"),
    ],
    "Edição nova": [
        st.Page("interface/paginas/assistente.py", title="Assistente de nova edição",
                icon=":material/auto_fix_high:"),
        st.Page("interface/paginas/comparar.py", title="Comparar edições", icon=":material/compare_arrows:"),
    ],
    "Referência": [
        st.Page("interface/paginas/ajuda.py", title="Ajuda", icon=":material/help:"),
    ],
}

st.navigation(PAGINAS).run()
tema.rodape()
