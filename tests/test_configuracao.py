"""Configuração externa (config/*.toml) e perfis de edição.

A configuração padrão tem de reproduzir as constantes do ETL_1.0 (a paridade
de saída prova o conjunto; aqui ficam os valores que mais pesam). Os perfis
têm de valer de fato no comportamento, e a validação tem de dizer onde está
o erro.
"""
import shutil
import threading
import tomllib

import pytest

from censo_etl import configuracao
from censo_etl.configuracao import ConfiguracaoInvalida, carregar, para_toml, usar


def _perfil(texto: str):
    return [("perfil.toml", texto)]


def test_padrao_reproduz_o_etl_1():
    cfg = configuracao.padrao()
    assert cfg.chaves == ("escola", "matricula", "docente", "turma", "gestor", "curso_tecnico")
    assert [t.fid for t in cfg.tabelas] == ["F1", "F2", "F3", "F4", "F5", "F6"]
    assert cfg.primeiro_fid_novo == 7
    assert cfg.por_chave["curso_tecnico"].assinatura == {"curso", "tecnico"}
    assert cfg.por_chave["curso_tecnico"].questionarios == (frozenset({"turma"}),)
    assert cfg.por_chave["escola"].apelidos == (frozenset({"unidade", "coleta"}),)
    assert cfg.identificacao.limiar_nome == 0.50 and cfg.identificacao.caderno_limiar == 0.55
    assert cfg.identificacao.delimitadores == (";", ",", "\t", "|")
    assert cfg.casamento.limiar_questao == 0.50 and cfg.casamento.limiar_conceito == 0.55
    assert cfg.formato.decimais == {"LATITUDE": 6, "LONGITUDE": 6}
    assert cfg.textos.prefixo_edicao == "ceb"
    assert "nao informad" in cfg.valores_especiais.marcadores_nao_resposta
    assert list(cfg.dicionario.colunas) == ["ordem", "nome", "descricao", "tipo", "tamanho", "categoria", "anos"]
    assert configuracao.e_padrao(cfg)


def test_perfil_substitui_e_acrescenta():
    cfg = carregar(perfis=_perfil('''
[identificacao]
limiar_nome = 0.6

[tabelas.escola]
apelidos = [["cadastro", "escolar"]]

[acrescentar.identificacao]
tokens_ruido = ["consolidado2"]

[acrescentar.tabelas.turma]
questionarios = [["curso", "tecnico"]]

[tabelas.avaliacao]
fid = "F9"
rotulo = "Avaliação"
base_saida = "tabela_avaliacao"
assinatura = ["avaliacao"]
'''))
    assert cfg.identificacao.limiar_nome == 0.6
    assert cfg.por_chave["escola"].apelidos == (frozenset({"cadastro", "escolar"}),)   # substituiu
    assert "consolidado2" in cfg.identificacao.tokens_ruido and "tabela" in cfg.identificacao.tokens_ruido
    assert cfg.por_chave["turma"].questionarios == (frozenset({"turma"}), frozenset({"curso", "tecnico"}))
    assert cfg.chaves[-1] == "avaliacao" and cfg.primeiro_fid_novo == 10
    assert cfg.por_chave["avaliacao"].questionarios == () and cfg.por_chave["avaliacao"].secoes_caderno == ()
    assert cfg.origens[-1] == "perfil.toml"
    assert not configuracao.e_padrao(cfg)
    assert configuracao.e_padrao(cfg, "casamento")   # só as seções tocadas mudam


@pytest.mark.parametrize("texto, mensagem", [
    ("[identificacao]\nlimiar_nom = 0.5", "identificacao: chave(s) desconhecida(s): limiar_nom"),
    ("[identificacao]\nlimiar_nome = 1.5", "identificacao.limiar_nome: limiar deve estar entre 0 e 1"),
    ('[tabelas.matricula]\nfid = "F1"', "tabelas.matricula.fid: F1 já é o fid de escola"),
    ('[tabelas.escola]\nfid = "1"', 'esperado "F" seguido de número'),
    ('[tabelas.nova]\nfid = "F7"', "tabelas.nova.assinatura: chave obrigatória ausente"),
    ('[tabelas.escola]\nsecoes_caderno = ["aluno"]', "seções do Caderno: escola, turma, pessoa_fisica"),
    ("[dicionario]\npadroes_categoria = ['(']", "dicionario.padroes_categoria[0]: expressão inválida"),
    ("[dicionario]\npadroes_categoria = ['^(\\d+)$']", "precisa de 2 grupos"),
    ("[outra_coisa]\nx = 1", "seção(ões) desconhecida(s): outra_coisa"),
    ("[acrescentar.identificacao]\nlimiar_nome = 0.4", "só entram listas e tabelas"),
    ("[identificacao", "perfil.toml: TOML inválido"),
])
def test_validacao_diz_onde_esta_o_erro(texto, mensagem):
    with pytest.raises(ConfiguracaoInvalida, match=None) as erro:
        carregar(perfis=_perfil(texto))
    assert mensagem in str(erro.value)


def test_perfil_da_edicao_pelo_ano(tmp_path):
    pasta = tmp_path / "config"
    shutil.copytree(configuracao.PASTA_PADRAO, pasta)
    (pasta / "edicoes" / "2026.toml").write_text('[textos]\nprefixo_edicao = "ces"\n', encoding="utf-8")
    assert carregar(ano="2026", pasta=pasta).textos.prefixo_edicao == "ces"
    assert carregar(ano="2025", pasta=pasta).textos.prefixo_edicao == "ceb"
    # o perfil enviado vem por último e vence o da edição
    cfg = carregar(ano="2026", pasta=pasta, perfis=_perfil('[textos]\nprefixo_edicao = "x"'))
    assert cfg.textos.prefixo_edicao == "x" and cfg.origens[1].endswith("2026.toml")


def test_ativa_e_por_contexto_e_por_thread():
    outra = carregar(perfis=_perfil('[textos]\nprefixo_edicao = "zzz"'))
    vistos = {}

    def em_outra_thread():
        vistos["thread"] = configuracao.ativa().textos.prefixo_edicao

    with usar(outra):
        assert configuracao.ativa().textos.prefixo_edicao == "zzz"
        t = threading.Thread(target=em_outra_thread)
        t.start()
        t.join()
    assert vistos["thread"] == "ceb"                       # a outra sessão não enxerga
    assert configuracao.ativa().textos.prefixo_edicao == "ceb"   # e o bloco restaura


def test_para_toml_volta_pelo_tomllib():
    dados = {
        "tabelas": {"escola": {"apelidos": [["a", "b"]], "rotulo": 'Escola "nova"\tç'}},
        "dicionario": {"sinonimos_tipo": {"Inteiro": "Num"}, "padroes_categoria": ["^\\s*(\\d+)\\s*=\\s*(.+)$"],
                       "colunas": {"categoria": {"comeca_com": ["valores possiveis"]}}},
        "acrescentar": {"valores_especiais": {"marcadores_imputacao": ["valor corrigido"]}},
        "casamento": {"conceito": {"limiar": 0.6}},
    }
    texto = para_toml(dados, comentarios={"tabelas.escola": "comentário\nem duas linhas"})
    assert tomllib.loads(texto) == dados
    assert "# comentário\n# em duas linhas\n[tabelas.escola]" in texto


def test_configuracao_padrao_completa_volta_pelo_tomllib():
    bruto = configuracao.padrao().bruto
    assert tomllib.loads(para_toml(bruto)) == bruto


# ---------------------------------------------------------------------------
# O perfil vale no comportamento
# ---------------------------------------------------------------------------

def test_apelido_no_perfil_faz_a_aba_casar():
    from censo_etl.insumos.nomes import identificar_tabela

    assert identificar_tabela("Cadastro_Escolar_Completo") is None
    # "escolar" é ruído: as palavras que sobram são {cadastro, completo}
    with usar(carregar(perfis=_perfil('[acrescentar.tabelas.escola]\napelidos = [["cadastro", "completo"]]'))):
        assert identificar_tabela("Cadastro_Escolar_Completo") == "escola"


def test_padrao_de_categoria_e_sinonimo_de_tipo_no_perfil():
    from censo_etl.leitores.dicionario import _tipo, parse_categoria

    # sem o padrão, a 1ª linha vira nota e a 2ª é continuação dela
    assert parse_categoria("1 = Sim\n0 = Não") == ({}, ["1 = Sim 0 = Não"])
    perfil = ("[acrescentar.dicionario]\npadroes_categoria = ['^\\s*(-?\\d+)\\s*=\\s*(\\S.*)$']\n"
              '[dicionario.sinonimos_tipo]\nInteiro = "Num"\n')
    with usar(carregar(perfis=_perfil(perfil))):
        assert parse_categoria("1 = Sim\n0 = Não") == ({1: "Sim", 0: "Não"}, [])
        assert parse_categoria("1 - Federal") == ({1: "Federal"}, [])     # o padrão antigo continua
        assert _tipo("Inteiro") == "Num"


def test_marcador_novo_no_perfil():
    from censo_etl.enriquecimento.valores_especiais import IMPUTACAO, classificar_codigo_especial

    assert classificar_codigo_especial("valor corrigido pela crítica") is None
    with usar(carregar(perfis=_perfil('[acrescentar.valores_especiais]\nmarcadores_imputacao = ["valor corrigido"]'))):
        assert classificar_codigo_especial("valor corrigido pela crítica") == IMPUTACAO
