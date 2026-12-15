"""Rótulos de campo dos formulários "MÓDULO" do Censo da Educação Superior.

    [{"numero": "", "texto": "Nome do Curso"}, ...]

Os formulários do Anexo II (MÓDULO IES, CURSO, DOCENTE, ALUNO) não numeram
as perguntas e põem até dois rótulos por linha. Rótulo e alternativa usam a
mesma fonte e o mesmo corpo; o que os separa é o desenho: **cada alternativa
tem um marcador (círculo ou caixa) logo à esquerda**, o rótulo não. Então:

1. palavras → linhas (mesmo topo) → trechos (cortados por vão horizontal);
2. descarta cabeçalho de página (corpo grande), título de seção (negrito ou
   caixa alta), texto sobreposto (duas camadas de texto no mesmo lugar) e
   alternativas (marcador à esquerda);
3. trecho que começa em minúscula, "(" ou "-" logo abaixo de um rótulo da
   mesma coluna é continuação dele; sem rótulo acima, é fragmento e cai fora.

O núcleo (`rotulos_de_palavras`) é função pura sobre as palavras e os
marcadores, testável sem PDF. `numero` fica vazio: o documento não numera.

O que este módulo NÃO faz: ler o Caderno (o CES não tem) nem casar rótulos com
variáveis (`enriquecimento/casamento`).
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from censo_etl.leitores.pdf.comum.texto import texto_garbled
from censo_etl.leitores.pdf.contrato import Questao

log = logging.getLogger(__name__)

# Calibrados nos formulários de 2025 (Swiss721 10 pt; cabeçalho Humanist 16 pt).
_TOL_LINHA = 3.0         # pt: palavras com topo a até 3 pt são da mesma linha
_VAO_TRECHO = 12.0       # pt: vão maior que isso separa dois trechos na linha
_TOL_COLUNA = 4.0        # pt: continuação começa no mesmo x do rótulo de cima
_VAO_CONTINUACAO = 6.0   # pt: e no máximo 6 pt abaixo dele
_CORPO_CABECALHO = 14.0  # pt: "CENSO DA EDUCAÇÃO SUPERIOR 2025", "MÓDULO CURSO"
_MARCADOR_MAX = 25.0     # pt: círculo/caixa de alternativa (o de 2025 tem 18 × 11)
_MARCADOR_DISTANCIA = 10.0   # pt: o marcador termina até 10 pt antes do texto
_LARGURA_SOBREPOSTO = 0.35   # largura por caractere abaixo de 0,35 × corpo: duas camadas


@dataclass
class _Trecho:
    texto: str
    x0: float
    top: float
    bottom: float
    corpo: float
    negrito: bool
    sobreposto: bool


def _linhas(palavras: list[dict]) -> list[list[dict]]:
    linhas: list[list[dict]] = []
    atual: list[dict] = []
    topo = None
    for w in sorted(palavras, key=lambda w: (w["top"], w["x0"])):
        if topo is None or abs(w["top"] - topo) <= _TOL_LINHA:
            atual.append(w)
            topo = w["top"] if topo is None else topo
        else:
            linhas.append(sorted(atual, key=lambda x: x["x0"]))
            atual, topo = [w], w["top"]
    if atual:
        linhas.append(sorted(atual, key=lambda x: x["x0"]))
    return linhas


def _sobreposta(w: dict) -> bool:
    texto = w["text"]
    return len(texto) >= 4 and (w["x1"] - w["x0"]) / len(texto) < _LARGURA_SOBREPOSTO * w.get("size", 10.0)


def _trechos(linha: list[dict]) -> list[_Trecho]:
    grupos: list[list[dict]] = [[linha[0]]]
    for w in linha[1:]:
        if w["x0"] - grupos[-1][-1]["x1"] > _VAO_TRECHO:
            grupos.append([w])
        else:
            grupos[-1].append(w)
    return [
        _Trecho(
            texto=" ".join(" ".join(w["text"] for w in g).split()),
            x0=g[0]["x0"], top=min(w["top"] for w in g), bottom=max(w["bottom"] for w in g),
            corpo=max(w.get("size", 0.0) for w in g),
            negrito=all("Bold" in w.get("fontname", "") for w in g),
            sobreposto=any(_sobreposta(w) for w in g),
        )
        for g in grupos
    ]


def _eh_alternativa(t: _Trecho, marcadores: Sequence[dict]) -> bool:
    return any(t.x0 - _MARCADOR_DISTANCIA <= m["x1"] <= t.x0 + 1 and m["top"] < t.bottom and m["bottom"] > t.top
               for m in marcadores)


def _descartar(t: _Trecho, marcadores: Sequence[dict]) -> bool:
    return (t.corpo >= _CORPO_CABECALHO or t.negrito or t.sobreposto or len(t.texto) < 2
            or t.texto.isupper() or texto_garbled(t.texto) or _eh_alternativa(t, marcadores))


def _continuacao(texto: str) -> bool:
    return texto[:1].islower() or texto[:1] in "(-"


def rotulos_de_palavras(palavras: list[dict], marcadores: Sequence[dict] = ()) -> list[str]:
    """Rótulos de campo de uma página, na ordem de leitura.

    `palavras`: dicts com `text`, `x0`, `x1`, `top`, `bottom` e, se houver,
    `size` e `fontname` (o formato de `pdfplumber.Page.extract_words`).
    `marcadores`: bboxes (`x0`, `x1`, `top`, `bottom`) dos círculos e caixas
    das alternativas.
    """
    rotulos: list[list] = []          # [texto, x0, bottom]
    for linha in _linhas(palavras):
        for t in _trechos(linha):
            if _descartar(t, marcadores):
                continue
            if _continuacao(t.texto):
                acima = [r for r in rotulos
                         if abs(r[1] - t.x0) <= _TOL_COLUNA and 0 <= t.top - r[2] <= _VAO_CONTINUACAO]
                if acima:
                    acima[-1][0] += " " + t.texto
                    acima[-1][2] = t.bottom
                continue
            rotulos.append([t.texto, t.x0, t.bottom])
    return [r[0] for r in rotulos]


def _marcadores(page) -> list[dict]:
    return [o for o in (*page.curves, *page.rects)
            if o["x1"] - o["x0"] <= _MARCADOR_MAX and o["bottom"] - o["top"] <= _MARCADOR_MAX]


def extrair_questionario(pdf_path: Path) -> list[Questao]:
    """Rótulos de campo do formulário, sem repetição (a 1ª ocorrência vale)."""
    import pdfplumber

    rotulos: list[str] = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                palavras = page.extract_words(x_tolerance=2, extra_attrs=["fontname", "size"])
                rotulos += rotulos_de_palavras(palavras, _marcadores(page))
                page.close()  # o pdfplumber guarda o layout de cada página até fechar o PDF
    except Exception as exc:
        log.warning("Erro ao ler %s: %s", pdf_path.name, exc)
        return []

    perguntas: list[Questao] = []
    vistos: set[str] = set()
    for texto in rotulos:
        if texto.lower() not in vistos:
            vistos.add(texto.lower())
            perguntas.append({"numero": "", "texto": texto})
    if perguntas:
        log.info("%s: %d rótulo(s) de campo extraído(s) do formulário.", pdf_path.name, len(perguntas))
    else:
        log.warning("%s: nenhum rótulo de campo extraído do formulário — var_qstn_qstnlit ficará "
                    "vazio para as tabelas que dependem dele.", pdf_path.name)
    return perguntas
