"""Identificação do tipo de material (Censo Escolar × Educação Superior) e o
despacho para o módulo de PDF de cada um (docs/decisoes.md D19)."""
from pathlib import Path

import openpyxl
import pytest

from censo_etl.configuracao import EDUCACAO_SUPERIOR, ESCOLAR, PESQUISAS
from censo_etl.erros import EntradaInvalida
from censo_etl.leitores.dicionario import detectar_pesquisa_dos_insumos
from censo_etl.leitores.material import (
    CONTEUDO,
    FORCADA,
    NOME,
    PADRAO,
    Identificacao,
    identificar_material,
    pesquisas_no_conteudo,
)


def _dicionario(pasta: Path, nome: str, *variaveis: str) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tabela_de_Teste"
    ws.append(["Dicionário de Variáveis - Tabela de Teste"])
    ws.append(["N", "Nome da Variável", "Descrição", "Tipo", "Tamanho", "Categoria", "Coleta por ano"])
    ws.append([None] * 6 + [25])
    for i, v in enumerate(("NU_ANO_CENSO", *variaveis), start=1):
        ws.append([i, v, f"Descrição de {v}", "Num", 8, None, "s"])
    caminho = pasta / nome
    wb.save(caminho)
    return caminho


def test_censo_escolar_pelo_conteudo(tmp_path):
    ident = identificar_material(_dicionario(tmp_path, "dicionario_2025.xlsx", "CO_ENTIDADE"))
    assert ident == Identificacao(ESCOLAR, CONTEUDO)
    assert ident.descricao() == "Material identificado: Censo Escolar (pelo conteúdo do dicionário)"


def test_educacao_superior_pelo_conteudo(tmp_path):
    ident = identificar_material(_dicionario(tmp_path, "dicionario_2025.xlsx", "CO_IES"))
    assert ident == Identificacao(EDUCACAO_SUPERIOR, CONTEUDO)
    assert "Censo da Educação Superior" in ident.descricao()


def test_conteudo_em_bytes(tmp_path):
    dados = _dicionario(tmp_path, "d.xlsx", "CO_IES").read_bytes()
    assert identificar_material(dados).pesquisa == EDUCACAO_SUPERIOR


def test_sem_conteudo_decide_o_nome(tmp_path):
    dic = _dicionario(tmp_path, "dicionario.xlsx")
    assert identificar_material(dic, ["microdados_censo_educacao_superior_2025.zip"]) == \
        Identificacao(EDUCACAO_SUPERIOR, NOME)
    assert identificar_material(dic, ["microdados_censo_escolar_2024.zip"]) == Identificacao(ESCOLAR, NOME)


def test_ambiguo_vira_censo_escolar_com_aviso(tmp_path):
    ident = identificar_material(_dicionario(tmp_path, "planilha.xlsx"))
    assert (ident.pesquisa, ident.origem) == (ESCOLAR, PADRAO)
    assert "Não foi possível identificar" in ident.aviso and "--pesquisa" in ident.aviso
    assert ident.descricao().startswith("Material não identificado")


def test_nomes_dos_dois_censos_sem_conteudo_e_ambiguo(tmp_path):
    ident = identificar_material(_dicionario(tmp_path, "d.xlsx"),
                                 ["censo_escolar.zip", "educacao_superior.pdf"])
    assert ident.origem == PADRAO


def test_contradicao_vence_o_conteudo_com_aviso(tmp_path):
    dic = _dicionario(tmp_path, "dicionario_educacao_superior_2025.xlsx", "CO_ENTIDADE")
    ident = identificar_material(dic)
    assert (ident.pesquisa, ident.origem) == (ESCOLAR, CONTEUDO)
    assert "CO_ENTIDADE" in ident.aviso and "Censo da Educação Superior" in ident.aviso


def test_forcada_vence_tudo(tmp_path):
    dic = _dicionario(tmp_path, "dicionario.xlsx", "CO_ENTIDADE")
    assert identificar_material(dic, forcada=EDUCACAO_SUPERIOR) == Identificacao(EDUCACAO_SUPERIOR, FORCADA)
    with pytest.raises(EntradaInvalida, match="desconhecida"):
        identificar_material(dic, forcada="censo_agro")


def test_dicionario_ilegivel_nao_quebra(tmp_path):
    ruim = tmp_path / "dicionario.xlsx"
    ruim.write_bytes(b"isto nao e xlsx")
    assert pesquisas_no_conteudo(ruim) == {}
    assert identificar_material(ruim).origem == PADRAO


def test_detectar_pesquisa_dos_insumos_delega(tmp_path):
    assert detectar_pesquisa_dos_insumos(_dicionario(tmp_path, "d.xlsx", "CO_IES")) == EDUCACAO_SUPERIOR
    assert detectar_pesquisa_dos_insumos(_dicionario(tmp_path, "e.xlsx", "CO_ENTIDADE")) == ESCOLAR


def test_toda_pesquisa_tem_nome(tmp_path):
    for pesquisa in PESQUISAS:
        assert Identificacao(pesquisa, FORCADA).nome != pesquisa


def test_toda_pesquisa_tem_marcadores_na_configuracao():
    """Convenção da identificação: `variaveis_<pesquisa>` e `marcadores_<pesquisa>`
    em config/textos.toml para cada pesquisa (material novo é configuração)."""
    from censo_etl.configuracao import ativa

    for pesquisa in PESQUISAS:
        assert getattr(ativa().textos, f"variaveis_{pesquisa}")
        assert getattr(ativa().textos, f"marcadores_{pesquisa}")
