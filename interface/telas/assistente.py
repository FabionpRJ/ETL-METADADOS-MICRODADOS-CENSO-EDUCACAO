"""Tela "Assistente de nova edição": pendências do pacote → perfil TOML.

O diagnóstico usa a configuração padrão + `config/edicoes/<ano>.toml`, SEM o
perfil que estiver em uso na sessão: o perfil gerado aqui substitui aquele.
O resultado pode ser usado direto no processamento ou baixado para virar
`config/edicoes/<ano>.toml` no repositório.
"""
from __future__ import annotations

import streamlit as st

from censo_etl import configuracao
from censo_etl.analise.assistente import gerar_perfil
from censo_etl.erros import EntradaInvalida
from censo_etl.servico import explicar_erro
from interface import tema
from interface.componentes import baixar
from interface.estado import MODO_ZIP, ArquivoEnviado, sessao
from interface.insumos import ano_previsto, diagnostico, identificacao_prevista, memo, preparar

PAGINA_GERAR = "interface/paginas/gerar.py"
_ICONE = {"tabela_nova": "🗂️", "questionario": "📝", "caderno": "📘", "coluna": "↔️", "categoria": "🔢",
          "tipo": "🔤", "sentinela": "⚠️"}


def _sem_insumos() -> None:
    s = sessao()
    st.info("Envie o pacote da edição nova (o ZIP do INEP). Ele também fica disponível em **Gerar metadados**.")
    upload = st.file_uploader("Arquivo .zip dos microdados", type="zip", key=f"up_assistente_{s.versao_upload}")
    if upload:
        s.modo, s.zip = MODO_ZIP, ArquivoEnviado.de_upload(upload)
        st.session_state.pop("w_modo", None)
        st.rerun()
    st.caption("No modo de arquivos separados, envie o dicionário em **Gerar metadados** e volte aqui.")


def tela() -> None:
    """Desenha a página Assistente de nova edição."""
    s = sessao()
    tema.cabecalho("Assistente de nova edição",
                   "Quando o INEP muda a estrutura do pacote, diga aqui o que cada novidade é. O assistente "
                   "gera um perfil de edição que ajusta o ETL sem mexer no código.")
    try:
        entradas = preparar(s)
    except EntradaInvalida as exc:
        st.error(str(exc))
        return
    if entradas is None:
        _sem_insumos()
        return
    ano = ano_previsto(entradas)
    identificacao = identificacao_prevista(entradas)
    pesquisa = identificacao.pesquisa
    try:
        base = memo(f"cfg:{pesquisa}:{ano}:-", lambda: configuracao.carregar(ano=ano, pesquisa=pesquisa))
    except configuracao.ConfiguracaoInvalida as exc:
        st.error(explicar_erro(exc))
        return
    diag = diagnostico(s, entradas, base)
    origem = s.zip.nome if s.zip else entradas.nome_dicionario
    st.caption(f"Pacote: **{origem}** · edição {diag.ano or 'não determinada'} · {identificacao.descricao()}"
               + (f" · já considera config/edicoes/{ano}.toml" if configuracao.perfil_da_edicao(ano) else ""))
    if identificacao.aviso:
        st.warning(identificacao.aviso)
    st.caption("Os PDFs de cada censo são lidos pelo módulo próprio dele, escolhido sozinho pelo material "
               "identificado; o perfil gerado aqui ajusta nomes, tabelas e marcadores, não o módulo.")
    if s.perfil and s.perfil_origem != "assistente":
        st.warning(f"O perfil **{s.perfil.nome}**, enviado em Gerar metadados, não entra neste diagnóstico; "
                   "usar o perfil gerado aqui vai substituí-lo.")

    for aviso in diag.avisos:
        st.warning(aviso)
    if not diag.pendencias:
        st.success("Nada a resolver: a configuração atual reconhece tudo o que este pacote traz.")
        st.page_link(PAGINA_GERAR, label="Voltar para Gerar metadados", icon=":material/play_circle:")
        return

    escolhas = _escolher(diag)
    _perfil_gerado(s, diag, escolhas)


def _escolher(diag) -> dict[str, str]:
    """Uma caixa por pendência, com a sugestão já marcada; devolve as escolhas."""
    st.markdown(f"**{len(diag.pendencias)} pendência(s).** A opção já marcada é a sugestão: conservadora "
                "quando a escolha é de conteúdo (ligar um questionário a outra tabela, chamar um código de "
                "imputação), prática quando é só formato.")
    escolhas = {}
    for i, p in enumerate(diag.pendencias, start=1):
        with st.container(border=True):
            st.markdown(f"{_ICONE.get(p.tipo, '•')} **{i}. {p.titulo}**")
            st.caption(p.detalhe)
            ids = [o.id for o in p.opcoes]
            rotulos = {o.id: o.rotulo for o in p.opcoes}
            escolhas[p.id] = st.radio("Decisão", ids, index=ids.index(p.sugestao), format_func=rotulos.get,
                                      key=f"assist_{p.id}", label_visibility="collapsed")
    return escolhas


def _perfil_gerado(s, diag, escolhas: dict[str, str]) -> None:
    """O TOML das escolhas, para usar já no processamento ou baixar."""
    try:
        texto = gerar_perfil(diag, escolhas)
    except configuracao.ConfiguracaoInvalida as exc:   # não deveria acontecer: o assistente monta o perfil
        st.error(f"O perfil gerado não carregou: {exc}")
        return
    nome = f"perfil_edicao_{diag.ano or 'sem_ano'}.toml"
    tema.secao("→", "Perfil gerado")
    with st.expander("Ver o perfil (TOML)", expanded=False):
        st.code(texto, language="toml")
    esquerda, direita = st.columns(2)
    if esquerda.button("Usar este perfil no processamento", type="primary", icon=":material/check:"):
        s.perfil, s.perfil_origem = ArquivoEnviado(nome, texto.encode("utf-8")), "assistente"
        s.descartar_resultado()
        st.toast("Perfil em uso. Volte para Gerar metadados para processar.")
        st.rerun()
    with direita:
        baixar("Baixar o perfil (.toml)", texto.encode("utf-8"), nome, chave="baixar_perfil")
    if s.perfil and s.perfil_origem == "assistente":
        st.success(f"Perfil **{s.perfil.nome}** em uso no processamento.")
        st.page_link(PAGINA_GERAR, label="Ir para Gerar metadados", icon=":material/play_circle:")
    st.caption(f"Para valer sempre nesta edição, salve o arquivo como `config/edicoes/{diag.ano or '<ano>'}.toml` "
               "no repositório (ver docs/nova_edicao.md).")
