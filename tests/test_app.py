"""Interface: os cenários do ETL_1.0 (bloqueios, painel, caso mínimo, falha) e os
fluxos do 2.0 (navegação sem perder estado, revisão, assistente, comparação)."""
import csv
import io
import zipfile

import openpyxl
import pytest
from streamlit.testing.v1 import AppTest

from censo_etl.analise.revisao import CONCEITO, Rejeicao
from conftest import RAIZ

GERAR = "interface/paginas/gerar.py"
EXPLORAR = "interface/paginas/explorar.py"
ASSISTENTE = "interface/paginas/assistente.py"
COMPARAR = "interface/paginas/comparar.py"
AJUDA = "interface/paginas/ajuda.py"


@pytest.fixture(autouse=True)
def _sem_estatisticas(monkeypatch):
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")


def _app(pagina: str | None = GERAR) -> AppTest:
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120)
    at.run()
    if pagina:
        at.switch_page(pagina).run()
    return at


def _widget(colecao, rotulo):
    return next(w for w in colecao if rotulo.lower() in (w.label or "").lower())


def _modo_arquivos(at):
    _widget(at.radio, "Forma de envio").set_value("Arquivos separados").run()


def _enviar(at, rotulo, nome, conteudo, mime="application/octet-stream"):
    _widget(at.file_uploader, rotulo).set_value((nome, conteudo, mime)).run()


def _so_dicionario(at, dicionario):
    _modo_arquivos(at)
    _enviar(at, "Dicionário", dicionario.name, dicionario.read_bytes())
    _widget(at.checkbox, "Incluir Caderno").uncheck().run()
    _widget(at.checkbox, "Incluir questionários").uncheck().run()


def _textos(colecao):
    return [w.value for w in colecao]


def test_paginas_abrem_sem_erro():
    for pagina in (None, GERAR, EXPLORAR, ASSISTENTE, COMPARAR, AJUDA):
        at = _app(pagina)
        assert not at.exception, pagina


def test_sem_dicionario_para_nos_dois_modos():
    at = _app()
    assert _textos(at.info) == ["Aguardando o dicionário de variáveis (.xlsx)."]
    _modo_arquivos(at)
    assert _textos(at.info) == ["Aguardando o dicionário de variáveis (.xlsx)."]
    assert not at.exception


def test_zip_corrompido():
    at = _app()
    _enviar(at, ".zip", "pacote.zip", b"lixo", "application/zip")
    assert _textos(at.error) == ["O .zip não pôde ser lido — arquivo corrompido ou incompleto."]
    _widget(at.button, "Trocar").click().run()                 # volta a pedir o arquivo
    assert _textos(at.info) == ["Aguardando o dicionário de variáveis (.xlsx)."]


def _zip_com_tabela_nova(dicionario_minimo) -> bytes:
    wb = openpyxl.load_workbook(dicionario_minimo)
    nova = wb.copy_worksheet(wb["Tabela_de_Escola"])
    nova.title = "Tabela_de_Avaliação"
    nova["A1"] = "Dicionário de Variáveis - Tabela de Avaliação"
    planilha = io.BytesIO()
    wb.save(planilha)
    pacote = io.BytesIO()
    with zipfile.ZipFile(pacote, "w") as zf:
        zf.writestr("dicionario_2025.xlsx", planilha.getvalue())
        zf.writestr("Escola 2025.pdf", b"")
    return pacote.getvalue()


def test_zip_mostra_reconhecimento_tabela_nova_e_pendencias(dicionario_minimo):
    at = _app()
    _enviar(at, ".zip", "pacote.zip", _zip_com_tabela_nova(dicionario_minimo), "application/zip")
    avisos = _textos(at.warning)
    assert any(a.startswith("Caderno de Conceitos ausente") for a in avisos)
    assert any("**Tabela de Avaliação (F7)** (aba `Tabela_de_Avaliação`)" in a for a in avisos)
    assert _widget(at.expander, "Reconhecimento do pacote").label.startswith(
        "Reconhecimento do pacote: 4 usado(s), 1 ignorado(s) · edição 2025")
    assert [m.value for m in at.multiselect] == [["escola", "avaliacao"]]
    assert any("pendência(s)" in i for i in _textos(at.info))     # o assistente foi chamado
    assert not at.exception


def test_opcional_marcado_sem_arquivo_bloqueia(dicionario_minimo):
    at = _app()
    _modo_arquivos(at)
    _enviar(at, "Dicionário", dicionario_minimo.name, dicionario_minimo.read_bytes())
    assert at.info[0].value.startswith("Aguardando: Caderno de Conceitos (.pdf), questionários (.pdf).")
    assert [m.value for m in at.multiselect] == [["escola"]]
    assert _widget(at.checkbox, "no censo.html").disabled   # sem questionário


def test_so_dicionario_processa_e_mudar_opcao_descarta(dicionario_minimo):
    at = _app()
    _so_dicionario(at, dicionario_minimo)
    _widget(at.button, "Processar").click().run()
    assert not at.exception
    assert at.success[0].value.startswith("Metadados gerados — 1 .json + censo.html em ")
    material, *lacunas = _textos(at.warning)
    # O dicionário mínimo não tem CO_ENTIDADE nem CO_IES: a identificação avisa (D19).
    assert material.startswith("**Material não identificado: tratado como Censo Escolar.**")
    assert "--pesquisa" in material
    assert lacunas == [
        "Caderno de Conceitos ausente — `var_concept` ficou vazio.",
        "Questionários ausentes — `var_qstn_qstnlit` ficou vazio.",
    ]
    # Os avisos do pipeline sobrevivem ao rerun que mostra o resultado.
    avisos = _widget(at.expander, "Avisos do processamento")
    assert "var_qstn_qstnlit ficará vazio" in avisos.code[0].value
    assert "Lendo dicionário" in _widget(at.expander, "Log do processamento").code[0].value
    assert "Edição: 2025" in _widget(at.expander, "Copiar resumo").code[0].value
    resultado = at.session_state["etl"].resultado
    nomes = zipfile.ZipFile(io.BytesIO(resultado.zip_bytes)).namelist()
    assert sorted(nomes) == ["ceb2025_censo.html", "ceb2025_relatorio_casamento.csv",
                             "json/ceb2025_microdados_tabela_de_escola_import_metadata_editor.json"]
    assert _widget(at.button, "Processar").disabled

    _widget(at.checkbox, "Gerar censo.html").uncheck().run()   # mudou opção → resultado descartado
    assert not at.success
    assert not _widget(at.button, "Processar").disabled


def test_falha_no_processamento_aparece_na_tela_e_no_log(dicionario_minimo, monkeypatch, caplog):
    import censo_etl.pipeline

    def falhar(*args, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(censo_etl.pipeline, "gerar_metadados", falhar)
    at = _app()
    _so_dicionario(at, dicionario_minimo)
    _widget(at.button, "Processar").click().run()
    assert at.error[0].value == "**Processamento falhou.**\n\nRuntimeError: falha simulada"
    assert at.session_state["etl"].resultado is None
    registro = next(r for r in caplog.records if r.name == "app")
    assert registro.exc_info and "falha simulada" in registro.getMessage()


def test_trocar_de_pagina_nao_perde_insumos_nem_resultado(dicionario_minimo):
    at = _app()
    _so_dicionario(at, dicionario_minimo)
    _widget(at.checkbox, "Gerar censo.html").uncheck().run()
    _widget(at.button, "Processar").click().run()
    at.switch_page(EXPLORAR).run()
    assert not at.exception and [m.label for m in at.metric][:2] == ["Conceito", "Pergunta literal"]
    at.switch_page(GERAR).run()
    assert at.success[0].value.startswith("Metadados gerados — 1 .json em ")   # resultado continua
    assert not _widget(at.checkbox, "Gerar censo.html").value                   # e a opção também
    assert _widget(at.button, "Processar").disabled


def test_revisao_regera_o_pacote(dicionario_minimo):
    at = _app()
    _so_dicionario(at, dicionario_minimo)
    _widget(at.button, "Processar").click().run()
    s = at.session_state["etl"]
    s.rejeicoes.add(Rejeicao("escola", "TP_DEPENDENCIA", CONCEITO))
    at.switch_page(EXPLORAR).run()
    _widget(at.button, "Aplicar revisão").click().run()
    assert not at.exception
    s = at.session_state["etl"]
    assert s.rejeicoes_aplicadas == {Rejeicao("escola", "TP_DEPENDENCIA", CONCEITO)}
    relatorio = zipfile.ZipFile(io.BytesIO(s.resultado.zip_bytes)).read("ceb2025_relatorio_casamento.csv")
    linhas = list(csv.DictReader(io.StringIO(relatorio.decode("utf-8-sig")), delimiter=";"))
    assert linhas[1]["variavel"] == "TP_DEPENDENCIA" and linhas[1]["revisao"] == "rejeitado: conceito"
    # O original continua guardado: a revisão sempre parte dele.
    assert "revisao" not in s.resultado.artefatos_originais["ceb2025_relatorio_casamento.csv"].decode("utf-8-sig")


def test_assistente_gera_perfil_que_o_processamento_usa(dicionario_minimo):
    wb = openpyxl.load_workbook(dicionario_minimo)
    wb["Tabela_de_Escola"].title = "Tabela_de_Estabelecimento"
    planilha = io.BytesIO()
    wb.save(planilha)
    pacote = io.BytesIO()
    with zipfile.ZipFile(pacote, "w") as zf:
        zf.writestr("dicionario_2026.xlsx", planilha.getvalue())

    at = _app(ASSISTENTE)
    _enviar(at, ".zip", "pacote_2026.zip", pacote.getvalue(), "application/zip")
    decisao = at.radio[0]
    assert decisao.value == "manter"
    decisao.set_value("apelido:escola").run()
    assert "apelidos" in at.code[0].value
    _widget(at.button, "Usar este perfil").click().run()
    s = at.session_state["etl"]
    assert s.perfil.nome == "perfil_edicao_2026.toml" and s.perfil_origem == "assistente"

    at.switch_page(GERAR).run()
    assert [m.value for m in at.multiselect] == [["escola"]]   # a aba virou Escola (F1)
    assert _widget(at.expander, "Perfil de edição").label.endswith("em uso: perfil_edicao_2026.toml")


def test_perfil_invalido_mostra_onde_esta_o_erro(dicionario_minimo):
    at = _app()
    _so_dicionario(at, dicionario_minimo)
    _enviar(at, "Perfil de edição (.toml)", "perfil.toml", b"[identificacao]\nlimiar_nome = 3", "application/toml")
    assert "identificacao.limiar_nome: limiar deve estar entre 0 e 1" in at.error[0].value


def test_comparar_edicoes(dicionario_minimo, tmp_path):
    wb = openpyxl.load_workbook(dicionario_minimo)
    wb["Tabela_de_Escola"].append([5, "IN_NOVA", "Nova", "Num", 1, None, "s", "s"])
    novo = tmp_path / "dicionario_2026.xlsx"
    wb.save(novo)
    at = _app(COMPARAR)
    _enviar(at, "Edição anterior", dicionario_minimo.name, dicionario_minimo.read_bytes())
    _enviar(at, "Edição nova", novo.name, novo.read_bytes())
    assert not at.exception
    metricas = {m.label: m.value for m in at.metric}
    assert metricas["Variável nova"] == "1" and metricas["Variável removida"] == "0"


def test_educacao_superior_processa_e_revisa_com_a_configuracao_dela(tmp_path):
    """A lista de tabelas, o processamento e a revisão seguem a configuração da
    Educação Superior (a ordenação das abas fora dela levantava ValueError)."""
    from test_educacao_superior import _planilha_superior

    dicionario = _planilha_superior(tmp_path / "dicionario_2025.xlsx")   # reconhecido pelo conteúdo
    at = _app()
    _so_dicionario(at, dicionario)
    assert not at.exception
    assert at.multiselect[0].options == ["Tabela de Curso (F5)", "Tabela de Docente (F6)"]
    # O material é só informado (D19): nenhum seletor, e o Caderno "não se aplica".
    assert "Material identificado: Censo da Educação Superior (pelo conteúdo do dicionário)" in _textos(at.info)
    assert not any("Material" in w for w in _textos(at.warning))
    assert not [r for r in at.radio if "pesquisa" in r.label.lower() or "material" in r.label.lower()]
    assert any("não se aplica: o Censo da Educação Superior" in m.value for m in at.markdown)
    completa = _widget(at.checkbox, "Saída completa")
    assert completa.value and completa.disabled
    _widget(at.button, "Processar").click().run()
    assert not at.exception
    s = at.session_state["etl"]
    esperados = ["ces2025_censo.html", "ces2025_relatorio_casamento.csv",
                 "json/ces2025_microdados_tabela_de_curso_import_metadata_editor.json",
                 "json/ces2025_microdados_tabela_de_docente_import_metadata_editor.json"]
    assert sorted(zipfile.ZipFile(io.BytesIO(s.resultado.zip_bytes)).namelist()) == esperados
    assert "Censo da Educação Superior" in _widget(at.expander, "Copiar resumo").code[0].value
    # Sem Caderno no material, a falta dele não é lacuna.
    assert not any("Caderno" in w for w in _textos(at.warning))
    s.rejeicoes.add(Rejeicao("curso", "IN_INTEGRAL", CONCEITO))
    at.switch_page(EXPLORAR).run()
    assert not at.exception
    _widget(at.button, "Aplicar revisão").click().run()
    assert not at.exception
    s = at.session_state["etl"]
    assert sorted(zipfile.ZipFile(io.BytesIO(s.resultado.zip_bytes)).namelist()) == esperados
