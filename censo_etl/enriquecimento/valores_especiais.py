"""Códigos do dicionário que NÃO são categoria (docs/especificacao.md §7.2).

O dicionário lista, junto das categorias, marcas de que o valor observado não
existe ou foi tratado pelo produtor — em 2025: 88888 ("valor extremo"),
9 ("Não informado"), 99999999999999 ("Sem declaração").

Quem decide é o RÓTULO, nunca o número: no mesmo dicionário o `8` é categoria
real e o `9` é "Não informado". A forma do número só audita
(`parece_sentinela`). Os dois tipos vão para `var_invalrng` e `var_imputation`
(decisão registrada em docs/decisoes.md).

Marcadores e frases: config/valores_especiais.toml.
"""
from __future__ import annotations

from censo_etl.configuracao import ativa
from censo_etl.texto import sem_acento

IMPUTACAO = "imputacao"         # o produtor substituiu o valor (regra de consistência)
NAO_RESPOSTA = "nao_resposta"   # o valor nunca foi declarado


def marcadores_imputacao() -> tuple[str, ...]:
    """Marcadores de imputação da configuração ativa."""
    return ativa().valores_especiais.marcadores_imputacao


def marcadores_nao_resposta() -> tuple[str, ...]:
    """Marcadores de não-resposta da configuração ativa."""
    return ativa().valores_especiais.marcadores_nao_resposta


def frase_por_tipo(tipo: str) -> str:
    """Natureza de um tipo de código especial, para `var_imputation`."""
    cfg = ativa().valores_especiais
    return {IMPUTACAO: cfg.frase_imputacao, NAO_RESPOSTA: cfg.frase_nao_resposta}.get(tipo, cfg.frase_outro)

def normalizar_rotulo(rotulo) -> str:
    """Como os marcadores são comparados: sem acento, sem caixa, espaço normalizado."""
    return " ".join(sem_acento(str(rotulo or "")).lower().split())


def classificar_codigo_especial(rotulo) -> str | None:
    """`IMPUTACAO`, `NAO_RESPOSTA` ou None (categoria real). Imputação tem precedência.

    Basta o rótulo CONTER um marcador; eles são deliberadamente específicos
    ("nao informad", não "nao": "Não oferece" é categoria real)."""
    texto = normalizar_rotulo(rotulo)
    if not texto:
        return None
    if any(m in texto for m in marcadores_imputacao()):
        return IMPUTACAO
    if any(m in texto for m in marcadores_nao_resposta()):
        return NAO_RESPOSTA
    return None


def parece_sentinela(codigo) -> bool:
    """Só para AUDITORIA: repetição de 8 ou 9 com 2+ dígitos (88, 999, 88888...).

    Com um dígito a forma não informa nada (8 é categoria, 9 não).
    """
    if isinstance(codigo, (int, float)):
        digitos = str(abs(int(codigo)))
    else:
        digitos = str(codigo).strip().lstrip("-")
    return len(digitos) >= 2 and digitos.isdigit() and digitos[0] in "89" and len(set(digitos)) == 1


def separar_codigos_especiais(rotulos_valor: dict | None) -> tuple[dict, dict]:
    """`(reais, especiais)`, com `especiais = {codigo: (tipo, rotulo)}`."""
    reais: dict = {}
    especiais: dict = {}
    for codigo, rotulo in (rotulos_valor or {}).items():
        if tipo := classificar_codigo_especial(rotulo):
            especiais[codigo] = (tipo, rotulo)
        else:
            reais[codigo] = rotulo
    return reais, especiais


def descrever_imputacao(especiais: dict | None) -> str:
    """Texto de `var_imputation`: um item por código, com a natureza de cada um."""
    return " ".join(
        f"Código {codigo}: {frase_por_tipo(tipo)}; "
        f"no dicionário de variáveis, “{' '.join(str(rotulo).split())}”."
        for codigo, (tipo, rotulo) in sorted((especiais or {}).items())
    )
