"""censo.html: o guia dos microdados, uma página autocontida e sem rede.

Os dados vão como JSON no marcador `__APP_DATA__` do template, dentro de
`<script id="app-data" type="application/json">`, com as chaves `conceitos`,
`quadros`, `questionarios` e `dicionario` (idênticas às do ETL_1.0 com a
configuração padrão) e, por último, `meta` (pesquisa, títulos, edição, data de
geração, versão do ETL e contagens; docs/decisoes.md D20). Na saída completa
(D18), as notas de cada variável trazem também o que a linha do dicionário tem
a mais, e cada tabela ganha a chave `notas` (rodapé, legenda, títulos extras).

Os títulos, o subtítulo, a fonte e os botões de modo vêm de
`[textos.censo_html]` da configuração ativa (o perfil de cada pesquisa os
sobrescreve) e entram no template por marcadores, já escapados. Os modos do
Caderno de Conceitos somem quando o material não o publica (`tem_caderno`).

O que este módulo NÃO faz: ler PDFs nem o dicionário, decidir casamentos ou
saber qual pesquisa é qual (nenhum `if pesquisa == …`).
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import UTC, date, datetime
from pathlib import Path

from censo_etl import VERSAO
from censo_etl.configuracao import ativa
from censo_etl.configuracao.modelo import MODOS_DO_CADERNO, ModoCensoHtml, TextosCensoHtml
from censo_etl.dominio.modelos import TabelaDicionario
from censo_etl.dominio.tabelas import rotulo
from censo_etl.enriquecimento.valores_especiais import classificar_codigo_especial, frase_por_tipo
from censo_etl.saidas.metadata_editor import anos_coletados, notas_da_tabela, notas_da_variavel

TEMPLATE = Path(__file__).parent / "templates" / "censo_template.html"
MARCADOR = "__APP_DATA__"
_ABRE_APP_DATA = '<script id="app-data" type="application/json">'
# Marcadores de texto do template (valores escapados para HTML).
MARCADORES_TEXTO = ("__TITULO__", "__SUBTITULO__", "__FONTE__", "__NOME_CURTO__", "__MODOS__")
_MARCADORES_RE = re.compile("|".join(re.escape(m) for m in (*MARCADORES_TEXTO, MARCADOR)))
# Valores especiais distintos listados na legenda da página inicial.
_MAXIMO_VALORES_ESPECIAIS = 12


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


def modos_da_pagina(textos: TextosCensoHtml, tem_caderno: bool) -> tuple[ModoCensoHtml, ...]:
    """Os botões de modo da configuração, sem os do Caderno quando o material não o tem."""
    return tuple(m for m in textos.modos if tem_caderno or m.chave not in MODOS_DO_CADERNO)


def montar_ligacoes(questionarios_por_tabela: dict[str, list[str]],
                   conceitos: dict[str, dict[str, dict]]) -> dict:
    """`meta.ligacoes`: os questionários de cada tabela (ids do bloco `questionarios`)
    e o conceito casado a cada variável (`{tabela: {variável: título}}`, o mesmo
    de `var_concept`). Só o que existe entra."""
    return {
        "questionarios": {t: ids for t, ids in questionarios_por_tabela.items() if ids},
        "conceitos": {t: {v: c.get("conceito", "") for v, c in mapa.items() if c and c.get("conceito")}
                      for t, mapa in conceitos.items() if mapa},
    }


def contagens(conceitos: list[dict], quadros: list[dict], questionarios: list[dict],
              dicionario: list[dict]) -> dict[str, int]:
    """`meta.contagens`: o tamanho de cada bloco de dados."""
    return {
        "tabelas": len(dicionario),
        "variaveis": sum(len(t["variaveis"]) for t in dicionario),
        "conceitos": len(conceitos),
        "quadros": len(quadros),
        "questionarios": len(questionarios),
        "perguntas": sum(len(q["perguntas"]) for q in questionarios),
    }


def valores_especiais(dicionario: list[dict]) -> list[dict]:
    """Códigos especiais (pelo rótulo, como nos metadados: D1) e "(.)" de aplicabilidade.

    Para a legenda da página inicial: um item por código e natureza
    (`config/valores_especiais.toml`), com o rótulo mais comum, quantas outras
    redações do rótulo existem e quantas variáveis usam o código; dos mais
    usados aos menos."""
    achados: dict[tuple[str, str], dict] = {}
    nao_aplicavel = 0
    for tabela in dicionario:
        for v in tabela["variaveis"]:
            for c in v["categorias"]:
                if tipo := classificar_codigo_especial(c["rotulo"]):
                    item = achados.setdefault((c["valor"], tipo), {"valor": c["valor"], "tipo": tipo, "rotulos": {}})
                    item["rotulos"][c["rotulo"]] = item["rotulos"].get(c["rotulo"], 0) + 1
            if any(str(a).lstrip().startswith("(.)") for a in v["aplicabilidade"] or ()):
                nao_aplicavel += 1
    lista = []
    for item in achados.values():
        rotulos = sorted(item["rotulos"].items(), key=lambda r: (-r[1], r[0]))
        lista.append({"valor": item["valor"], "rotulo": rotulos[0][0], "outros_rotulos": len(rotulos) - 1,
                      "tipo": item["tipo"], "natureza": frase_por_tipo(item["tipo"]),
                      "variaveis": sum(n for _, n in rotulos)})
    lista.sort(key=lambda i: (-i["variaveis"], i["valor"]))
    lista = lista[:_MAXIMO_VALORES_ESPECIAIS]
    if nao_aplicavel:
        lista.append({"valor": "(.)", "rotulo": "Não aplicável", "outros_rotulos": 0, "tipo": "nao_aplicavel",
                      "natureza": "a variável não se aplica à unidade; o dicionário marca esses casos com (.)",
                      "variaveis": nao_aplicavel})
    return lista


def data_de_geracao() -> str:
    """Hoje, em ISO; `SOURCE_DATE_EPOCH` fixa a data para builds reprodutíveis."""
    if (epoca := os.environ.get("SOURCE_DATE_EPOCH", "")).isdigit():
        return datetime.fromtimestamp(int(epoca), UTC).date().isoformat()
    return date.today().isoformat()


def montar_meta(textos: TextosCensoHtml, pesquisa: str, ano: str | None, conceitos: list[dict],
                quadros: list[dict], questionarios: list[dict], dicionario: list[dict],
                ligacoes: dict | None = None) -> dict:
    """Bloco `meta` (D20): o que a página mostra no cabeçalho e na página inicial."""
    return {
        "pesquisa": pesquisa,
        "nome_curto": textos.nome_curto,
        "ano": ano,
        "titulo": textos.titulo_da_edicao(ano),
        "subtitulo": textos.subtitulo,
        "fonte": textos.fonte,
        "unidade": textos.unidade,
        "gerado_em": data_de_geracao(),
        "versao_etl": VERSAO,
        "contagens": contagens(conceitos, quadros, questionarios, dicionario),
        "valores_especiais": valores_especiais(dicionario),
        "ligacoes": ligacoes or {"questionarios": {}, "conceitos": {}},
    }


def retirar_conceitos(pagina: bytes, rejeitados: dict[str, set[str]]) -> bytes:
    """O censo.html sem o conceito casado das variáveis `{tabela: {variável}}` em `meta.ligacoes`.

    Para a revisão manual (D15): o conceito rejeitado não aparece mais no
    cartão da variável. Os quatro blocos de dados saem byte a byte iguais."""
    texto = pagina.decode("utf-8")
    inicio = texto.find(_ABRE_APP_DATA)
    fim = texto.find("</script>", inicio)
    if inicio < 0 or fim < 0 or not rejeitados:
        return pagina
    inicio += len(_ABRE_APP_DATA)
    dados = json.loads(texto[inicio:fim].replace("<\\/", "</"))
    ligados = dados.get("meta", {}).get("ligacoes", {}).get("conceitos", {})
    for tabela, variaveis in rejeitados.items():
        mapa = ligados.get(tabela, {})
        for variavel in variaveis:
            mapa.pop(variavel, None)
        if tabela in ligados and not mapa:
            del ligados[tabela]
    return (texto[:inicio] + _serializar(dados) + texto[fim:]).encode("utf-8")


def _serializar(dados: dict) -> str:
    # "</" escapado para o JSON não fechar o <script> antes da hora.
    return json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def _botoes_de_modo(modos: tuple[ModoCensoHtml, ...]) -> str:
    return "".join(
        f'<button type="button" class="mode-btn" data-mode="{html.escape(m.chave)}" '
        f'aria-pressed="false">{html.escape(m.rotulo)}</button>'
        for m in modos)


def gerar_censo_html(
    destino: Path,
    conceitos: list[dict],
    quadros: list[dict],
    questionarios: list[dict],
    dicionario: list[dict],
    *,
    pesquisa: str = "escolar",
    ano: str | None = None,
    tem_caderno: bool = True,
    ligacoes: dict | None = None,
) -> Path:
    """Grava o censo.html: os quatro blocos de dados, o `meta` e os textos da configuração.

    `ano` é a edição (a do prefixo `ceb2025_…`); `tem_caderno`, o do módulo de
    PDF do material (`TratadorMaterial.tem_caderno`); `ligacoes`, de `montar_ligacoes`."""
    template = TEMPLATE.read_text(encoding="utf-8")
    if MARCADOR not in template:
        raise ValueError(f"Marcador {MARCADOR!r} não encontrado em {TEMPLATE}.")
    textos = ativa().textos.censo_html
    meta = montar_meta(textos, pesquisa, ano, conceitos, quadros, questionarios, dicionario, ligacoes)
    # `meta` por último: o comparador de paridade confere os bytes do que vem antes.
    dados = {"conceitos": conceitos, "quadros": quadros,
             "questionarios": questionarios, "dicionario": dicionario, "meta": meta}
    texto = _serializar(dados)
    valores = {
        "__TITULO__": html.escape(meta["titulo"]),
        "__SUBTITULO__": html.escape(textos.subtitulo),
        "__FONTE__": html.escape(textos.fonte),
        "__NOME_CURTO__": html.escape(textos.nome_curto),
        "__MODOS__": _botoes_de_modo(modos_da_pagina(textos, tem_caderno)),
        MARCADOR: texto,
    }
    # Uma passada só: um texto de dado que contenha "__TITULO__" não é trocado.
    pagina = _MARCADORES_RE.sub(lambda m: valores[m.group(0)], template)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina, encoding="utf-8")
    return destino
