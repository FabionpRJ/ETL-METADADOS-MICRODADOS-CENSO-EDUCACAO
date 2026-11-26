"""Tela "Ajuda": a mesma documentação de docs/, para não duplicar texto."""
from __future__ import annotations

import re
from pathlib import Path

import streamlit as st

from interface import tema

DOCS = Path(__file__).resolve().parents[2] / "docs"
ABAS = (
    ("Glossário dos campos", "glossario.md"),
    ("Perguntas frequentes", "perguntas_frequentes.md"),
    ("Chegou uma edição nova", "nova_edicao.md"),
    ("Decisões de domínio", "decisoes.md"),
)
_LINK_RELATIVO = re.compile(r"\[([^\]]+)\]\((?!https?://|#)[^)]+\)")


def _markdown(nome: str) -> str:
    caminho = DOCS / nome
    if not caminho.is_file():
        return f"_Documento `docs/{nome}` não encontrado._"
    texto = caminho.read_text(encoding="utf-8")
    # Links entre arquivos de docs/ não funcionam dentro do app: fica o texto.
    return _LINK_RELATIVO.sub(r"**\1**", texto)


def tela() -> None:
    """Desenha a página Ajuda."""
    tema.cabecalho("Ajuda", "Glossário dos campos do Metadata Editor, perguntas frequentes e o roteiro para "
                            "uma edição nova. O mesmo conteúdo está em docs/, no repositório.")
    for aba, (_, nome) in zip(st.tabs([titulo for titulo, _ in ABAS]), ABAS, strict=True):
        with aba:
            st.markdown(_markdown(nome))
