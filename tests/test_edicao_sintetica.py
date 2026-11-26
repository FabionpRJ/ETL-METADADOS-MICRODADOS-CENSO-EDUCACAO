"""Edição sintética de 2026: cada mudança estrutural é detectada, explicada e
resolvida SÓ com um perfil TOML gerado pelo assistente — sem editar Python.

O dicionário fabricado traz, de uma vez:
- a aba de Escola com outro nome ("Tabela_de_Estabelecimento");
- uma aba nova ("Tabela_de_Avaliação");
- a coluna "Categoria" rebatizada ("Valores possíveis");
- categorias na notação "1 = Sim";
- um rótulo de código especial que nenhum marcador conhece;
- um tipo fora de Num/Char/Data ("Inteiro").
"""
import io
import json
import zipfile

import openpyxl
import pytest

from censo_etl import configuracao
from censo_etl.analise.assistente import diagnosticar_zip_enviado, gerar_perfil, montar_perfil
from censo_etl.pipeline import gerar_metadados

CAB = ["N", "Nome da Variável", "Descrição", "Tipo", "Tam.(1)", "Valores possíveis", "Coleta por ano"]


def _aba(wb, titulo, linhas):
    ws = wb.create_sheet(titulo)
    ws.append([f"Dicionário de Variáveis - {titulo}"])
    ws.append(CAB)
    ws.append([None] * 6 + [25, 26])
    for linha in linhas:
        ws.append(linha)


def _dicionario_2026() -> bytes:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    _aba(wb, "Tabela_de_Estabelecimento", [
        [1, "CO_ENTIDADE", "Código da escola", "Num", 8, None, "s", "s"],
        [2, "IN_AGUA_POTAVEL", "Fornece água potável", "Num", 1, "1 = Sim\n0 = Não", "s", "s"],
        [3, "QT_SALAS", "Quantidade de salas", "Inteiro", 4, "99999 - valor corrigido pela crítica do INEP", "s", "s"],
    ])
    _aba(wb, "Tabela_de_Avaliação", [
        [1, "CO_ENTIDADE", "Código da escola", "Num", 8, None, "s", "s"],
        [2, "NU_NOTA", "Nota da avaliação", "Num", 4, None, "n", "s"],
    ])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _pacote() -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("dicionario/dicionario_dados_2026.xlsx", _dicionario_2026())
    buffer.seek(0)
    buffer.name = "microdados_censo_escolar_2026.zip"
    return buffer


@pytest.fixture
def diagnostico():
    return diagnosticar_zip_enviado(_pacote())


def _variavel(json_path, nome):
    return next(v for v in json.loads(json_path.read_text(encoding="utf-8"))["variables"] if v["name"] == nome)


def test_sem_perfil_cada_mudanca_vira_pendencia(diagnostico):
    assert diagnostico.ano == "2026"
    tipos = {p.id: p.tipo for p in diagnostico.pendencias}
    assert tipos == {
        "tabela_nova:Tabela_de_Estabelecimento": "tabela_nova",
        "tabela_nova:Tabela_de_Avaliação": "tabela_nova",
        "coluna:categoria:valores possiveis": "coluna",
        "categoria:=": "categoria",
        "tipo:Inteiro": "tipo",
        "sentinela:valor corrigido pela critica do inep": "sentinela",
    }
    sugestoes = {p.id: p.sugestao for p in diagnostico.pendencias}
    # Conservador no que é decisão de conteúdo; resolve o que é só formato.
    assert sugestoes["tabela_nova:Tabela_de_Estabelecimento"] == "manter"
    assert sugestoes["sentinela:valor corrigido pela critica do inep"] == "manter"
    assert sugestoes["coluna:categoria:valores possiveis"] == "aceitar"
    assert sugestoes["categoria:="] == "aceitar"
    assert sugestoes["tipo:Inteiro"] == "tipo:Num"


def test_perfil_do_assistente_resolve_tudo_sem_editar_codigo(diagnostico, tmp_path):
    escolhas = {
        "tabela_nova:Tabela_de_Estabelecimento": "apelido:escola",
        "tabela_nova:Tabela_de_Avaliação": "registrar",
        "sentinela:valor corrigido pela critica do inep": "imputacao",
    }
    texto = gerar_perfil(diagnostico, escolhas)           # já validado ao gerar
    (tmp_path / "dic.xlsx").write_bytes(_dicionario_2026())

    sem = gerar_metadados(tmp_path / "dic.xlsx", tmp_path / "sem", ano="2026", gerar_html=False)
    assert [t.chave for t in sem.tabelas] == ["estabelecimento", "avaliacao"]   # duas tabelas novas
    assert any("lidas pela posição" in a for a in sem.avisos)

    cfg = configuracao.carregar(ano="2026", perfis=[("perfil_2026.toml", texto)])
    com = gerar_metadados(tmp_path / "dic.xlsx", tmp_path / "com", ano="2026", gerar_html=False, configuracao=cfg)
    assert [(t.chave, t.tabela.fid) for t in com.tabelas] == [("escola", "F1"), ("avaliacao", "F7")]
    assert not any("lidas pela posição" in a or "formato não reconhecido" in a or "tipo(s) fora" in a
                   for a in com.avisos)

    escola = next(t for t in com.tabelas if t.chave == "escola").json
    assert escola.name == "ceb2026_microdados_tabela_de_estabelecimento_import_metadata_editor.json"
    agua = _variavel(escola, "IN_AGUA_POTAVEL")
    assert agua["var_catgry_labels"] == [{"value": "0", "labl": "Não"}, {"value": "1", "labl": "Sim"}]
    salas = _variavel(escola, "QT_SALAS")
    assert salas["var_invalrng"] == {"values": ["99999"]}
    assert salas["var_imputation"].startswith("Código 99999: marca de tratamento de consistência")
    assert salas["var_format"]["type"] == "numeric"

    # O perfil fica pronto para virar config/edicoes/2026.toml.
    assert "config/edicoes/2026.toml" in texto
    pasta = tmp_path / "config"
    import shutil
    shutil.copytree(configuracao.PASTA_PADRAO, pasta)
    (pasta / "edicoes" / "2026.toml").write_text(texto, encoding="utf-8")
    assert configuracao.carregar(ano="2026", pasta=pasta).por_chave["avaliacao"].fid == "F7"


def test_tabela_nova_citada_e_registrada_junto(diagnostico):
    """Ligar um questionário a uma tabela nova exige registrá-la; o assistente faz isso sozinho."""
    from censo_etl.analise.assistente import Opcao, Pendencia

    diagnostico.pendencias.append(Pendencia(
        "questionario:x.pdf", "questionario", "x", "x",
        [Opcao("manter", "ignorar"),
         Opcao("tabela:avaliacao", "da avaliação",
               {"acrescentar": {"tabelas": {"avaliacao": {"questionarios": [["avaliacao"]]}}}})], "manter"))
    perfil = montar_perfil(diagnostico, {"questionario:x.pdf": "tabela:avaliacao"})
    assert perfil["tabelas"]["avaliacao"]["fid"] == "F7"
    cfg = configuracao.carregar(perfis=[("p", configuracao.para_toml(perfil))])
    assert cfg.por_chave["avaliacao"].questionarios == (frozenset({"avaliacao"}),)


def test_varios_questionarios_por_tabela(tmp_path):
    """Risco do §8.15: a tabela larga de 2022-2024 pode receber mais de um questionário."""
    from censo_etl.insumos.pacote import localizar_questionarios

    for nome in ("Escola 2024.pdf", "Aluno 2024.pdf", "Turma 2024.pdf"):
        (tmp_path / nome).write_bytes(b"")
    assert [p.name for p in localizar_questionarios(tmp_path, "escola")] == ["Escola 2024.pdf"]
    cfg = configuracao.carregar(perfis=[("p", '[acrescentar.tabelas.escola]\nquestionarios = [["aluno"]]')])
    with configuracao.usar(cfg):
        assert [p.name for p in localizar_questionarios(tmp_path, "escola")] == ["Escola 2024.pdf", "Aluno 2024.pdf"]
