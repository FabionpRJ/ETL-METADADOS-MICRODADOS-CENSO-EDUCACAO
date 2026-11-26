"""Escrita de TOML para os perfis de edição gerados pelo assistente.

A biblioteca padrão só lê TOML (`tomllib`). O que o assistente grava é pouco
variado: tabelas aninhadas, textos, números, booleanos e listas (inclusive
listas de listas). Este escritor cobre só isso e o teste confere a volta por
`tomllib`.
"""
from __future__ import annotations

import json
import re

_CHAVE_NUA_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _chave(chave: str) -> str:
    return chave if _CHAVE_NUA_RE.match(chave) else json.dumps(chave, ensure_ascii=False)


def _valor(valor) -> str:
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, (int, float)):
        return repr(valor)
    if isinstance(valor, str):
        # Uma string JSON é uma string básica TOML válida (mesmos escapes).
        return json.dumps(valor, ensure_ascii=False)
    if isinstance(valor, (list, tuple)):
        return "[" + ", ".join(_valor(v) for v in valor) + "]"
    if isinstance(valor, dict):
        return "{ " + ", ".join(f"{_chave(k)} = {_valor(v)}" for k, v in valor.items()) + " }"
    raise TypeError(f"valor sem representação TOML: {valor!r}")


def _eh_tabela(valor) -> bool:
    return isinstance(valor, dict) and bool(valor)


def para_toml(dados: dict, comentarios: dict[str, str] | None = None) -> str:
    """Texto TOML de `dados`. `comentarios[caminho]` vai acima da tabela `[caminho]`."""
    comentarios = comentarios or {}
    linhas: list[str] = []

    def escrever(tabela: dict, caminho: list[str]) -> None:
        simples = {k: v for k, v in tabela.items() if not _eh_tabela(v)}
        aninhadas = {k: v for k, v in tabela.items() if _eh_tabela(v)}
        nome = ".".join(_chave(c) for c in caminho)
        if caminho and (simples or not aninhadas):
            if linhas:
                linhas.append("")
            if comentario := comentarios.get(".".join(caminho)):
                linhas.extend(f"# {linha}".rstrip() for linha in comentario.splitlines())
            linhas.append(f"[{nome}]")
        for chave, valor in simples.items():
            linhas.append(f"{_chave(chave)} = {_valor(valor)}")
        for chave, valor in aninhadas.items():
            escrever(valor, [*caminho, chave])

    escrever(dados, [])
    return "\n".join(linhas) + "\n"
