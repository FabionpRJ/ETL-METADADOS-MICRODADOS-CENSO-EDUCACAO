"""Gera docs/desenvolvimento/08_referencia_dos_modulos.md a partir do código.

    python scripts/gerar_referencia.py            # grava o arquivo
    python scripts/gerar_referencia.py --verificar  # só confere; sai com 1 se estiver desatualizado

Lê `censo_etl/` e `interface/` com `ast` — sem importar nem executar nada — e
escreve, por módulo, a docstring e as classes e funções públicas (assinatura e
primeira linha da docstring). A saída é determinística: mesma árvore, mesmo
arquivo, byte a byte. `tests/test_documentacao.py` confere que o arquivo
versionado está em dia.

O que não tem docstring aparece marcado com "(sem docstring)" e é listado na
saída do script.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "docs" / "desenvolvimento" / "08_referencia_dos_modulos.md"
PACOTES = (
    ("censo_etl", "Núcleo — `censo_etl/`", "Sem Streamlit; usado pela interface, pela CLI e pelos testes."),
    ("interface", "Interface — `interface/`", "Streamlit: telas, sessão, componentes e tema."),
)
SEM_DOCSTRING = "_(sem docstring)_"


def _primeira_linha(docstring: str | None) -> str:
    if not docstring:
        return SEM_DOCSTRING
    return " ".join(docstring.strip().split("\n\n")[0].split())


def _assinatura(no: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    retorno = f" -> {ast.unparse(no.returns)}" if no.returns else ""
    return f"{no.name}({ast.unparse(no.args)}){retorno}"


def _publico(nome: str) -> bool:
    return not nome.startswith("_")


def _modulos(pacote: str) -> list[Path]:
    return sorted((RAIZ / pacote).rglob("*.py"), key=lambda p: p.relative_to(RAIZ).as_posix())


def descrever_modulo(caminho: Path) -> tuple[list[str], list[str]]:
    """Linhas de Markdown do módulo e os nomes sem docstring."""
    relativo = caminho.relative_to(RAIZ).as_posix()
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    faltam: list[str] = []
    docstring = ast.get_docstring(arvore)
    if not docstring:
        faltam.append(relativo)
    linhas = [f"### [`{relativo}`](../../{relativo})", ""]
    linhas += [docstring.strip() if docstring else SEM_DOCSTRING, ""]
    itens: list[str] = []
    for no in arvore.body:
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and _publico(no.name):
            if not ast.get_docstring(no):
                faltam.append(f"{relativo}:{no.name}")
            itens.append(f"- `{_assinatura(no)}` — {_primeira_linha(ast.get_docstring(no))}")
        elif isinstance(no, ast.ClassDef) and _publico(no.name):
            if not ast.get_docstring(no):
                faltam.append(f"{relativo}:{no.name}")
            itens.append(f"- classe `{no.name}` — {_primeira_linha(ast.get_docstring(no))}")
            for metodo in no.body:
                if isinstance(metodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and _publico(metodo.name) \
                        and ast.get_docstring(metodo):
                    itens.append(f"  - `{_assinatura(metodo)}` — {_primeira_linha(ast.get_docstring(metodo))}")
    if itens:
        linhas += ["Público:", "", *itens, ""]
    return linhas, faltam


def gerar() -> tuple[str, list[str]]:
    """Texto do arquivo e a lista do que está sem docstring."""
    linhas = [
        "# Referência dos módulos",
        "",
        "> **Gerado automaticamente** por `scripts/gerar_referencia.py` a partir das",
        "> docstrings do código. Não edite à mão: mude a docstring e rode",
        "> `python scripts/gerar_referencia.py`. Um teste falha se este arquivo",
        "> estiver desatualizado.",
        "",
        "Para cada módulo: o que ele faz (a docstring) e o que ele expõe — funções e",
        "classes públicas, com a assinatura e a primeira linha da docstring. Nomes",
        "com `_` inicial são internos ao módulo e ficam de fora.",
        "",
    ]
    faltam: list[str] = []
    for pacote, titulo, descricao in PACOTES:
        linhas += [f"## {titulo}", "", descricao, ""]
        for caminho in _modulos(pacote):
            texto, sem = descrever_modulo(caminho)
            linhas += texto
            faltam += sem
    return "\n".join(linhas).rstrip() + "\n", faltam


def main(argv: list[str]) -> int:
    texto, faltam = gerar()
    if "--verificar" in argv:
        if not DESTINO.is_file() or DESTINO.read_text(encoding="utf-8") != texto:
            print(f"{DESTINO.relative_to(RAIZ)} está desatualizado: rode python scripts/gerar_referencia.py")
            return 1
        print("Referência em dia.")
    else:
        DESTINO.parent.mkdir(parents=True, exist_ok=True)
        DESTINO.write_text(texto, encoding="utf-8")
        print(f"Gravado: {DESTINO.relative_to(RAIZ)}")
    if faltam:
        print(f"Sem docstring ({len(faltam)}):\n  " + "\n  ".join(faltam))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
