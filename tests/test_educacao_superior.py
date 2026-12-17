"""Os dois dicionários do INEP — Censo Escolar e Censo da Educação Superior — e
a saída completa (docs/decisoes.md D18).

O dicionário da Educação Superior tem a coluna "Observação", tipos "Date" e
"num", categorias "1. Rótulo" com "(.) Não aplicável" e abas próprias (IES,
Local de Oferta, Biblioteca, Laboratório, Curso, Docente, Aluno). Nada do que
ele traz pode faltar na saída; no Censo Escolar, a saída padrão continua a do
ETL_1.0 e a completa é opcional.
"""
import json
import re
from pathlib import Path

import openpyxl
import pytest
from openpyxl.styles import PatternFill

from censo_etl import configuracao
from censo_etl.configuracao import EDUCACAO_SUPERIOR, ESCOLAR, ConfiguracaoInvalida, carregar, para_pesquisa
from censo_etl.dominio.modelos import TabelaDicionario, Variavel
from censo_etl.leitores.dicionario import (
    detectar_pesquisa_dos_insumos,
    ler_aba,
    ler_dicionario,
    pesquisa_do_dicionario,
)
from censo_etl.pipeline import gerar_metadados
from censo_etl.saidas.censo_html import montar_dicionario
from censo_etl.saidas.metadata_editor import montar_datafile, montar_variavel, notas_da_variavel
from conftest import RAIZ

NOVA = PatternFill("solid", fgColor="FFC6EFCE")
ALTERACAO = PatternFill("solid", fgColor="FFFFFFCC")
DICIONARIO_REAL = RAIZ / "dicionario_dados_educacao_superior.xlsx"

_CABECALHO = ["N", "Nome da Variável", "Descrição da Variável", "Tipo", "Tam.(1)", "Categoria",
              "Observação", "Coleta por ano (\"s\"=sim;\"n\"=não ) ", None, None, "Notas Importantes"]


def _aba_superior(ws, titulo: str = "Dicionário de Variáveis - Tabela de Curso") -> None:
    """Aba no layout do dicionário da Educação Superior, com legenda de cores e rodapé."""
    ws.append([None, "Alteração de nomenclatura ou metodologia de cálculo"])
    ws.append([None, "Variável nova no Censo ou nos Microdados"])
    ws.append([titulo])
    ws.append([])
    ws.append(_CABECALHO)
    ws.append([None] * 7 + ["23", "24", "25"])
    ws.append([1, "CO_IES", "Código da IES", "Num", 8, None, None, "s", "s", "s"])
    ws.append([2, "IN_INTEGRAL", "Curso integral", "Num", 1,
               "0. Não\n1. Sim\n(.) Não aplicável (Curso a distância)", "Válido desde 2023",
               "s", "n", "s", "Nota da coluna de notas", "texto solto"])
    ws.append([3, "DT_INICIO", "Início", "Date", 8, None, None, "n", "s", "s"])
    ws.append([4, "QT_ALUNO", "Alunos", "num", 8, None, None, "s", "s", "n"])
    ws.append([])
    ws.append(["Nota:"])
    ws.append(["Tamanho do campo em termos de caracteres ocupados."])
    ws["A1"].fill, ws["A2"].fill = ALTERACAO, NOVA
    for coluna in "BCDEFGHIJ":
        ws[f"{coluna}9"].fill = NOVA          # DT_INICIO: a linha toda, nome incluído
    ws["J10"].fill = ALTERACAO                # QT_ALUNO: só a coluna de 2025


def _planilha_superior(caminho: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tabela_de_Curso"
    _aba_superior(ws)
    docente = wb.create_sheet("Tabela_de_Docente")
    _aba_superior(docente, "Dicionário de Variáveis - Tabela de Docente Curso")
    wb.save(caminho)
    return caminho


# ---------------------------------------------------------------------------
# Leitura
# ---------------------------------------------------------------------------

def test_aba_da_educacao_superior_e_lida_sem_perder_nada():
    wb = openpyxl.Workbook()
    _aba_superior(wb.active)
    t = ler_aba("curso", wb.active)
    assert t.alertas == []                      # "Date" e "num" são tipos conhecidos
    assert t.ano_dicionario == "2025"
    co, integral, data, qt = t.variaveis
    assert integral.rotulos_valor == {0: "Não", 1: "Sim"}
    assert integral.notas_aplicabilidade == ["(.) Não aplicável (Curso a distância)"]
    assert integral.observacao == "Válido desde 2023"
    assert integral.notas == "Nota da coluna de notas"
    assert integral.notas_fora_das_colunas == ["texto solto"]
    assert integral.anos_coleta == {"2023": "s", "2024": "n", "2025": "s"}
    assert (data.tipo, qt.tipo) == ("Data", "Num")
    assert data.destaques == ["Variável nova no Censo ou nos Microdados"]
    assert qt.destaques == ["Alteração de nomenclatura ou metodologia de cálculo (em 2025)"]
    assert co.destaques == [] and co.observacao is None
    assert t.legenda == ["Alteração de nomenclatura ou metodologia de cálculo",
                         "Variável nova no Censo ou nos Microdados"]
    assert t.titulos == ["Dicionário de Variáveis - Tabela de Curso"]
    assert t.notas_tabela == ["Nota:", "Tamanho do campo em termos de caracteres ocupados."]


def test_observacao_mantem_as_quebras_de_linha():
    wb = openpyxl.Workbook()
    _aba_superior(wb.active)
    wb.active["G8"] = "0. Não\n1.   Sim\n\n(.) Não aplicável"
    assert ler_aba("curso", wb.active).variaveis[1].observacao == "0. Não\n1. Sim\n(.) Não aplicável"


def test_pesquisa_pelo_conteudo_do_dicionario(tmp_path, dicionario_minimo):
    superior = _planilha_superior(tmp_path / "dicionario.xlsx")   # o nome não diz
    assert pesquisa_do_dicionario(superior) == EDUCACAO_SUPERIOR
    assert pesquisa_do_dicionario(superior.read_bytes()) == EDUCACAO_SUPERIOR
    assert pesquisa_do_dicionario(dicionario_minimo) == ESCOLAR
    assert pesquisa_do_dicionario(b"nao e xlsx") == ESCOLAR
    # sem variável marcadora no conteúdo, o nome decide (D19)
    assert detectar_pesquisa_dos_insumos(dicionario_minimo, ["microdados_censup_2024.zip"]) == EDUCACAO_SUPERIOR
    assert detectar_pesquisa_dos_insumos(dicionario_minimo) == ESCOLAR


# ---------------------------------------------------------------------------
# Configuração da pesquisa
# ---------------------------------------------------------------------------

def test_perfil_da_educacao_superior_troca_o_registro_de_tabelas():
    cfg = carregar(pesquisa=EDUCACAO_SUPERIOR)
    assert cfg.chaves == ("ies", "local_oferta", "biblioteca", "laboratorio", "curso", "docente", "aluno")
    assert [t.fid for t in cfg.tabelas] == [f"F{i}" for i in range(1, 8)]
    # Sem Caderno; os formulários "MÓDULO" do Anexo II (D19): o de IES serve as quatro primeiras.
    assert all(t.secoes_caderno == () for t in cfg.tabelas)
    assert {t.chave: [sorted(a) for a in t.questionarios] for t in cfg.tabelas} == {
        "ies": [["ies"]], "local_oferta": [["ies"]], "biblioteca": [["ies"]], "laboratorio": [["ies"]],
        "curso": [["curso"]], "docente": [["docente"]], "aluno": [["aluno"]]}
    assert cfg.textos.prefixo_edicao == "ces"
    assert cfg.dicionario.saida_completa is True
    assert cfg.origens[1].endswith("pesquisas/educacao_superior.toml")
    assert "superior" in cfg.identificacao.tokens_ruido and "tabela" in cfg.identificacao.tokens_ruido
    # o Censo Escolar não muda
    padrao = configuracao.padrao()
    assert padrao.pesquisa == ESCOLAR and padrao.dicionario.saida_completa is False
    assert padrao.por_chave["docente"].fid == "F3"


def test_para_pesquisa_mantem_edicao_e_perfis():
    perfil = [("perfil.toml", '[identificacao]\nlimiar_nome = 0.6\n')]
    cfg = carregar(ano="2024", perfis=perfil)
    superior = para_pesquisa(cfg, EDUCACAO_SUPERIOR)
    assert superior.pesquisa == EDUCACAO_SUPERIOR and superior.ano == "2024"
    assert superior.identificacao.limiar_nome == 0.6
    assert superior.origens[-1] == "perfil.toml"
    assert para_pesquisa(superior, EDUCACAO_SUPERIOR) is superior
    with pytest.raises(ConfiguracaoInvalida, match="pesquisa desconhecida"):
        carregar(pesquisa="outra")


@pytest.mark.parametrize("texto, mensagem", [
    ("[dicionario]\nsaida_completa = 1", "dicionario.saida_completa: esperado true ou false"),
    ('[dicionario.colunas_opcionais.observacao]\nposicao = 6\ncomeca_com = ["obs"]',
     "dicionario.colunas_opcionais.observacao: chave(s) desconhecida(s): posicao"),
])
def test_validacao_das_chaves_novas(texto, mensagem):
    with pytest.raises(ConfiguracaoInvalida) as erro:
        carregar(perfis=[("perfil.toml", texto)])
    assert mensagem in str(erro.value)


# ---------------------------------------------------------------------------
# Saída
# ---------------------------------------------------------------------------

def _var(**kw) -> Variavel:
    base = dict(ordem=1, nome="IN_X", descricao="X", tipo="Num", tamanho=1,
                anos_coleta={"2019": "s", "2020": "s", "2021": "n", "2022": "-", "2023": "s", "2024": "s",
                             "2025": "n"},
                notas="Nota.", notas_aplicabilidade=["Não aplicável para escolas públicas"],
                destaques=["Variável nova"], notas_fora_das_colunas=["Texto solto"])
    return Variavel(**{**base, **kw})


def test_saida_padrao_continua_a_do_etl_1():
    j = montar_variavel(_var(), 1, "F1", "U", "2025")
    assert j["var_notes"] == "Nota.\nColetado em: 2019–2024\nVariável descontinuada no ano de 2025."


def test_saida_completa_grava_o_resto_da_linha():
    j = montar_variavel(_var(), 1, "F1", "U", "2025", completa=True)
    assert j["var_notes"] == (
        "Nota.\nTexto solto\nNão aplicável para escolas públicas\n"
        "Destaque no dicionário: Variável nova.\n"
        "Coletado em: 2019–2020, 2023–2024\n"
        'Marcação "-" na matriz "Coleta por ano" em: 2022\n'
        "Variável descontinuada no ano de 2025.")


def test_observacao_vai_para_var_notes_mesmo_sem_saida_completa():
    j = montar_variavel(_var(observacao="Nome anterior: QT_VG"), 1, "F1", "U", "2025")
    assert j["var_notes"].startswith("Nota.\nNome anterior: QT_VG\nColetado em")


def test_notas_da_tabela_so_na_saida_completa():
    tabela = TabelaDicionario("ies", "Dicionário de Variáveis - Tabela de IES (completo)", [_var()], "2025",
                              fid="F1", titulos=["Dicionário de Variáveis - Tabela de IES (completo)",
                                                 "Dicionário de Variáveis - Tabela de IES"],
                              legenda=["Variável nova", "Descontinuidade"],
                              notas_tabela=["Nota:", "Tamanho do campo em termos de caracteres ocupados."])
    assert "notes" not in montar_datafile(tabela, "2025")
    tabela.saida_completa = True
    assert montar_datafile(tabela, "2025")["notes"] == (
        "Título também presente na aba: Dicionário de Variáveis - Tabela de IES\n"
        "Legenda de destaques do dicionário: Variável nova; Descontinuidade.\n"
        "Nota:\nTamanho do campo em termos de caracteres ocupados.")
    [bloco] = montar_dicionario({"ies": tabela})
    assert bloco["notas"] == montar_datafile(tabela, "2025")["notes"]
    # no censo.html, a aplicabilidade e os anos têm lugar próprio
    assert bloco["variaveis"][0]["notas"] == "\n".join(
        notas_da_variavel(tabela.variaveis[0], "2025", True, para_html=True))
    assert "Coletado" not in bloco["variaveis"][0]["notas"]
    assert bloco["variaveis"][0]["universo"] == "Coletado em: 2019–2020, 2023–2024"


def test_pipeline_reconhece_a_educacao_superior_pelo_conteudo(tmp_path):
    caminho = _planilha_superior(tmp_path / "dicionario_2025.xlsx")
    r = gerar_metadados(caminho, tmp_path / "saida", ano="2025", gerar_html=True)
    assert r.pesquisa == EDUCACAO_SUPERIOR and r.saida_completa
    assert [t.chave for t in r.tabelas] == ["curso", "docente"]      # ordem canônica da Superior
    assert sorted(p.name for p in r.jsons) == [
        "ces2025_microdados_tabela_de_curso_import_metadata_editor.json",
        "ces2025_microdados_tabela_de_docente_import_metadata_editor.json"]
    payload = json.loads((tmp_path / "saida" / "ces2025_microdados_tabela_de_docente_import_metadata_editor.json")
                         .read_text(encoding="utf-8"))
    assert payload["datafile"]["fid"] == "F6"                      # não o Docente F3 do Censo Escolar
    assert payload["datafile"]["notes"].endswith("Tamanho do campo em termos de caracteres ocupados.")
    integral = next(v for v in payload["variables"] if v["name"] == "IN_INTEGRAL")
    assert integral["var_universe"].startswith("Instituição de Educação Superior (IES)")
    assert "Válido desde 2023" in integral["var_notes"]
    assert "(.) Não aplicável (Curso a distância)" in integral["var_notes"]
    assert "texto solto" in integral["var_notes"]
    html = (tmp_path / "saida" / "ces2025_censo.html").read_text(encoding="utf-8")
    assert "<title>Guia dos Microdados do Censo da Educação Superior 2025</title>" in html
    assert "Censo Escolar" not in html                       # nem no texto, nem no script
    # Sem Caderno, sem Glossário nem Quadros (D20); o primeiro modo é o dicionário.
    assert "Glossário" not in html and "Quadros de Referência" not in html
    assert re.findall(r'class="mode-btn" data-mode="(\w+)"', html) == ["dicionario", "questionarios"]


def test_censo_escolar_so_tem_saida_completa_se_pedir(tmp_path, dicionario_minimo):
    padrao = gerar_metadados(dicionario_minimo, tmp_path / "padrao", ano="2025", gerar_html=False)
    completa = gerar_metadados(dicionario_minimo, tmp_path / "completa", ano="2025", gerar_html=False,
                               saida_completa=True)
    assert padrao.pesquisa == ESCOLAR and not padrao.saida_completa and completa.saida_completa
    sem = json.loads(padrao.jsons[0].read_text(encoding="utf-8"))
    com = json.loads(completa.jsons[0].read_text(encoding="utf-8"))
    assert "notes" not in sem["datafile"] and com["datafile"]["notes"] == "Fonte: INEP"
    endereco = {v["name"]: v for v in com["variables"]}["DS_ENDERECO"]
    assert "Não se aplica a escolas extintas" in endereco["var_notes"]
    assert "Não se aplica" not in {v["name"]: v for v in sem["variables"]}["DS_ENDERECO"]["var_notes"]


# ---------------------------------------------------------------------------
# O dicionário real (fora do repositório: pulado se ausente)
# ---------------------------------------------------------------------------

@pytest.mark.insumos
def test_dicionario_real_da_educacao_superior():
    if not DICIONARIO_REAL.is_file():
        pytest.skip(f"{DICIONARIO_REAL.name} ausente")
    assert detectar_pesquisa_dos_insumos(DICIONARIO_REAL) == EDUCACAO_SUPERIOR
    with configuracao.usar(carregar(pesquisa=EDUCACAO_SUPERIOR)):
        tabelas = ler_dicionario(DICIONARIO_REAL)
    assert {k: t.fid for k, t in tabelas.items()} == {
        "ies": "F1", "local_oferta": "F2", "biblioteca": "F3", "laboratorio": "F4",
        "curso": "F5", "docente": "F6", "aluno": "F7"}
    assert sum(len(t.variaveis) for t in tabelas.values()) == 806
    assert sum(1 for t in tabelas.values() for v in t.variaveis if v.observacao) == 44
    assert {v.tipo for t in tabelas.values() for v in t.variaveis} == {"Num", "Char", "Data"}
    # só o que é do próprio INEP: as duas linhas repetidas da Biblioteca
    assert [a for t in tabelas.values() for a in t.alertas] == [
        "2 nome(s) de variável repetido(s): IN_ACERVO_FORMATO_ESPECIAL, IN_MOBILIARIO_ADAPTADO"]
    assert tabelas["aluno"].legenda[-1] == "Tratamento de Privacidade"
    assert len(tabelas["ies"].titulos) == 2


def test_ordem_das_abas_nao_depende_da_configuracao_ativa(tmp_path):
    from censo_etl.leitores.dicionario import abas_do_dicionario, tabelas_em_ordem

    caminho = _planilha_superior(tmp_path / "dicionario.xlsx")
    with configuracao.usar(carregar(pesquisa=EDUCACAO_SUPERIOR)):
        abas = abas_do_dicionario(caminho)
    # fora do contexto (como na interface, que memoriza as abas), a ordem é a da Superior
    assert [d.chave for d in tabelas_em_ordem(abas)] == ["curso", "docente"]
