"""Utilitários de texto extraído de PDF, iguais para todos os tipos de material.

O que este módulo NÃO faz: abrir PDF nem saber de que censo ele é.
"""
from __future__ import annotations


def texto_garbled(texto: str) -> bool:
    """Texto com letras duplicadas, típico de PDF mal renderizado."""
    letras = [c for c in texto if c.isalpha()]
    if len(letras) < 6:
        return False
    pares = sum(1 for a, b in zip(letras, letras[1:], strict=False) if a == b)
    return pares / len(letras) > 0.25
