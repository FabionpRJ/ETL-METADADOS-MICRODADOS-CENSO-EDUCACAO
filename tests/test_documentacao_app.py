"""Aba "Documentação para desenvolvedores" (Ajuda): funções puras e a tela."""
import pytest
from streamlit.testing.v1 import AppTest

from conftest import RAIZ
from interface import documentacao
from interface.documentacao import Guia

AJUDA = "interface/paginas/ajuda.py"
ABA = "Documentação para desenvolvedores"


# ---------------------------------------------------------------------------
# Funções puras
# ---------------------------------------------------------------------------

def test_guias_indice_primeiro_e_titulos():
    lista = documentacao.guias()
    assert lista[0].arquivo == "README.md"
    proprios = [g.arquivo for g in lista if g.pasta == "docs/desenvolvimento"]
    assert proprios[1:] == sorted(proprios[1:])
    titulos = {g.arquivo: g.titulo for g in lista}
    assert titulos["03_percurso_de_um_processamento.md"] == "Percurso de um processamento"
    assert titulos["08_referencia_dos_modulos.md"] == "Referência dos módulos"
    assert len(proprios) == 9
    # As decisões de domínio entram no fim, lidas de docs/ (o arquivo não muda de lugar).
    assert (lista[-1].arquivo, lista[-1].titulo, lista[-1].pasta) == ("decisoes.md", "Decisões de domínio", "docs")


def test_secoes_ignoram_blocos_de_codigo_e_sumario():
    texto = "# T\n## Um\n```bash\n## não é seção\n```\n## Dois\n## Três\n"
    assert documentacao.secoes(texto) == ["Um", "Dois", "Três"]
    assert documentacao.sumario(texto) == "- Um\n- Dois\n- Três"
    assert documentacao.sumario("# T\n## Só uma\n") == ""


def test_busca_sem_acento_e_por_secao():
    lista = [Guia("a.md", "Guia A", "# Guia A\n## Configuração\nA ContextVar guarda a ativa.\nOutra ContextVar.\n"),
             Guia("b.md", "Guia B", "# Guia B\n## Testes\nNada aqui.\n")]
    resultados = documentacao.buscar(lista, "contextvar")
    assert [(r.arquivo, r.secao) for r in resultados] == [("a.md", "Configuração")]   # uma por seção
    assert "ContextVar guarda" in resultados[0].trecho
    assert documentacao.buscar(lista, "configuracao")[0].secao == "Configuração"      # sem acento
    assert documentacao.buscar(lista, "x") == []                                      # termo curto
    com_diagrama = [Guia("c.md", "C", "# C\n## S\n```mermaid\nA[ContextVar]\n```\n```bash\npytest -m lento\n```\n")]
    assert documentacao.buscar(com_diagrama, "contextvar") == []                      # não busca no Mermaid
    assert documentacao.buscar(com_diagrama, "pytest")[0].trecho == "pytest -m lento"  # busca nos comandos


def test_busca_nos_guias_reais():
    resultados = documentacao.buscar(documentacao.guias(), "ContextVar")
    assert any(r.arquivo == "03_percurso_de_um_processamento.md" for r in resultados)


@pytest.mark.parametrize("link, esperado", [
    ("[Testes](05_testes.md)", "**Testes** (guia *Testes*, no seletor acima)"),
    ("[roteiro](../nova_edicao.md)", "**roteiro** (aba *Chegou uma edição nova* desta página)"),
    ("[decisões](../decisoes.md)", "**decisões** (guia *Decisões de domínio*, no seletor acima)"),
    ("[arquitetura](../arquitetura.md#camadas)", "**arquitetura** (`docs/arquitetura.md` no repositório)"),
    ("[README](../../README.md)", "**README** (`README.md` no repositório)"),
    ("[`pipeline.py`](../../censo_etl/pipeline.py)", "**`pipeline.py`** (`censo_etl/pipeline.py` no repositório)"),
    ("[site](https://keepachangelog.com)", "[site](https://keepachangelog.com)"),
])
def test_links_nao_recarregam_a_pagina(link, esperado):
    titulos = {"05_testes.md": "Testes", "decisoes.md": "Decisões de domínio"}
    assert documentacao.transformar_links(link, titulos) == esperado


@pytest.mark.parametrize("link, esperado", [
    ("[histórico](historico.md)", "**histórico** (`docs/historico.md` no repositório)"),
    ("[roteiro](nova_edicao.md)", "**roteiro** (aba *Chegou uma edição nova* desta página)"),
    ("[Testes](desenvolvimento/05_testes.md)", "**Testes** (guia *Testes*, no seletor acima)"),
    ("[D1](decisoes.md#d1)", "**D1** (guia *Decisões de domínio*, no seletor acima)"),
])
def test_links_de_guia_extra_partem_de_docs(link, esperado):
    titulos = {"05_testes.md": "Testes", "decisoes.md": "Decisões de domínio"}
    assert documentacao.transformar_links(link, titulos, pasta="docs") == esperado


def test_links_para_o_github_com_repositorio_configurado():
    url = "https://github.com/org/etl"
    texto = "Veja `censo_etl/pipeline.py` e [arquitetura](../arquitetura.md).\n```bash\ncat `censo_etl/cli.py`\n```\n"
    saida = documentacao.transformar_links(texto, {}, url)
    assert "[`censo_etl/pipeline.py`](https://github.com/org/etl/blob/main/censo_etl/pipeline.py)" in saida
    assert "[arquitetura](https://github.com/org/etl/blob/main/docs/arquitetura.md)" in saida
    assert "cat `censo_etl/cli.py`" in saida            # dentro de bloco de código, intocado
    assert "(?doc=" not in saida and "localhost" not in saida


def test_separar_mermaid():
    texto = "antes\n```mermaid\nflowchart LR\n  A --> B\n```\ndepois\n"
    partes = documentacao.separar_mermaid(texto)
    assert [(p.tipo, p.conteudo) for p in partes] == [
        ("markdown", "antes"), ("mermaid", "flowchart LR\n  A --> B"), ("markdown", "depois")]
    assert documentacao.separar_mermaid("```mermaid\nsem fim")[0].conteudo == "```mermaid\nsem fim"


def test_todo_guia_real_prepara_sem_links_relativos():
    lista = documentacao.guias()
    for guia in lista:
        markdown = "\n".join(p.conteudo for p in documentacao.preparar(guia, lista) if p.tipo == "markdown")
        restantes = [m for m in documentacao._LINK.findall(markdown) if not m[1].startswith(("http", "#"))]
        assert restantes == [], guia.arquivo
    assert any(p.tipo == "mermaid" for g in lista for p in documentacao.preparar(g, lista))


# ---------------------------------------------------------------------------
# Tela
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _sem_estatisticas(monkeypatch):
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")


def _ajuda() -> AppTest:
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120)
    at.run()
    at.switch_page(AJUDA).run()
    return at


def test_abas_e_decisoes_dentro_da_documentacao():
    at = _ajuda()
    assert [t.label for t in at.tabs] == ["Glossário dos campos", "Perguntas frequentes",
                                         "Chegou uma edição nova", ABA]
    at.selectbox[0].set_value("decisoes.md").run()
    assert any("D1. Códigos especiais" in m.value for m in at.markdown)
    assert not at.exception


def test_cada_guia_abre_sem_erro():
    at = _ajuda()
    # `options` do AppTest traz os títulos formatados; `set_value` recebe o arquivo.
    arquivos = [g.arquivo for g in documentacao.guias()]
    for arquivo in arquivos:
        at.selectbox[0].set_value(arquivo).run()
        assert not at.exception, arquivo
    assert at.session_state["etl"].guia_dev == arquivos[-1]


def test_busca_leva_ao_guia_e_o_guia_sobrevive_a_troca_de_pagina():
    at = _ajuda()
    at.text_input(key="busca_dev").set_value("ContextVar").run()
    botao = next(b for b in at.button if b.label.startswith("Percurso de um processamento"))
    botao.click().run()
    assert at.selectbox[0].value == "03_percurso_de_um_processamento.md"
    assert at.session_state["etl"].guia_dev == "03_percurso_de_um_processamento.md"
    assert at.text_input(key="busca_dev").value == ""          # a busca é limpa ao abrir o guia
    at.switch_page("interface/paginas/gerar.py").run()
    at.switch_page(AJUDA).run()
    assert at.selectbox[0].value == "03_percurso_de_um_processamento.md"
    assert not at.exception


def test_diagrama_vira_codigo_recolhivel():
    at = _ajuda()
    at.selectbox[0].set_value("01_visao_geral.md").run()
    # Um expansor com ícone aparece no AppTest como `status`.
    assert any(getattr(e, "label", "") == "Diagrama (renderizado no GitHub)" for e in [*at.expander, *at.status])
    assert any("flowchart TB" in c.value for c in at.code)
