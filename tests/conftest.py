import os
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
# Os pacotes reais do INEP ficam fora do repositório (centenas de MB). Por
# padrão, os do ETL_1.0, ao lado; aponte outra pasta com CENSO_ETL_INSUMOS.
PASTA_INSUMOS = Path(os.environ.get("CENSO_ETL_INSUMOS", RAIZ.parent / "ETL_1.0" / "exemplo_input"))


@pytest.fixture
def dicionario_minimo(tmp_path) -> Path:
    """Planilha no layout do INEP, com uma aba reconhecida e outra não."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tabela_de_Escola"
    ws.append(["Dicionário de Variáveis -   Tabela de Escola"])
    ws.append([])
    ws.append(["N", "Nome da Variável", "Descrição", "Tipo", "Tamanho", "Categoria", "Coleta por ano"])
    ws.append([None, None, None, None, None, None, 24, 25, None])
    ws.append([1, "NU_ANO_CENSO", "Ano  do Censo", "Num", 4, None, "s", "s", None])
    ws.append([2, "TP_DEPENDENCIA", "Dependência", "Num", 1,
               "1 - Federal\n2 - Estadual\ncontinuação\n9 - Não informado", "s", "s", "Nota   importante"])
    ws.append([3, "DS_ENDERECO", "Endereço", "Char", 100, "- Não se aplica a escolas extintas", "n", "n", None])
    ws.append([4, "LATITUDE", "Latitude", "Num", 20, None, None, "s", None])
    ws.append(["Fonte: INEP"])
    wb.create_sheet("Legenda")
    caminho = tmp_path / "dicionario_2025.xlsx"
    wb.save(caminho)
    return caminho


# Pacote extraído do Censo da Educação Superior (fora do repositório): aponte a
# pasta com CENSO_ETL_INSUMOS_CES. Sem ela, os testes que o usam são pulados.
PASTA_INSUMOS_CES = Path(os.environ["CENSO_ETL_INSUMOS_CES"]) if os.environ.get("CENSO_ETL_INSUMOS_CES") else None


@pytest.fixture
def pasta_ces_questionarios() -> Path:
    """Pasta dos formulários "MÓDULO" do pacote real do Censo da Educação Superior."""
    pdfs = sorted(PASTA_INSUMOS_CES.rglob("*MÓDULO*.pdf")) if PASTA_INSUMOS_CES else []
    if not pdfs:
        pytest.skip("pacote da Educação Superior ausente (defina CENSO_ETL_INSUMOS_CES)")
    return pdfs[0].parent


@pytest.fixture
def pdf_ces_curso(pasta_ces_questionarios) -> Path:
    """O formulário MÓDULO CURSO do pacote real."""
    return next(pasta_ces_questionarios.glob("*MÓDULO CURSO*.pdf"))
