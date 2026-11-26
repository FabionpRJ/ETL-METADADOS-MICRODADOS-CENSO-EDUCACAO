"""Aparência: estilo, cabeçalho, indicador de etapas e rodapé.

Todo o CSS está em `interface/estilo.css`; as cores-base vêm do tema do
Streamlit (`.streamlit/config.toml`). Textos de título e logo em
`config/interface.toml`.
"""
from __future__ import annotations

import html
import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
FEITO, ATENCAO, ATUAL, PENDENTE = "feito", "atencao", "atual", "pendente"
_MARCA = {FEITO: "✓", ATENCAO: "!", ATUAL: "", PENDENTE: ""}
_LEITURA = {FEITO: "concluída", ATENCAO: "com pendências", ATUAL: "em andamento", PENDENTE: "não iniciada"}


@dataclass(frozen=True)
class Aparencia:
    """Textos e logo da interface, de config/interface.toml."""
    titulo: str
    subtitulo: str
    logo: str
    rodape: str
    repositorio_url: str = ""     # com ele, caminhos de código na Ajuda viram links para o GitHub


@cache
def aparencia() -> Aparencia:
    """Lê config/interface.toml uma vez por processo."""
    caminho = RAIZ / "config" / "interface.toml"
    dados = tomllib.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {}
    return Aparencia(
        titulo=dados.get("titulo", "Gerador de metadados do Censo Escolar"),
        subtitulo=dados.get("subtitulo", ""),
        logo=dados.get("logo", ""),
        rodape=dados.get("rodape", ""),
        repositorio_url=dados.get("repositorio_url", ""),
    )


@cache
def _css() -> str:
    return (Path(__file__).parent / "estilo.css").read_text(encoding="utf-8")


def aplicar_estilo() -> None:
    """Injeta o CSS de estilo.css e o logo, se configurado."""
    st.html(f"<style>{_css()}</style>")
    logo = aparencia().logo
    if logo and (RAIZ / logo).is_file():
        st.logo(str(RAIZ / logo))


def cabecalho(titulo: str, subtitulo: str = "") -> None:
    """Faixa azul de título da página."""
    st.html(f'<div class="etl-cabecalho" role="banner"><h1>{html.escape(titulo)}</h1>'
            + (f"<p>{html.escape(subtitulo)}</p>" if subtitulo else "") + "</div>")


def etapas(itens: list[tuple[str, str]]) -> None:
    """Indicador horizontal: [(rótulo, estado)], estado em FEITO/ATENCAO/ATUAL/PENDENTE.

    Cada etapa diz o estado em texto também (leitores de tela; não depende de cor).
    """
    partes = []
    for i, (rotulo, estado) in enumerate(itens, start=1):
        marca = _MARCA[estado] or str(i)
        partes.append(f'<li class="etl-etapa {estado}" aria-label="Etapa {i}: {html.escape(rotulo)}, '
                      f'{_LEITURA[estado]}"><span class="etl-marca">{marca}</span>{html.escape(rotulo)}</li>')
    st.html(f'<ol class="etl-etapas">{"".join(partes)}</ol>')


def secao(numero: int | str, titulo: str) -> None:
    """Título de seção numerado (etapas de Gerar metadados)."""
    st.html(f'<div class="etl-secao"><span class="etl-numero">{numero}</span>'
            f"<h3>{html.escape(titulo)}</h3></div>")


def cartao_arquivo(nome: str, detalhe: str) -> None:
    """Cartão de um arquivo já enviado (nome e detalhe)."""
    st.html(f'<div class="etl-arquivo">📄 <strong>{html.escape(nome)}</strong> '
            f"<small>· {html.escape(detalhe)}</small></div>")


def rodape() -> None:
    """Rodapé com o texto de config/interface.toml."""
    if texto := aparencia().rodape:
        st.html(f'<div class="etl-rodape">{html.escape(texto)}</div>')


def tamanho_legivel(n: int) -> str:
    """Bytes em B/KB/MB/GB, com vírgula decimal."""
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidade == "GB":
            return f"{n:.0f} {unidade}" if unidade == "B" else f"{n:.1f} {unidade}".replace(".", ",")
        n /= 1024
    return f"{n} B"
