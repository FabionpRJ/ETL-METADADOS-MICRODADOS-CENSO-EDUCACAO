"""Normalização de texto compartilhada pelos casamentos e pela identificação."""
from __future__ import annotations

import re
import unicodedata
from functools import cache


def sem_acento(texto: str) -> str:
    """Texto sem os acentos (decomposição NFD sem as marcas)."""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texto))
        if unicodedata.category(c) != "Mn"
    )


@cache   # os casamentos normalizam os mesmos títulos milhares de vezes
def normalizar(texto: str) -> str:
    """Sem acento, minúsculo, pontuação trocada por espaço, espaços colapsados."""
    texto = re.sub(r"[^\w\s]", " ", sem_acento(texto).lower())
    return re.sub(r"\s+", " ", texto).strip()


def espacos_normalizados(texto) -> str:
    """Texto com espaços, tabs e quebras de linha colapsados num espaço."""
    return " ".join(str(texto).split())


def faixas_de_anos(anos) -> str:
    """"2009, 2010, 2011, 2015" → "2009–2011, 2015" (anos de 4 dígitos, ordenados)."""
    numeros = sorted({int(a) for a in anos})
    faixas: list[str] = []
    i = 0
    while i < len(numeros):
        j = i
        while j + 1 < len(numeros) and numeros[j + 1] == numeros[j] + 1:
            j += 1
        faixas.append(str(numeros[i]) if i == j else f"{numeros[i]}–{numeros[j]}")
        i = j + 1
    return ", ".join(faixas)


_CONECTIVOS = {"e", "de", "do", "da", "dos", "das", "em", "a", "o", "ou", "para", "com", "no", "na"}


def title_case(texto: str) -> str:
    """CAIXA ALTA → Title Case, com conectivos em minúsculas (exceto a 1ª palavra)."""
    saida = []
    for i, palavra in enumerate(texto.strip().split()):
        minuscula = palavra.lower()
        saida.append(minuscula if i > 0 and minuscula in _CONECTIVOS else minuscula.capitalize())
    return " ".join(saida)
