"""Formato numérico declarado — fonte única para o JSON e para o `.sav`.

Se os dois calculassem por conta própria voltariam a divergir (o JSON emitia
`F{n}.0` e o `.sav` saía com o padrão `F8.2` do pyreadstat). Largura padrão e
casas decimais por variável: config/formato.toml.
"""
from __future__ import annotations

from censo_etl.configuracao import ativa


def decimais(tipo: str, nome: str) -> int:
    """Casas decimais de uma variável numérica (0 se não configurada)."""
    if tipo != "Num":
        return 0
    return ativa().formato.decimais.get(str(nome).upper(), 0)


def largura(tamanho) -> int:
    """A do dicionário quando houver, senão o padrão; no mínimo 1."""
    padrao = ativa().formato.largura_numerica_padrao
    try:
        valor = int(tamanho) if tamanho else padrao
    except (TypeError, ValueError):
        valor = padrao
    return max(valor, 1)


def formato_numerico(tipo: str, nome: str, tamanho) -> str:
    """Formato SPSS, ex. `F8.0` / `F20.6`. A largura comporta ponto e casas."""
    casas = decimais(tipo, nome)
    w = largura(tamanho)
    if casas:
        w = max(w, casas + 2)
    return f"F{w}.{casas}"
