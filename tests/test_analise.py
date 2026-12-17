"""Comparador de edições, revisão de casamentos, indicadores de qualidade e serviço."""
import csv
import io
import json
import zipfile

import openpyxl
import pytest

from censo_etl.analise.comparacao_edicoes import ALTERADA, DESCONTINUADA, NOVA, REMOVIDA, comparar_dicionarios
from censo_etl.analise.qualidade import json_da_variavel, linhas_variaveis, menor_pontuacao, qualidade
from censo_etl.analise.revisao import CONCEITO, QUESTAO, Rejeicao, de_json, para_json, regerar
from censo_etl.pipeline import gerar_metadados
from censo_etl.saidas.censo_html import gerar_censo_html, montar_dicionario, montar_ligacoes
from censo_etl.servico import (
    ResultadoApp,
    aplicar_revisao,
    artefatos,
    estimar_segundos,
    resumo_para_copiar,
    zip_de,
)

CAB = ["N", "Nome da Variável", "Descrição", "Tipo", "Tam.(1)", "Categoria", "Coleta por ano"]


def _planilha(abas: dict[str, list], ano: int) -> bytes:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for titulo, variaveis in abas.items():
        ws = wb.create_sheet(titulo)
        ws.append(CAB)
        ws.append([None] * 6 + [ano % 100])
        for i, linha in enumerate(variaveis, start=1):
            ws.append([i, *linha])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_comparador_de_edicoes():
    antigo = _planilha({
        "microdados_unidade_coleta": [("CO_ENTIDADE", "Código", "Num", 8, None, "s"),
                                      ("TP_REDE", "Rede", "Num", 1, "1 - Pública", "s"),
                                      ("IN_SAIU", "Saiu", "Num", 1, None, "s"),
                                      ("IN_FIM", "Acaba", "Num", 1, None, "s")],
        "Tabela_Antiga": [("X", "x", "Num", 1, None, "s")],
    }, 2024)
    novo = _planilha({
        "Tabela_de_Escola": [("CO_ENTIDADE", "Código", "Num", 8, None, "s"),
                             ("TP_REDE", "Rede", "Num", 2, "1 - Pública\n2 - Privada", "s"),
                             ("IN_NOVA", "Nova", "Num", 1, None, "s"),
                             ("IN_FIM", "Acaba", "Num", 1, None, "n")],
        "Tabela_de_Turma": [("QT_TUR", "Turmas", "Num", 4, None, "s")],
    }, 2025)
    c = comparar_dicionarios(antigo, novo)
    assert (c.ano_antigo, c.ano_novo) == ("2024", "2025")
    situacoes = {(p.rotulo, p.situacao) for p in c.pares}
    assert situacoes == {("Tabela de Escola", "renomeada"), ("Tabela de Turma", "tabela nova"),
                         ("Tabela Antiga", "tabela removida")}
    mudancas = {(d.tabela, d.variavel, d.mudanca) for d in c.diferencas}
    assert ("Tabela de Escola", "TP_REDE", ALTERADA) in mudancas
    assert ("Tabela de Escola", "IN_NOVA", NOVA) in mudancas
    assert ("Tabela de Escola", "IN_FIM", DESCONTINUADA) in mudancas
    assert ("Tabela de Escola", "IN_SAIU", REMOVIDA) in mudancas
    detalhe = next(d.detalhe for d in c.diferencas if d.variavel == "TP_REDE")
    assert detalhe == "tamanho 1 → 2; categorias (+1 código(s))"
    assert c.contagem("Tabela de Escola") == {NOVA: 1, REMOVIDA: 1, ALTERADA: 1, DESCONTINUADA: 1}
    linhas = list(csv.reader(io.StringIO(c.csv_bytes().decode("utf-8-sig")), delimiter=";"))
    assert linhas[0] == ["tabela", "variavel", "mudanca", "detalhe"] and len(linhas) == len(c.diferencas) + 1
    assert "Tabela de Escola: renomeada (mesma tabela" in c.como_texto()


@pytest.fixture
def resultado(tmp_path):
    """Processamento mínimo com questão e conceito casados (sem PDF: enriquecimento simulado)."""
    dicionario = tmp_path / "dicionario_2025.xlsx"
    dicionario.write_bytes(_planilha({"Tabela_de_Escola": [
        ("TP_DEPENDENCIA", "Dependência administrativa", "Num", 1, "1 - Federal\n9 - Não informado", "s"),
        ("QT_SALAS", "Quantidade de salas", "Num", 4, None, "s")]}, 2025))
    r = gerar_metadados(dicionario, tmp_path / "saida", ano="2025", gerar_html=False)
    t = r.tabelas[0]
    extra = t.enriquecimento["TP_DEPENDENCIA"]
    extra.questao = "Dependência administrativa da escola"
    extra.conceito = {"conceito": "DEPENDÊNCIA ADMINISTRATIVA"}
    t.pontos_questao["TP_DEPENDENCIA"], t.pontos_conceito["TP_DEPENDENCIA"] = 0.8, 0.6
    return r


def test_revisao_rejeita_e_marca_no_relatorio(resultado):
    sem_revisao = regerar(resultado, set())
    json_sem = json.loads(sem_revisao["ceb2025_microdados_tabela_de_escola_import_metadata_editor.json"])
    assert json_sem["variables"][0]["var_qstn_qstnlit"] == "Dependência administrativa da escola"
    relatorio_sem = sem_revisao["ceb2025_relatorio_casamento.csv"].decode("utf-8-sig")
    assert "revisao" not in relatorio_sem.splitlines()[0]

    rejeicoes = {Rejeicao("escola", "TP_DEPENDENCIA", QUESTAO), Rejeicao("escola", "TP_DEPENDENCIA", CONCEITO)}
    revisado = regerar(resultado, rejeicoes)
    v = json.loads(revisado["ceb2025_microdados_tabela_de_escola_import_metadata_editor.json"])["variables"][0]
    assert v["var_qstn_qstnlit"] == "" and v["var_concept"] == [[]]
    linhas = list(csv.DictReader(io.StringIO(revisado["ceb2025_relatorio_casamento.csv"].decode("utf-8-sig")),
                                 delimiter=";"))
    assert linhas[0]["revisao"] == "rejeitado: conceito, questao" and linhas[1]["revisao"] == ""
    assert linhas[0]["questao"] == "" and linhas[0]["score_questao"] == ""
    # O original em memória não muda: dá para desfazer.
    assert resultado.tabelas[0].enriquecimento["TP_DEPENDENCIA"].questao

    assert de_json(para_json(rejeicoes, "2025")) == rejeicoes
    with pytest.raises(ValueError, match="arquivo de revisão inválido"):
        de_json(b"{}")
    with pytest.raises(ValueError):
        Rejeicao("escola", "X", "inventado")


def test_qualidade_e_linhas_por_variavel(resultado):
    [q] = qualidade(resultado)
    assert (q.chave, q.fid, q.n_variaveis, q.com_especiais) == ("escola", "F1", 2, 1)
    linhas = linhas_variaveis(resultado)
    assert [linha["variavel"] for linha in linhas] == ["TP_DEPENDENCIA", "QT_SALAS"]
    assert linhas[0]["conceito"] == "Dependência Administrativa" and linhas[0]["especiais"] == "9=nao_resposta"
    assert menor_pontuacao(linhas[0]) == 0.6 and menor_pontuacao(linhas[1]) is None
    v = json_da_variavel(resultado, "escola", "QT_SALAS")
    assert v["name"] == "QT_SALAS" and v["fid"] == "F1" and len(v) == 35


def test_artefatos_zip_e_revisao_no_pacote(resultado):
    arquivos = artefatos(resultado)
    assert sorted(arquivos) == ["ceb2025_relatorio_casamento.csv",
                                "json/ceb2025_microdados_tabela_de_escola_import_metadata_editor.json"]
    assert arquivos["json/ceb2025_microdados_tabela_de_escola_import_metadata_editor.json"] == \
        resultado.jsons[0].read_bytes()
    revisados = aplicar_revisao(arquivos, regerar(resultado, {Rejeicao("escola", "TP_DEPENDENCIA", QUESTAO)}))
    assert sorted(revisados) == sorted(arquivos)
    nomes = zipfile.ZipFile(io.BytesIO(zip_de(revisados))).namelist()
    assert nomes == list(revisados)


def test_estimativa_e_resumo(resultado):
    sem, com = estimar_segundos(False, False), estimar_segundos(True, True)
    assert sem[1] < 15 < com[0]
    app = ResultadoApp(b"", 1, False, 3.2, avisos=["Caderno ausente"], resultado=resultado,
                       avisos_processamento=["x: nenhuma questão"])
    texto = resumo_para_copiar(app, "2025", ["escola"])
    assert "Edição: 2025" in texto and "- Tabela de Escola: 2 variáveis" in texto and "Caderno ausente" in texto


def test_revisao_tira_do_censo_html_o_conceito_rejeitado(resultado, tmp_path):
    # A página mostra o conceito casado de cada variável (D20); rejeitado, ele sai dela.
    resultado.censo_html = gerar_censo_html(
        tmp_path / "saida" / "ceb2025_censo.html", [], [], [], montar_dicionario({"escola": resultado.tabelas[0].tabela}),
        ano="2025", ligacoes=montar_ligacoes({}, {"escola": {"TP_DEPENDENCIA": {"conceito": "DEPENDÊNCIA"}}}))
    original = resultado.censo_html.read_bytes()

    def ligados(pagina: bytes) -> dict:
        texto = pagina.decode("utf-8").split('<script id="app-data" type="application/json">')[1].split("</script>")[0]
        return json.loads(texto.replace("<\\/", "</"))["meta"]["ligacoes"]["conceitos"]

    assert ligados(original) == {"escola": {"TP_DEPENDENCIA": "DEPENDÊNCIA"}}
    # Só a questão rejeitada: a página não é regerada.
    assert resultado.censo_html.name not in regerar(resultado, {Rejeicao("escola", "TP_DEPENDENCIA", QUESTAO)},
                                                    original)
    revisado = regerar(resultado, {Rejeicao("escola", "TP_DEPENDENCIA", CONCEITO)}, original)
    pagina = revisado["ceb2025_censo.html"]
    assert ligados(pagina) == {}
    # Os quatro blocos de dados (e todo o resto da página) seguem os mesmos bytes.
    assert pagina.split(b',"meta":')[0] == original.split(b',"meta":')[0]
    arquivos = aplicar_revisao({"ceb2025_censo.html": original}, revisado)
    assert arquivos["ceb2025_censo.html"] == pagina
