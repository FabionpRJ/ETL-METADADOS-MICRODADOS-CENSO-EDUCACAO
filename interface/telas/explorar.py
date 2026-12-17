"""Tela "Explorar resultado": qualidade por tabela, variáveis, revisão e prévia.

Depois de processar:
- cartões com quanto cada tabela recebeu de cada fonte;
- tabela de variáveis com busca e filtros ("sem conceito", "pontuação baixa"…);
- detalhe de uma variável: campo do JSON, de onde veio e com que pontuação,
  com a opção de REJEITAR o que um casamento atribuiu;
- aplicar a revisão regera os JSONs e o relatório em memória;
- prévia do censo.html.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from censo_etl.analise.qualidade import json_da_variavel, linhas_variaveis, menor_pontuacao, qualidade
from censo_etl.analise.revisao import (
    CAMPOS,
    CONCEITO,
    DEFINICAO,
    ORIENTACAO,
    QUESTAO,
    Rejeicao,
    de_json,
    para_json,
)
from censo_etl.analise.revisao import regerar as regerar_revisao
from censo_etl.configuracao import usar as usar_configuracao
from censo_etl.servico import NOME_PACOTE, aplicar_revisao, zip_de
from interface import tema
from interface.componentes import baixar
from interface.estado import Sessao, sessao

PAGINA_GERAR = "interface/paginas/gerar.py"
_ROTULO_FILTRO = {
    "sem_conceito": "sem conceito (var_concept)",
    "sem_questao": "sem pergunta literal",
    "sem_definicao": "sem definição do Caderno",
    "com_especial": "com valor especial (88888, 9…)",
    "rejeitadas": "com casamento rejeitado",
}


def _pct(n: int, total: int) -> str:
    return f"{n / total:.0%}".replace(".", ",") if total else "—"


def _cartoes(resultado) -> None:
    for q in qualidade(resultado):
        with st.container(border=True):
            st.markdown(f"**{q.rotulo}** · `{q.fid}` · {q.n_variaveis} variáveis"
                        + (f" · questionário(s): {', '.join(q.questionarios)}" if q.questionarios else
                           " · sem questionário"))
            colunas = st.columns(5)
            colunas[0].metric("Conceito", _pct(q.com_conceito, q.n_variaveis), help="var_concept, do Caderno")
            colunas[1].metric("Pergunta literal", _pct(q.com_questao, q.n_variaveis),
                              help=f"var_qstn_qstnlit; {q.n_questoes} questões extraídas do(s) PDF(s)")
            colunas[2].metric("Definição", _pct(q.com_definicao, q.n_variaveis), help="var_txt do Caderno")
            colunas[3].metric("Orientação", _pct(q.com_orientacao, q.n_variaveis), help="var_qstn_ivuinstr")
            colunas[4].metric("Valores especiais", q.com_especiais,
                              help="Variáveis com códigos que não são categoria (vão para var_invalrng)")


def _filtrar(linhas: list[dict], s: Sessao) -> list[dict]:
    tabelas = sorted({(linha["tabela"], linha["tabela_rotulo"]) for linha in linhas})
    a, b = st.columns([1, 2])
    escolhida = a.selectbox("Tabela", ["(todas)", *[c for c, _ in tabelas]],
                            format_func=lambda c: dict(tabelas).get(c, c))
    busca = b.text_input("Buscar", placeholder="nome ou descrição da variável (ex.: QT_SALAS, internet)")
    filtros = st.pills("Mostrar só variáveis", list(_ROTULO_FILTRO), selection_mode="multi",
                       format_func=_ROTULO_FILTRO.get)
    limite = st.slider("Casamentos com pontuação até", 0.5, 1.0, 1.0, 0.05,
                       help="Mostra só variáveis cuja pior pontuação de casamento está abaixo deste valor. "
                            "Perto de 0,5 é onde mais vale revisar.")
    rejeitadas = {(r.tabela, r.variavel) for r in s.rejeicoes}
    saida = []
    for linha in linhas:
        if escolhida != "(todas)" and linha["tabela"] != escolhida:
            continue
        if busca and busca.lower() not in (linha["variavel"] + " " + linha["descricao"]).lower():
            continue
        if "sem_conceito" in filtros and linha["conceito"]:
            continue
        if "sem_questao" in filtros and linha["questao"]:
            continue
        if "sem_definicao" in filtros and linha["definicao"]:
            continue
        if "com_especial" in filtros and not linha["especiais"]:
            continue
        if "rejeitadas" in filtros and (linha["tabela"], linha["variavel"]) not in rejeitadas:
            continue
        if limite < 1.0 and ((pior := menor_pontuacao(linha)) is None or pior > limite):
            continue
        saida.append(linha)
    return saida


def _pontos(valor) -> str:
    return "" if valor is None else f"{valor:.2f}"


def _tabela_variaveis(linhas: list[dict], s: Sessao) -> dict | None:
    rejeitadas = {(r.tabela, r.variavel) for r in s.rejeicoes}
    st.caption(f"{len(linhas)} variável(is). Clique numa linha para ver o detalhe e revisar.")
    evento = st.dataframe(
        [{"Tabela": linha["tabela_rotulo"], "Variável": linha["variavel"], "Descrição": linha["descricao"],
          "Conceito": linha["conceito"], "pts conceito": _pontos(linha["pontos_conceito"]),
          "Pergunta": linha["questao"], "pts pergunta": _pontos(linha["pontos_questao"]),
          "Definição": "sim" if linha["definicao"] else "",
          "Especiais": linha["especiais"],
          "Revisão": "rejeitado" if (linha["tabela"], linha["variavel"]) in rejeitadas else ""}
         for linha in linhas],
        hide_index=True, width="stretch", height=380, on_select="rerun", selection_mode="single-row",
        key="tabela_variaveis",
        column_config={"Descrição": st.column_config.TextColumn(width="medium"),
                       "Pergunta": st.column_config.TextColumn(width="medium")})
    selecionadas = evento.selection.rows if evento and evento.selection else []
    return linhas[selecionadas[0]] if selecionadas else None


def _detalhe(linha: dict, s: Sessao) -> None:
    resultado = s.resultado.resultado
    st.markdown(f"#### `{linha['variavel']}` — {linha['descricao']}")
    campos = [
        (QUESTAO, "Pergunta literal", "var_qstn_qstnlit", linha["questao"], "questionário",
         linha["pontos_questao"], ""),
        (CONCEITO, "Conceito", "var_concept", linha["conceito"], "Caderno (por conceito)",
         linha["pontos_conceito"], ""),
        (DEFINICAO, "Definição", "var_txt", linha["definicao"], "Caderno (por seção)",
         linha["pontos_definicao"], linha["definicao_titulo"]),
        (ORIENTACAO, "Orientação", "var_qstn_ivuinstr", linha["orientacao"], "Caderno (por seção)",
         linha["pontos_orientacao"], linha["orientacao_titulo"]),
    ]
    for campo, rotulo, chave_json, valor, fonte, pontos, titulo in campos:
        with st.container(border=True):
            esquerda, direita = st.columns([4, 1], vertical_alignment="center")
            with esquerda:
                if valor:
                    origem = f"{fonte} · pontuação {pontos:.2f}" if pontos is not None else fonte
                    if titulo:
                        origem += f" · bloco “{titulo}”"
                    st.markdown(f"**{rotulo}** (`{chave_json}`) — <small>{origem}</small>", unsafe_allow_html=True)
                    st.write(valor if len(valor) < 600 else valor[:600] + "…")
                else:
                    st.markdown(f"**{rotulo}** (`{chave_json}`) — <small>sem casamento</small>",
                                unsafe_allow_html=True)
            if valor:
                rejeicao = Rejeicao(linha["tabela"], linha["variavel"], campo)
                marcado = direita.checkbox("Rejeitar", value=rejeicao in s.rejeicoes,
                                           key=f"rej_{linha['tabela']}_{linha['variavel']}_{campo}",
                                           help=f"Remove o que o casamento atribuiu a {CAMPOS[campo]}.")
                (s.rejeicoes.add if marcado else s.rejeicoes.discard)(rejeicao)
    with st.expander("Ver o objeto da variável no JSON de importação"):
        st.json(json_da_variavel(resultado, linha["tabela"], linha["variavel"]), expanded=False)


def _revisao(s: Sessao) -> None:
    r = s.resultado
    pendente = s.rejeicoes != s.rejeicoes_aplicadas
    st.markdown(f"**{len(s.rejeicoes)} casamento(s) marcado(s) para rejeitar**"
                + (" — ainda não aplicado(s) ao pacote" if pendente else ""))
    a, b, c = st.columns(3)
    if a.button("Aplicar revisão ao pacote", type="primary", disabled=not pendente,
                help="Regera os JSONs, o relatório de casamento e, se houver conceito rejeitado, o censo.html, "
                         "sem os casamentos rejeitados."):
        # Parte sempre dos artefatos originais: desmarcar uma rejeição a desfaz.
        originais = r.artefatos_originais or r.artefatos
        html = next((v for n, v in originais.items() if n.endswith("censo.html")), None)
        r.artefatos = (aplicar_revisao(originais, regerar_revisao(r.resultado, s.rejeicoes, html))
                       if s.rejeicoes else dict(originais))
        r.zip_bytes = zip_de(r.artefatos)
        s.rejeicoes_aplicadas = set(s.rejeicoes)
        st.rerun()
    with b:
        baixar("Baixar arquivo de revisão", para_json(s.rejeicoes, s.ano), "revisao_casamentos.json",
               chave="baixar_revisao")
    with c:
        if s.rejeicoes_aplicadas:
            baixar("Baixar metadados revisados (ZIP)", r.zip_bytes, NOME_PACOTE, chave="baixar_revisado",
                   primario=True)
    enviado = st.file_uploader("Retomar uma revisão salva (.json)", type="json", key="up_revisao")
    if enviado is not None:
        try:
            s.rejeicoes = de_json(enviado.getvalue())
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success(f"{len(s.rejeicoes)} rejeição(ões) carregada(s). Clique em **Aplicar revisão ao pacote**.")


def _previa_html(s: Sessao) -> None:
    nome = next((n for n in s.resultado.artefatos if n.endswith("censo.html")), None)
    if nome is None:
        st.caption("O censo.html não foi gerado neste processamento.")
        return
    st.caption(f"{Path(nome).name} — a mesma página que vai no pacote, navegável aqui.")
    components.html(s.resultado.artefatos[nome].decode("utf-8"), height=720, scrolling=True)


def tela() -> None:
    """Desenha a página Explorar resultado."""
    s = sessao()
    tema.cabecalho("Explorar resultado",
                   "Confira o que cada fonte acrescentou a cada variável e revise os casamentos por "
                   "similaridade antes de publicar.")
    if s.resultado is None or s.resultado.resultado is None:
        st.info("Nenhum processamento nesta sessão ainda. Gere os metadados primeiro.")
        st.page_link(PAGINA_GERAR, label="Ir para Gerar metadados", icon=":material/play_circle:")
        return
    resultado = s.resultado.resultado
    # Nomes de saída e textos regerados seguem a configuração do processamento
    # (a da Educação Superior tem outro prefixo e outro registro de tabelas).
    with usar_configuracao(resultado.configuracao_usada):
        _abas(s, resultado)


def _abas(s, resultado) -> None:
    aba_qualidade, aba_variaveis, aba_html = st.tabs(["Qualidade por tabela", "Variáveis e revisão", "censo.html"])
    with aba_qualidade:
        st.caption(f"Edição {s.ano or 'não determinada'} · {s.resultado.n_json} JSON(s). Percentuais sobre "
                   "o total de variáveis de cada tabela.")
        _cartoes(resultado)
    with aba_variaveis:
        linhas = _filtrar(linhas_variaveis(resultado), s)
        if (linha := _tabela_variaveis(linhas, s)) is not None:
            _detalhe(linha, s)
        st.divider()
        _revisao(s)
    with aba_html:
        _previa_html(s)
