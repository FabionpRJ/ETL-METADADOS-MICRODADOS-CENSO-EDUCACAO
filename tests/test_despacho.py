"""Despacho para os módulos de PDF e o contrato que os dois cumprem
(docs/decisoes.md D19): o resto do ETL não sabe qual módulo rodou."""
from pathlib import Path

import pytest

from censo_etl.configuracao import EDUCACAO_SUPERIOR, ESCOLAR, PESQUISAS
from censo_etl.erros import EntradaInvalida
from censo_etl.leitores.pdf import ceb, ces, despacho
from censo_etl.leitores.pdf.contrato import FontesCaderno, TratadorMaterial
from censo_etl.pipeline import gerar_metadados
from conftest import PASTA_INSUMOS


def test_cada_pesquisa_tem_seu_modulo():
    assert despacho.tratador_para(ESCOLAR) is ceb.TRATADOR
    assert despacho.tratador_para(EDUCACAO_SUPERIOR) is ces.TRATADOR


def test_nenhuma_pesquisa_sem_modulo():
    assert set(despacho.pesquisas_registradas()) == set(PESQUISAS)


def test_pesquisa_desconhecida():
    with pytest.raises(EntradaInvalida, match="Nenhum módulo"):
        despacho.tratador_para("censo_agro")


@pytest.mark.parametrize("tratador", [ceb.TRATADOR, ces.TRATADOR], ids=["ceb", "ces"])
def test_modulos_cumprem_o_contrato(tratador):
    assert isinstance(tratador, TratadorMaterial)
    assert tratador.pesquisa in PESQUISAS and tratador.nome


def test_so_o_censo_escolar_tem_caderno():
    assert ceb.TRATADOR.tem_caderno and not ces.TRATADOR.tem_caderno


def test_ces_ignora_caderno(tmp_path):
    pdf = tmp_path / "qualquer.pdf"
    assert ces.TRATADOR.extrair_secoes(pdf) == {}
    assert ces.TRATADOR.extrair_conceitos(pdf) == [] and ces.TRATADOR.extrair_quadros(pdf) == []


class _Espiao:
    """Tratador que registra o que o pipeline pede."""

    def __init__(self, pesquisa: str) -> None:
        self.pesquisa, self.nome, self.tem_caderno = pesquisa, "Espião", True
        self.chamadas: list[tuple[str, str]] = []

    def extrair_questionario(self, pdf: Path):
        self.chamadas.append(("questionario", pdf.name))
        return [{"numero": "1", "texto": "Código do curso"}]

    def extrair_secoes(self, pdf: Path):
        self.chamadas.append(("secoes", pdf.name))
        return {}

    def extrair_conceitos(self, pdf: Path):
        self.chamadas.append(("conceitos", pdf.name))
        return []

    def extrair_quadros(self, pdf: Path):
        self.chamadas.append(("quadros", pdf.name))
        return []


@pytest.mark.parametrize("pesquisa", [ESCOLAR, EDUCACAO_SUPERIOR])
def test_pipeline_chama_o_tratador_da_pesquisa(pesquisa, dicionario_minimo, tmp_path, monkeypatch):
    espioes = {p: _Espiao(p) for p in PESQUISAS}
    monkeypatch.setattr(despacho, "_TRATADORES", espioes)
    caderno = tmp_path / "caderno.pdf"
    caderno.write_bytes(b"%PDF-1.4")
    resultado = gerar_metadados(dicionario_minimo, tmp_path / "saida", None, caderno,
                                ano="2025", pesquisa=pesquisa)
    assert resultado.pesquisa == pesquisa
    assert [n for n, _ in espioes[pesquisa].chamadas] == ["secoes", "conceitos", "quadros"]
    outros = [e for p, e in espioes.items() if p != pesquisa]
    assert all(not e.chamadas for e in outros)


def test_fontes_caderno_e_o_mesmo_tipo_nos_dois():
    from censo_etl import pipeline
    assert pipeline.FontesCaderno is FontesCaderno


# Mesmo esquema de saída, com os PDFs reais (pulado sem os insumos).
_QUEST_CEB = PASTA_INSUMOS / "ceb2025_CSV" / "questionarios" / "ceb2025_quest_escola.pdf"


@pytest.mark.insumos
@pytest.mark.lento
def test_questionario_tem_o_mesmo_esquema_nos_dois(pdf_ces_curso):
    if not _QUEST_CEB.is_file():
        pytest.skip("questionário do Censo Escolar ausente")
    for tratador, pdf in ((ceb.TRATADOR, _QUEST_CEB), (ces.TRATADOR, pdf_ces_curso)):
        questoes = tratador.extrair_questionario(pdf)
        assert questoes
        assert all(set(q) == {"numero", "texto"} for q in questoes)
        assert all(isinstance(q["numero"], str) and isinstance(q["texto"], str) and q["texto"]
                   for q in questoes)
