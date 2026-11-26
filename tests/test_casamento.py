from censo_etl.dominio.modelos import Variavel
from censo_etl.enriquecimento.casamento import (
    mapear_conceitos_por_variavel,
    mapear_secoes_por_variavel,
    melhor_questao,
    pontuar_conceito,
    rotulo_conceito,
)


def v(nome, descricao):
    return Variavel(1, nome, descricao, "Num", 1)


def test_melhor_questao():
    questoes = ["Nome completo da escola", "Dependência administrativa da escola", "Possui biblioteca"]
    assert melhor_questao("Dependência administrativa", questoes)[0] == "Dependência administrativa da escola"
    assert melhor_questao("Quantidade de computadores", questoes) == ("", 0.0)
    assert melhor_questao("", questoes) == ("", 0.0)


def test_pontuar_conceito_prefixo_igual():
    assert pontuar_conceito("Localização diferenciada - área de assentamento", "LOCALIZAÇÃO DIFERENCIADA") >= 0.85
    assert pontuar_conceito("Quantidade de salas", "MANTENEDORA") == 0.0


def test_rotulo_conceito():
    assert rotulo_conceito("DEPENDÊNCIA ADMINISTRATIVA DA ESCOLA") == "Dependência Administrativa da Escola"
    assert rotulo_conceito(" Já formatado ") == "Já formatado"


def test_mapas():
    secoes = {"escola": {"conceitos": [("DEPENDÊNCIA ADMINISTRATIVA", "Definição", "Importante! x")],
                         "orientacoes": [("DEPENDÊNCIA ADMINISTRATIVA", "Orientação")]}}
    variaveis = {"escola": [v("TP_DEPENDENCIA", "Dependência administrativa")],
                 "matricula": [v("QT_MAT", "Dependência administrativa")]}
    assert mapear_secoes_por_variavel(secoes, variaveis) == {"escola": {"TP_DEPENDENCIA": {
        "var_txt": "Definição", "var_destaque": "Importante! x", "var_qstn_ivuinstr": "Orientação",
        # bastidor da revisão: título que venceu e pontuação (não vão para o JSON)
        "_titulo_definicao": "DEPENDÊNCIA ADMINISTRATIVA", "_pontos_definicao": 1.0,
        "_titulo_orientacao": "DEPENDÊNCIA ADMINISTRATIVA", "_pontos_orientacao": 1.0}}}
    conceito = {"conceito": "DEPENDÊNCIA ADMINISTRATIVA"}
    pontos = {}
    assert mapear_conceitos_por_variavel([conceito], variaveis, pontos) == {
        "escola": {"TP_DEPENDENCIA": conceito}, "matricula": {"QT_MAT": conceito}}
    assert pontos == {"escola": {"TP_DEPENDENCIA": 1.0}, "matricula": {"QT_MAT": 1.0}}
    assert mapear_conceitos_por_variavel([], variaveis) == {}
