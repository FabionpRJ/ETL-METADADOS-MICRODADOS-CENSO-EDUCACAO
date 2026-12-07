"""censo.html: página autocontida com dicionário, Caderno e questionários.

Os dados vão como JSON no marcador `__APP_DATA__` do template, dentro de
`<script id="app-data" type="application/json">`, com quatro chaves:
`conceitos`, `quadros`, `questionarios`, `dicionario`. Cada modo da página só
aparece se a sua fonte veio preenchida.

O template é o do ETL_1.0 (docs/decisoes.md D14), escrito para o Censo
Escolar: para o Censo da Educação Superior, os textos fixos que nomeiam o
Censo Escolar são trocados na hora de gravar (`_TEXTOS_EDUCACAO_SUPERIOR`).
Na saída completa (D18), as notas de cada variável trazem também o que a
linha do dicionário tem a mais, e cada tabela ganha a chave `notas` (rodapé,
legenda, títulos extras), que vai no bloco de dados.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from censo_etl.configuracao import EDUCACAO_SUPERIOR
from censo_etl.dominio.modelos import TabelaDicionario
from censo_etl.dominio.tabelas import rotulo
from censo_etl.saidas.metadata_editor import anos_coletados, notas_da_tabela, notas_da_variavel

TEMPLATE = Path(__file__).parent / "templates" / "censo_template.html"
MARCADOR = "__APP_DATA__"

# Textos fixos do template que só valem para o Censo Escolar → Educação Superior.
_TEXTOS_EDUCACAO_SUPERIOR = (
    ("Caderno de Conceitos — Censo Escolar 2025", "Dicionário de Variáveis — Censo da Educação Superior"),
    ("Referência rápida de campos, categorias e quadros · 1ª etapa da coleta",
     "Referência rápida de variáveis e categorias"),
    ("Conteúdo extraído do <em>Dicionário de Variáveis da Educação Básica</em>",
     "Conteúdo extraído do <em>Dicionário de Variáveis do Censo da Educação Superior</em>"),
    ("Censo Escolar 2025", "Censo da Educação Superior"),
)


def montar_dicionario(tabelas: dict[str, TabelaDicionario]) -> list[dict]:
    """Bloco `dicionario`: uma entrada por aba, com as variáveis como estão na planilha."""
    blocos = []
    for chave, tabela in tabelas.items():
        completa = tabela.saida_completa
        bloco = {
            "id": chave,
            "titulo": tabela.rotulo or rotulo(chave),
            "fonte": tabela.titulo,
            "variaveis": [
                {
                    "ordem": v.ordem,
                    "nome": v.nome,
                    "descricao": v.descricao,
                    "tipo": v.tipo,
                    "tamanho": v.tamanho,
                    "universo": anos_coletados(v, completa),
                    "notas": "\n".join(notas_da_variavel(v, tabela.ano_dicionario, completa, para_html=True)),
                    "categorias": [{"valor": str(c), "rotulo": t}
                                   for c, t in sorted(v.rotulos_valor.items())],
                    "aplicabilidade": v.notas_aplicabilidade,
                }
                for v in tabela.variaveis
            ],
        }
        if completa and (notas := notas_da_tabela(tabela)):
            bloco["notas"] = notas
        blocos.append(bloco)
    return blocos


def montar_questionario(tabela: str, pdf: Path, perguntas: list[dict]) -> dict:
    """Título = nome do arquivo sem o ano final ("Turma 2025" → "Turma")."""
    titulo = re.sub(r"\s*\d{4}$", "", pdf.stem).strip() or pdf.stem
    return {"id": tabela, "titulo": titulo, "perguntas": perguntas}


def gerar_censo_html(
    destino: Path,
    conceitos: list[dict],
    quadros: list[dict],
    questionarios: list[dict],
    dicionario: list[dict],
    pesquisa: str = "escolar",
) -> Path:
    """Grava o censo.html com os quatro blocos de dados no template."""
    template = TEMPLATE.read_text(encoding="utf-8")
    if MARCADOR not in template:
        raise ValueError(f"Marcador {MARCADOR!r} não encontrado em {TEMPLATE}.")
    if pesquisa == EDUCACAO_SUPERIOR:
        for antigo, novo in _TEXTOS_EDUCACAO_SUPERIOR:
            template = template.replace(antigo, novo)
    dados = {"conceitos": conceitos, "quadros": quadros,
             "questionarios": questionarios, "dicionario": dicionario}
    # "</" escapado para o JSON não fechar o <script> antes da hora.
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(template.replace(MARCADOR, texto), encoding="utf-8")
    return destino
