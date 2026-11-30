"""Documentação para desenvolvedores dentro do app: leitura, busca e links.

Funções puras (sem Streamlit), testadas em `tests/test_documentacao_app.py`.
A tela (`interface/telas/ajuda.py`) só desenha o que estas funções devolvem.

O texto é um só: os arquivos de `docs/desenvolvimento/`, os mesmos que o
GitHub mostra, mais os documentos de `docs/` listados em `GUIAS_EXTRAS`
(as decisões de domínio), que entram no fim do seletor sem sair do lugar. Duas coisas não funcionam iguais no app e no GitHub, e são
tratadas aqui:

- **Links entre arquivos `.md`.** No app, um link que recarrega a página abre
  uma sessão nova e perde o que o usuário enviou. Por isso o link vira texto
  em destaque dizendo onde está o destino (o guia no seletor, a aba da Ajuda
  ou o arquivo do repositório); a troca de guia é feita pelo seletor e pelos
  botões da busca, que só mudam o estado da sessão.
- **Diagramas Mermaid.** O Streamlit não os renderiza e o app não busca nada
  na internet. O bloco vira uma parte "mermaid", que a tela mostra como
  código recolhível com a nota de que o GitHub o renderiza.

Os arquivos são lidos a cada chamada (são pequenos): um guia editado aparece
sem reiniciar o servidor.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from censo_etl.texto import normalizar

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "docs" / "desenvolvimento"
INDICE = "README.md"
# Documentos de docs/ que já são abas da página Ajuda.
ABAS_DA_AJUDA = {
    "glossario.md": "Glossário dos campos",
    "perguntas_frequentes.md": "Perguntas frequentes",
    "nova_edicao.md": "Chegou uma edição nova",
}
# Documentos de docs/ que aparecem como guias, depois dos de docs/desenvolvimento/.
GUIAS_EXTRAS = ("decisoes.md",)

_CERCA = re.compile(r"^(```|~~~)")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_CAMINHO_CODIGO = re.compile(r"`((?:censo_etl|interface|scripts|tests|config)/[\w/.-]*\w\.(?:py|toml|css|html))`")


@dataclass(frozen=True)
class Guia:
    """Um guia: arquivo de docs/desenvolvimento/ ou de GUIAS_EXTRAS (em docs/)."""
    arquivo: str
    titulo: str
    texto: str
    pasta: str = "docs/desenvolvimento"     # relativa à raiz do repositório


@dataclass(frozen=True)
class Resultado:
    """Um trecho que a busca encontrou."""
    arquivo: str
    titulo: str
    secao: str
    trecho: str


@dataclass(frozen=True)
class Parte:
    """Pedaço de um guia pronto para desenhar: "markdown" ou "mermaid"."""
    tipo: str
    conteudo: str


def _titulo(texto: str, arquivo: str) -> str:
    for linha in texto.splitlines():
        if linha.startswith("# "):
            return linha[2:].strip()
    return arquivo


def guias(pasta: Path = PASTA) -> list[Guia]:
    """Os guias: o índice primeiro, depois os demais pela ordem do nome (01_, 02_…)
    e, no fim, os de `GUIAS_EXTRAS` (que ficam na pasta acima)."""
    if not pasta.is_dir():
        return []
    arquivos = sorted(pasta.glob("*.md"), key=lambda p: (p.name != INDICE, p.name))
    saida = []
    for caminho in arquivos:
        texto = caminho.read_text(encoding="utf-8")
        saida.append(Guia(caminho.name, _titulo(texto, caminho.name), texto))
    for nome in GUIAS_EXTRAS:
        caminho = pasta.parent / nome
        if caminho.is_file() and nome not in {g.arquivo for g in saida}:
            texto = caminho.read_text(encoding="utf-8")
            saida.append(Guia(nome, _titulo(texto, nome), texto, "docs"))
    return saida


def _linhas_fora_de_codigo(texto: str):
    """(linha, está fora de bloco de código?) para cada linha."""
    for linha, bloco in _linhas_com_bloco(texto):
        yield linha, bloco is None


def _linhas_com_bloco(texto: str):
    """(linha, linguagem do bloco de código em que ela está — None fora de bloco)."""
    bloco: str | None = None
    for linha in texto.splitlines():
        if _CERCA.match(linha.strip()):
            bloco = (linha.strip()[3:].strip() or "texto") if bloco is None else None
            yield linha, bloco or "cerca"
            continue
        yield linha, bloco


def secoes(texto: str) -> list[str]:
    """Títulos `##` do guia, fora de blocos de código."""
    return [linha[3:].strip() for linha, fora in _linhas_fora_de_codigo(texto) if fora and linha.startswith("## ")]


def sumario(texto: str) -> str:
    """Lista em Markdown das seções `##` (vazio se houver menos de 3)."""
    lista = secoes(texto)
    return "\n".join(f"- {s}" for s in lista) if len(lista) >= 3 else ""


def buscar(lista: list[Guia], termo: str, limite: int = 20) -> list[Resultado]:
    """Ocorrências de `termo` (sem acento, sem caixa), uma por seção de guia.

    Procura no texto e nos blocos de comando, mas não dentro dos diagramas
    Mermaid (o trecho seria ilegível)."""
    alvo = normalizar(termo)
    if len(alvo) < 2:
        return []
    resultados: list[Resultado] = []
    for guia in lista:
        secao, vistos = guia.titulo, set()
        for linha, bloco in _linhas_com_bloco(guia.texto):
            if bloco is None and linha.startswith("## "):
                secao = linha[3:].strip()
            if bloco in ("mermaid", "cerca") or secao in vistos or alvo not in normalizar(linha):
                continue
            vistos.add(secao)
            texto = " ".join(linha.replace("`", "").replace("*", "").split())
            pos = normalizar(texto).find(alvo)
            inicio = max(0, pos - 60)
            trecho = ("…" if inicio else "") + texto[inicio:inicio + 160] + ("…" if len(texto) > inicio + 160 else "")
            resultados.append(Resultado(guia.arquivo, guia.titulo, secao, trecho))
            if len(resultados) >= limite:
                return resultados
    return resultados


def _url_codigo(caminho: str, repositorio_url: str) -> str:
    return f"{repositorio_url.rstrip('/')}/blob/main/{caminho}"


def _destino(texto: str, alvo: str, titulos: dict[str, str], repositorio_url: str,
             pasta: str = "docs/desenvolvimento") -> str:
    """Um link relativo (a partir de `pasta`) reescrito para não recarregar a página."""
    alvo_limpo = alvo.split("#")[0]
    nome = Path(alvo_limpo).name
    caminho = Path(pasta, alvo_limpo).as_posix()
    partes: list[str] = []
    for parte in caminho.split("/"):
        if parte == "..":
            if partes:
                partes.pop()
        elif parte not in ("", "."):
            partes.append(parte)
    caminho = "/".join(partes)
    if nome in titulos and caminho in (f"docs/desenvolvimento/{nome}", f"docs/{nome}") \
            and (caminho.startswith("docs/desenvolvimento/") or nome in GUIAS_EXTRAS):
        return f"**{texto}** (guia *{titulos[nome]}*, no seletor acima)"
    if caminho == f"docs/{nome}" and nome in ABAS_DA_AJUDA:
        return f"**{texto}** (aba *{ABAS_DA_AJUDA[nome]}* desta página)"
    if repositorio_url:
        return f"[{texto}]({_url_codigo(caminho, repositorio_url)})"
    return f"**{texto}** (`{caminho}` no repositório)"


def transformar_links(texto: str, titulos: dict[str, str], repositorio_url: str = "",
                      pasta: str = "docs/desenvolvimento") -> str:
    """Reescreve os links relativos (fora de blocos de código) para o app.

    Links `http(s)` ficam como estão. Com `repositorio_url`, os caminhos de
    código citados entre crases viram links para o arquivo no GitHub.
    """
    saida = []
    for linha, fora in _linhas_fora_de_codigo(texto):
        if fora:
            def reescrever(m: re.Match) -> str:
                rotulo, alvo = m.group(1), m.group(2)
                if alvo.startswith(("http://", "https://", "mailto:", "#")):
                    return m.group(0)
                return _destino(rotulo, alvo, titulos, repositorio_url, pasta)
            linha = _LINK.sub(reescrever, linha)
            if repositorio_url:
                linha = _CAMINHO_CODIGO.sub(
                    lambda m: f"[`{m.group(1)}`]({_url_codigo(m.group(1), repositorio_url)})", linha)
        saida.append(linha)
    return "\n".join(saida) + ("\n" if texto.endswith("\n") else "")


def separar_mermaid(texto: str) -> list[Parte]:
    """O texto em partes: Markdown e blocos ```mermaid (sem as cercas)."""
    partes: list[Parte] = []
    atual: list[str] = []
    diagrama: list[str] | None = None
    for linha in texto.splitlines():
        if diagrama is None and linha.strip().startswith("```mermaid"):
            if atual:
                partes.append(Parte("markdown", "\n".join(atual)))
            atual, diagrama = [], []
        elif diagrama is not None and linha.strip().startswith("```"):
            partes.append(Parte("mermaid", "\n".join(diagrama)))
            diagrama = None
        elif diagrama is not None:
            diagrama.append(linha)
        else:
            atual.append(linha)
    if diagrama is not None:          # cerca não fechada: mostra como estava
        atual += ["```mermaid", *diagrama]
    if atual:
        partes.append(Parte("markdown", "\n".join(atual)))
    return partes


def preparar(guia: Guia, lista: list[Guia], repositorio_url: str = "") -> list[Parte]:
    """O guia pronto para desenhar: links reescritos e diagramas separados."""
    titulos = {g.arquivo: g.titulo for g in lista}
    return separar_mermaid(transformar_links(guia.texto, titulos, repositorio_url, guia.pasta))
