"""Paridade com o ETL_1.0: mesmos insumos e opções → mesmos artefatos.

A referência é gravada uma vez a partir do código do ETL_1.0:

    PYTHONDONTWRITEBYTECODE=1 python scripts/rodar_cenarios.py ../ETL_1.0 .referencia/saida

e este teste roda os mesmos 8 cenários com o código do 2.0 em cada pacote que
existir na referência e nos insumos. Sem eles, é pulado.

    pytest -m lento tests/test_paridade.py
"""
import os
import tempfile
from pathlib import Path

import pytest

import rodar_cenarios
from comparacao import comparar_pacote
from conftest import RAIZ

REFERENCIA = Path(os.environ.get("CENSO_ETL_REFERENCIA", RAIZ / ".referencia" / "saida"))
PACOTES = {rodar_cenarios._id(p): p for p in rodar_cenarios.pacotes_padrao()}

pytestmark = [pytest.mark.lento, pytest.mark.insumos]


@pytest.mark.parametrize("pacote", sorted(PACOTES) or ["(nenhum)"])
def test_paridade(pacote, tmp_path):
    if pacote not in PACOTES or not (REFERENCIA / pacote).is_dir():
        pytest.skip(f"insumos ou referência ausentes para {pacote} (ver docstring)")
    etl = rodar_cenarios.carregar_etl(RAIZ)
    origem = PACOTES[pacote]
    with tempfile.TemporaryDirectory() as tmp:
        if origem.is_file():
            etl.insumos.extrair_insumos_zip(origem, Path(tmp))
            raiz = Path(tmp)
        else:
            raiz = origem
        dicionario, cenarios = rodar_cenarios.cenarios_do_pacote(etl, raiz, origem)
        for cenario in rodar_cenarios.CENARIOS:
            rodar_cenarios.rodar(etl, dicionario, tmp_path / pacote / cenario, cenario, cenarios[cenario])
    assert comparar_pacote(REFERENCIA / pacote, tmp_path / pacote) == []
