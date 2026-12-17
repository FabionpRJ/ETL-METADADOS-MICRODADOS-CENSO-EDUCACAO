"""O censo.html, guia dos microdados (docs/decisoes.md D20).

Títulos e modos vêm de `[textos.censo_html]` da configuração, o `{ano}` é a
edição, o bloco `meta` resume os outros quatro (que não mudam em relação ao
ETL_1.0) e a página não carrega nada da rede.
"""
import json
import re

import pytest

from censo_etl import configuracao
from censo_etl.configuracao import ConfiguracaoInvalida, carregar
from censo_etl.pipeline import gerar_metadados
from censo_etl.saidas.censo_html import TEMPLATE, gerar_censo_html, montar_ligacoes, valores_especiais
from comparacao import comparar_app_data

APP = re.compile(r'<script id="app-data" type="application/json">(.*?)</script>', re.S)


def _app_data(html: str) -> dict:
    return json.loads(APP.search(html).group(1).replace("<\\/", "</"))


def _modos(html: str) -> list[str]:
    return re.findall(r'class="mode-btn" data-mode="(\w+)"', html)


def _variavel(nome: str, **kw) -> dict:
    return {"ordem": 1, "nome": nome, "descricao": "D", "tipo": "Num", "tamanho": 1, "universo": "Coletado em 2025",
            "notas": "", "categorias": [], "aplicabilidade": [], **kw}


DICIONARIO = [
    {"id": "escola", "titulo": "Escola", "fonte": "Aba", "variaveis": [
        _variavel("TP_A", categorias=[{"valor": "1", "rotulo": "Sim"}, {"valor": "9", "rotulo": "Não informado"}]),
        _variavel("QT_B", categorias=[{"valor": "88888", "rotulo": "valor extremo"}]),
        _variavel("IN_C", aplicabilidade=["(.) Não aplicável"])]},
    {"id": "turma", "titulo": "Turma", "fonte": "Aba", "variaveis": [_variavel("TP_D")]},
]
CONCEITOS = [{"conceito": "A", "secao": "S", "definicao": "", "categorias": [], "destaques": []}]
QUADROS = [{"id": "q1", "titulo": "Q", "cols": ["c"], "labels": ["C"], "rows": [{"c": "1"}, {"c": "2"}]}]
QUESTIONARIOS = [{"id": "escola", "titulo": "Escola", "perguntas": [{"numero": "1", "texto": "P"},
                                                                    {"numero": "2", "texto": "Q"}]}]


def _gerar(tmp_path, **kw) -> str:
    destino = gerar_censo_html(tmp_path / "censo.html", CONCEITOS, QUADROS, QUESTIONARIOS, DICIONARIO, **kw)
    return destino.read_text(encoding="utf-8")


def test_censo_escolar_tem_titulo_da_edicao_e_os_quatro_modos(tmp_path, dicionario_minimo):
    gerar_metadados(dicionario_minimo, tmp_path / "saida", ano="2025")
    html = (tmp_path / "saida" / "ceb2025_censo.html").read_text(encoding="utf-8")
    assert "<title>Guia dos Microdados do Censo Escolar 2025</title>" in html
    assert '<h1 class="brand-title">Guia dos Microdados do Censo Escolar 2025</h1>' in html
    assert "Censo da Educação Superior" not in html
    assert _modos(html) == ["conceitos", "dicionario", "quadros", "questionarios"]
    assert ">Glossário de Conceitos</button>" in html and ">Quadros de Referência</button>" in html
    assert "Não é uma publicação do INEP" in html


def test_o_ano_do_titulo_acompanha_a_edicao(tmp_path, dicionario_minimo):
    gerar_metadados(dicionario_minimo, tmp_path / "s2024", ano="2024")
    html = (tmp_path / "s2024" / "ceb2024_censo.html").read_text(encoding="utf-8")
    assert "<title>Guia dos Microdados do Censo Escolar 2024</title>" in html
    assert "2025" not in html.split('<script id="app-data"')[0]       # nada fixo no template
    assert _app_data(html)["meta"]["ano"] == "2024"
    # sem ano conhecido, o marcador some do título
    assert "<title>Guia dos Microdados do Censo Escolar</title>" in _gerar(tmp_path, ano=None)


def test_meta_resume_os_blocos_e_vem_por_ultimo(tmp_path, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1797465600")             # 2026-12-17
    dados = _app_data(_gerar(tmp_path, ano="2025", pesquisa="escolar"))
    assert list(dados) == ["conceitos", "quadros", "questionarios", "dicionario", "meta"]
    meta = dados["meta"]
    assert meta["contagens"] == {
        "tabelas": len(dados["dicionario"]),
        "variaveis": sum(len(t["variaveis"]) for t in dados["dicionario"]),
        "conceitos": len(dados["conceitos"]), "quadros": len(dados["quadros"]),
        "questionarios": len(dados["questionarios"]),
        "perguntas": sum(len(q["perguntas"]) for q in dados["questionarios"])}
    assert meta["contagens"] == {"tabelas": 2, "variaveis": 4, "conceitos": 1, "quadros": 1,
                                 "questionarios": 1, "perguntas": 2}
    assert meta["gerado_em"] == "2026-12-17"
    assert meta["pesquisa"] == "escolar" and meta["nome_curto"] == "Censo Escolar"
    assert meta["titulo"] == "Guia dos Microdados do Censo Escolar 2025"
    assert set(meta) >= {"subtitulo", "fonte", "versao_etl"}


def test_legenda_de_valores_especiais_vem_do_rotulo(tmp_path):
    lista = valores_especiais(DICIONARIO)
    assert [(v["valor"], v["tipo"], v["variaveis"]) for v in lista] == [
        ("88888", "imputacao", 1), ("9", "nao_resposta", 1), ("(.)", "nao_aplicavel", 1)]


def test_ligacoes_so_com_o_que_existe():
    ligacoes = montar_ligacoes({"escola": ["escola"], "turma": []},
                               {"escola": {"TP_A": {"conceito": "A"}, "QT_B": None}})
    assert ligacoes == {"questionarios": {"escola": ["escola"]}, "conceitos": {"escola": {"TP_A": "A"}}}


def test_sem_caderno_os_modos_do_caderno_somem(tmp_path):
    # O que decide é o tem_caderno do módulo de PDF, não o nome da pesquisa.
    assert _modos(_gerar(tmp_path, tem_caderno=False)) == ["dicionario", "questionarios"]
    assert _modos(_gerar(tmp_path, tem_caderno=True)) == ["conceitos", "dicionario", "quadros", "questionarios"]


def test_ordem_e_nome_dos_modos_vem_da_configuracao(tmp_path):
    perfil = ('[textos.censo_html]\ntitulo = "Guia {ano}"\n'
              'modos = [{ chave = "questionarios", rotulo = "Formulários" }, '
              '{ chave = "dicionario", rotulo = "Variáveis" }]\n')
    with configuracao.usar(carregar(perfis=[("perfil.toml", perfil)])):
        html = _gerar(tmp_path, ano="2030")
    assert "<title>Guia 2030</title>" in html
    assert _modos(html) == ["questionarios", "dicionario"] and ">Formulários</button>" in html


@pytest.mark.parametrize("modos, mensagem", [
    ('[{ chave = "glossario", rotulo = "G" }]', "modo(s) desconhecido(s): glossario"),
    ('[{ chave = "dicionario", rotulo = "A" }, { chave = "dicionario", rotulo = "B" }]', "modo repetido"),
    ('[]', "esperada lista não vazia"),
])
def test_validacao_dos_modos(modos, mensagem):
    with pytest.raises(ConfiguracaoInvalida, match=re.escape(mensagem)):
        carregar(perfis=[("perfil.toml", f"[textos.censo_html]\nmodos = {modos}\n")])


def test_textos_da_configuracao_sao_escapados(tmp_path):
    perfil = '[textos.censo_html]\nsubtitulo = "<b>A & B</b>"\n'
    with configuracao.usar(carregar(perfis=[("perfil.toml", perfil)])):
        html = _gerar(tmp_path)
    assert "&lt;b&gt;A &amp; B&lt;/b&gt;" in html and "<b>A & B</b>" not in html


def test_dado_com_marcador_nao_e_trocado(tmp_path):
    dic = [{**DICIONARIO[1], "variaveis": [_variavel("X", descricao="__TITULO__ </script>")]}]
    html = gerar_censo_html(tmp_path / "c.html", [], [], [], dic).read_text(encoding="utf-8")
    assert _app_data(html)["dicionario"][0]["variaveis"][0]["descricao"] == "__TITULO__ </script>"


def test_pagina_nao_carrega_nada_da_rede(tmp_path):
    for html in (TEMPLATE.read_text(encoding="utf-8"), _gerar(tmp_path)):
        pagina = APP.sub("", html)          # o texto dos dados pode citar endereços; a página não os carrega
        assert not re.search(r"""(?:src|href|action)\s*=\s*["']?\s*(?:https?:)?//""", pagina, re.I)
        assert not re.search(r"@import|url\(\s*['\"]?\s*(?:https?:)?//", pagina, re.I)
        assert not re.search(r"fetch\(|XMLHttpRequest|new\s+WebSocket|navigator\.sendBeacon", pagina)
        assert "fonts.googleapis" not in pagina and "fonts.gstatic" not in pagina


def test_comparador_olha_so_o_app_data_sem_meta(tmp_path):
    base = _gerar(tmp_path, ano="2025")
    outra = re.sub(r'"gerado_em":"[^"]*"', '"gerado_em":"1999-01-01"', base).replace("<title>", "<title>X ")
    assert comparar_app_data(base, outra) == []
    sem_meta = APP.sub(lambda m: m.group(0).replace(m.group(1), m.group(1)[:m.group(1).index(',"meta":')] + "}"),
                       base)
    assert comparar_app_data(sem_meta, base) == []           # referência do 1.0 não tem `meta`
    mudou = base.replace('"nome":"TP_D"', '"nome":"TP_E"')
    assert comparar_app_data(base, mudou) == ["app-data $.dicionario[1].variaveis[0].nome: 'TP_D' × 'TP_E'"]
    assert comparar_app_data(base, "<html></html>") == ["bloco app-data ausente na nova"]
