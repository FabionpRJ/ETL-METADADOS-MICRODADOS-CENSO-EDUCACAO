"""Tela "Gerar metadados": o fluxo do ETL_1.0 em cinco etapas visíveis.

1. Enviar insumos (ZIP oficial ou arquivos separados; perfil de edição opcional)
2. Conferir o reconhecimento do pacote
3. Escolher tabelas e opções (com o painel de cobertura e a estimativa de tempo)
4. Processar (progresso, cancelar, log)
5. Baixar o resultado

Mudar qualquer arquivo ou opção depois de processar descarta o resultado.
"""
from __future__ import annotations

import logging
import tempfile
import time
import traceback
from pathlib import Path

import streamlit as st

import censo_etl.pipeline as pipeline
from censo_etl.configuracao import ConfiguracaoInvalida
from censo_etl.configuracao import usar as usar_configuracao
from censo_etl.dominio.edicao import (
    detectar_ano_em_cascata,
    prefixo_edicao,
)
from censo_etl.erros import EntradaInvalida
from censo_etl.leitores.dicionario import tabelas_em_ordem
from censo_etl.leitores.material import identificar_material
from censo_etl.leitores.pdf.despacho import tratador_para
from censo_etl.logs import registrar_saida, remover_saida
from censo_etl.servico import (
    NOME_PACOTE,
    ResultadoApp,
    artefatos,
    assinatura,
    avisos_de_lacunas,
    explicar_erro,
    mensagem_sucesso,
    resumo_para_copiar,
    texto_estimativa,
    zip_de,
)
from interface import tema
from interface.componentes import JanelaLog, baixar, mostrar_reconhecimento, painel_cobertura
from interface.estado import MODO_ARQUIVOS, MODO_ZIP, ArquivoEnviado, Sessao, ligar, sessao
from interface.insumos import (
    Entradas,
    abas,
    ano_previsto,
    configuracao_da_sessao,
    diagnostico,
    identificacao_prevista,
    materializar,
    pesquisa_prevista,
    preparar,
    reconhecimento,
)

PAGINA_EXPLORAR = "interface/paginas/explorar.py"
PAGINA_ASSISTENTE = "interface/paginas/assistente.py"
ETAPAS = ("Enviar insumos", "Conferir reconhecimento", "Tabelas e opções", "Processar", "Baixar resultado")

# Fora do logger "censo_etl", que vai para a janela da sessão.
_log = logging.getLogger("app")


class _Indicador:
    """Indicador de etapas no topo, preenchido quando se sabe até onde se chegou."""

    def __init__(self) -> None:
        self.lugar = st.empty()

    def mostrar(self, concluidas: int, atencao: set[int] | None = None) -> None:
        atencao = atencao or set()
        estados = []
        for i, rotulo in enumerate(ETAPAS):
            if i < concluidas:
                estados.append((rotulo, tema.ATENCAO if i in atencao else tema.FEITO))
            else:
                estados.append((rotulo, tema.ATUAL if i == concluidas else tema.PENDENTE))
        with self.lugar.container():
            tema.etapas(estados)


# ---------------------------------------------------------------------------
# 1. Insumos
# ---------------------------------------------------------------------------

def _arquivo_ou_upload(s: Sessao, campo: str, rotulo: str, tipo: str, ajuda: str, *, multiplos: bool = False) -> None:
    """Cartão do arquivo já enviado (com "Trocar") ou o campo de upload."""
    atual = getattr(s, campo)
    if atual:
        lista = atual if isinstance(atual, list) else [atual]
        esquerda, direita = st.columns([5, 1], vertical_alignment="center")
        with esquerda:
            for arquivo in lista:
                tema.cartao_arquivo(arquivo.nome, tema.tamanho_legivel(arquivo.size))
        if direita.button("Trocar", key=f"trocar_{campo}", help=f"Enviar outro arquivo no lugar ({rotulo})."):
            setattr(s, campo, [] if multiplos else None)
            s.versao_upload += 1
            st.rerun()
        return
    upload = st.file_uploader(rotulo, type=tipo, accept_multiple_files=multiplos, help=ajuda,
                              key=f"up_{campo}_{s.versao_upload}")
    if upload:
        setattr(s, campo, [ArquivoEnviado.de_upload(u) for u in upload] if multiplos
                else ArquivoEnviado.de_upload(upload))
        st.rerun()


def _enviar_insumos(s: Sessao) -> None:
    ligar("modo", st.radio, "Forma de envio dos insumos", options=[MODO_ZIP, MODO_ARQUIVOS], horizontal=True,
          help="O ZIP oficial traz tudo junto (os CSVs de microdados são ignorados). O modo por arquivos "
               "permite combinar insumos de origens/anos diferentes — por exemplo, um dicionário novo com "
               "o Caderno e os questionários já em mãos.")
    st.caption(f"Limite de upload por arquivo: **{st.get_option('server.maxUploadSize')} MB**.")
    if s.modo == MODO_ZIP:
        _arquivo_ou_upload(s, "zip", "Arquivo .zip dos microdados", "zip",
                           "Arquivo baixado do site do INEP — a estrutura interna de pastas não importa; os "
                           "insumos são localizados pelos próprios arquivos. Só o dicionário, o Caderno e os "
                           "questionários são extraídos.")
    else:
        st.markdown("**Insumo obrigatório**")
        _arquivo_ou_upload(s, "dicionario", "1. Dicionário de variáveis (.xlsx)", "xlsx",
                           "Planilha com uma aba por tabela (Tabela_de_Escola, Tabela_de_Matrícula, …). Fonte "
                           "dos nomes, tipos, rótulos e categorias das variáveis, e a única entrada obrigatória.")
        st.markdown("**Metadados opcionais**")
        if ligar("usar_caderno", st.checkbox, "Incluir Caderno de Conceitos",
                 help="Preenche `var_concept` (conceitos e definições) e alimenta o glossário e os quadros "
                      "de referência do censo.html. Sem ele o pipeline roda, mas esses campos ficam vazios."):
            _arquivo_ou_upload(s, "caderno", "2. Caderno de Conceitos e Orientações (.pdf)", "pdf",
                               "Fonte dos conceitos (var_concept), definições e quadros de referência.")
        if ligar("usar_questionarios", st.checkbox, "Incluir questionários",
                 help="Preenche `var_qstn_qstnlit` (pergunta literal de cada variável). Sem eles o "
                      "pipeline roda, mas esse campo fica vazio."):
            _arquivo_ou_upload(s, "questionarios", "3. Questionários (.pdf)", "pdf",
                               "PDFs no padrão '<Nome> <ano>.pdf' (Escola, Aluno, Turma, Gestor Escolar, "
                               "Profissional Escolar). Fonte das questões literais (var_qstn_qstnlit).",
                               multiplos=True)
    _perfil(s)


def _perfil(s: Sessao) -> None:
    rotulo = "Perfil de edição (opcional)" + (f" — em uso: {s.perfil.nome}" if s.perfil else "")
    with st.expander(rotulo, expanded=bool(s.perfil)):
        st.caption("Um perfil (.toml) ajusta o reconhecimento a uma edição com estrutura diferente — por "
                   "exemplo, diz que uma aba nova equivale a uma tabela conhecida. O **Assistente de nova "
                   "edição** gera um. O perfil `config/edicoes/<ano>.toml` do repositório já vale sozinho.")
        if s.perfil:
            origem = "gerado pelo Assistente" if s.perfil_origem == "assistente" else "enviado"
            tema.cartao_arquivo(s.perfil.nome, f"{origem} · {tema.tamanho_legivel(s.perfil.size)}")
            if st.button("Remover perfil", key="remover_perfil"):
                s.perfil, s.perfil_origem = None, ""
                st.rerun()
            return
        upload = st.file_uploader("Perfil de edição (.toml)", type="toml", key=f"up_perfil_{s.versao_upload}")
        if upload:
            s.perfil, s.perfil_origem = ArquivoEnviado.de_upload(upload), "upload"
            st.rerun()


# ---------------------------------------------------------------------------
# 3. Tabelas e opções
# ---------------------------------------------------------------------------

def _escolher_tabelas(s: Sessao, entradas: Entradas, cfg) -> list[str]:
    """Multiselect alimentado pelas abas do dicionário."""
    tabelas = tabelas_em_ordem(abas(entradas, cfg))
    opcoes = [d.chave for d in tabelas]
    rotulos = {d.chave: f"{d.rotulo} ({d.fid})" for d in tabelas}
    if not opcoes:
        st.error("Nenhuma aba do arquivo foi reconhecida como tabela do Censo. Confira se o `.xlsx` "
                 "enviado é mesmo o Dicionário de Variáveis do INEP (abas no padrão "
                 "`Tabela_de_Escola`, `Tabela_de_Matrícula`, … ou, na Educação Superior, "
                 "`Tabela_de_IES`, `Tabela_de_Curso`, …).")
        st.stop()
    # Outro dicionário pode trazer outras abas: a seleção guardada é filtrada.
    if s.tabelas is None:
        s.tabelas = list(opcoes)
    if (validas := [t for t in s.tabelas if t in opcoes]) != s.tabelas or "w_tabelas" not in st.session_state:
        s.tabelas = validas
        st.session_state["w_tabelas"] = validas

    def marcar(valor):
        st.session_state["w_tabelas"] = valor

    todas, limpar, _ = st.columns([1, 1, 2])
    todas.button("Selecionar todas", width="stretch", on_click=marcar, args=(list(opcoes),))
    limpar.button("Limpar seleção", width="stretch", on_click=marcar, args=([],))
    s.tabelas = st.multiselect(
        "Tabelas a processar", options=opcoes, key="w_tabelas", label_visibility="collapsed",
        format_func=lambda chave: rotulos.get(chave, chave),
        help="Um JSON de importação por tabela marcada. O dicionário é lido por inteiro de "
             "qualquer forma — o recorte afeta só os JSONs gerados.")
    return s.tabelas


def _saida_completa(s: Sessao, cfg) -> bool:
    """Gravar tudo o que o dicionário traz (D18). Na Educação Superior é sempre;
    no Censo Escolar, ligar faz a saída deixar de ser idêntica à do ETL_1.0."""
    if cfg.dicionario.saida_completa:
        st.checkbox("Saída completa do dicionário", value=True, disabled=True,
                    help="Ligada pela configuração (sempre, no Censo da Educação Superior): tudo o que o "
                         "dicionário traz vai para os metadados.")
        return True
    return ligar("saida_completa", st.checkbox, "Saída completa do dicionário",
                 help="Grava também o que a saída padrão descarta: notas \"Não aplicável\" da Categoria, "
                      "destaques da legenda de cores (variável nova, alteração, descontinuidade), anos "
                      "exatos de coleta, notas de rodapé da aba e textos fora das colunas. Desligada, a "
                      "saída é idêntica à do ETL_1.0.")


def _opcoes(s: Sessao, entradas: Entradas) -> tuple[bool, bool]:
    gerar_html = ligar("gerar_html", st.checkbox,
                       "Gerar censo.html (guia dos microdados)",
                       help="Página autocontida, que funciona sem internet, com o dicionário de variáveis de "
                            "todas as abas e, quando fornecidos, os conceitos e quadros do Caderno de "
                            "Conceitos e os questionários.")
    incluir = ligar("incluir_questionarios", st.checkbox, "Incluir questionários (PDF) no censo.html",
                    disabled=not (gerar_html and entradas.tem_questionarios),
                    help="Adiciona uma parte com as perguntas e campos extraídos dos questionários em PDF."
                    if entradas.tem_questionarios else "Indisponível: nenhum questionário foi fornecido.")
    # Sem questionário não há aba a gerar: travar evita que o painel de
    # cobertura discorde do censo.html produzido.
    return gerar_html, bool(incluir and gerar_html and entradas.tem_questionarios)


def _validar(s: Sessao, tabelas: list[str]) -> None:
    if s.modo == MODO_ARQUIVOS:
        # Opção marcada sem arquivo é ambígua: exige a decisão.
        pendentes = [rotulo for rotulo, pendente in [
            ("Caderno de Conceitos (.pdf)", s.usar_caderno and s.caderno is None),
            ("questionários (.pdf)", s.usar_questionarios and not s.questionarios),
        ] if pendente]
        if pendentes:
            st.info("Aguardando: " + ", ".join(pendentes)
                    + ". Envie o(s) arquivo(s) ou desmarque a opção correspondente.")
            st.stop()
    if not tabelas:
        st.warning("Selecione pelo menos uma tabela.")
        st.stop()


# ---------------------------------------------------------------------------
# 4. Processamento
# ---------------------------------------------------------------------------

def _processar(s: Sessao, entradas: Entradas, tabelas: list[str], gerar_html: bool, incluir: bool,
               completa: bool, assinatura_atual: tuple) -> None:
    inicio = time.monotonic()
    col_barra, col_cancelar = st.columns([4, 1])
    barra = col_barra.progress(0, text="Iniciando...")
    # Qualquer interação interrompe o script no próximo ponto de verificação;
    # como tudo roda em pasta temporária, nada fica gravado.
    col_cancelar.button("Cancelar", help="Interrompe no próximo ponto de verificação. Nada é "
                                         "gravado — o processamento roda em pasta temporária.")
    janela = JanelaLog(st.empty())

    def avancar(fracao: float, texto: str) -> None:
        segundos = int(time.monotonic() - inicio)
        barra.progress(min(int(fracao * 100), 100), text=f"{texto}  ·  {segundos // 60}m{segundos % 60:02d}s")

    registrar_saida(janela)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            avancar(0.02, "Preparando os insumos...")
            dicionario, caderno, pasta_q, extras = materializar(s, entradas, Path(tmp) / "entrada")
            outros = [caderno, *(sorted(pasta_q.glob("*.pdf")) if pasta_q else []), *extras]
            ano = detectar_ano_em_cascata(dicionario, outros)
            # O material escolhe o módulo dos PDFs; nada é perguntado ao usuário.
            identificacao = identificar_material(dicionario, extras)
            cfg = configuracao_da_sessao(s, ano, identificacao.pesquisa)
            with usar_configuracao(cfg):
                prefixo = prefixo_edicao(ano)
            janela.escrever(f"{identificacao.descricao()}\n"
                            f"Dicionário   : {dicionario.name}\n"
                            f"Questionários: {pasta_q.name if pasta_q else 'não fornecidos'}\n"
                            f"Caderno      : {caderno.name if caderno else 'não fornecido'}\n"
                            f"Tabelas      : {', '.join(tabelas)}\n"
                            f"Edição       : {ano or 'não determinada'} "
                            f"(saída como {prefixo}microdados_tabela_*)\n"
                            f"Configuração : {', '.join(Path(o).name for o in cfg.origens)}\n"
                            f"Saída        : {'completa' if completa else 'padrão (ETL_1.0)'}")
            resultado = pipeline.gerar_metadados(
                dicionario, Path(tmp) / "saida", pasta_q, caderno, ano=ano, identificacao=identificacao,
                tabelas_alvo=tabelas, gerar_html=gerar_html, incluir_questionarios=incluir,
                saida_completa=True if completa else None,
                configuracao=cfg, progresso=lambda f, m: avancar(0.05 + 0.9 * f, m))
            with usar_configuracao(cfg):   # o prefixo do aviso é o da pesquisa
                lacunas = avisos_de_lacunas(ano, caderno is not None, pasta_q is not None,
                                            identificacao.pesquisa)
            avancar(0.97, "Empacotando os metadados...")
            arquivos = artefatos(resultado)
            zip_bytes = zip_de(arquivos)
    except Exception as exc:
        detalhe = explicar_erro(exc)
        # Também no log do servidor (o do Community Cloud), não só na janela da sessão.
        _log.exception("Processamento falhou: %s", detalhe)
        janela.escrever(f"ERRO: {detalhe}\n{traceback.format_exc()}")
        st.error(f"**Processamento falhou.**\n\n{detalhe}")
        st.stop()
    finally:
        remover_saida(janela)

    s.resultado = ResultadoApp(
        zip_bytes=zip_bytes, n_json=len(resultado.jsons),
        tem_censo_html=resultado.censo_html is not None,
        duracao=time.monotonic() - inicio,
        avisos=lacunas,
        avisos_processamento=resultado.avisos,
        log="\n".join(janela.linhas),
        artefatos=arquivos, artefatos_originais=dict(arquivos), resultado=resultado,
        configuracao=resultado.configuracao,
    )
    s.assinatura, s.ano, s.tabelas_processadas = assinatura_atual, ano, list(tabelas)
    s.rejeicoes, s.rejeicoes_aplicadas = set(), set()
    avancar(1.0, "Concluído!")
    st.rerun()


# ---------------------------------------------------------------------------
# 5. Resultado
# ---------------------------------------------------------------------------

def mostrar_resultado(s: Sessao) -> None:
    """Etapa 5: mensagens, avisos, log, downloads e resumo do último processamento."""
    r = s.resultado
    if r is None:
        return
    st.success(mensagem_sucesso(r))
    for aviso in r.avisos:
        st.warning(aviso)
    if perfis := [Path(o).name for o in r.configuracao[1:]]:
        st.info("Perfil(is) de edição aplicado(s): " + ", ".join(perfis))
    if s.rejeicoes_aplicadas:
        st.info(f"Revisão aplicada: {len(s.rejeicoes_aplicadas)} casamento(s) rejeitado(s) — o pacote "
                "e o relatório já refletem a revisão.")
    if r.avisos_processamento:
        with st.expander(f"Avisos do processamento ({len(r.avisos_processamento)})", expanded=True):
            st.code("\n".join(r.avisos_processamento), language="text", wrap_lines=True)
    with st.expander("Log do processamento"):
        st.code(r.log, language="text", wrap_lines=True)
    # "ignore": baixar não reexecuta o script (nem relê o zip e o dicionário).
    baixar("Baixar metadados (ZIP)", r.zip_bytes, NOME_PACOTE, primario=True, icone=":material/download:")
    with st.expander("Baixar arquivos avulsos"):
        for nome, dados in r.artefatos.items():
            baixar(Path(nome).name, dados, Path(nome).name, chave=f"avulso_{nome}")
    with st.expander("Copiar resumo do processamento"):
        st.caption("Texto pronto para colar num e-mail ou chamado (botão de copiar no canto da caixa).")
        st.code(resumo_para_copiar(r, s.ano, s.tabelas_processadas), language="text", wrap_lines=True)
    st.page_link(PAGINA_EXPLORAR, label="Explorar e revisar o resultado", icon=":material/search:")
    if st.button("Processar novo arquivo"):
        s.limpar_insumos()
        st.rerun()


# ---------------------------------------------------------------------------

def _entradas_e_configuracao(s: Sessao, indicador: _Indicador) -> tuple[Entradas, object]:
    """Entradas da sessão e a configuração (padrão + edição + perfil); para a tela se faltar algo."""
    try:
        entradas = preparar(s)
    except EntradaInvalida as exc:
        st.error(str(exc))
        indicador.mostrar(0)
        st.stop()
    if entradas is None:
        st.info("Aguardando o dicionário de variáveis (.xlsx).")
        indicador.mostrar(0)
        st.stop()
    try:
        return entradas, configuracao_da_sessao(s, ano_previsto(entradas), pesquisa_prevista(entradas))
    except ConfiguracaoInvalida as exc:
        st.error(explicar_erro(exc))
        indicador.mostrar(0, {0})
        st.stop()


def _mostrar_material(entradas: Entradas) -> bool:
    """O material identificado (só informa); aviso se a identificação falhou. True se avisou."""
    ident = identificacao_prevista(entradas)
    if ident.aviso:
        st.warning(f"**{ident.descricao()}.** {ident.aviso}")
        return True
    st.info(ident.descricao(), icon=":material/fact_check:")
    return False


def _conferir(s: Sessao, entradas: Entradas, cfg) -> bool:
    """Material, reconhecimento do pacote e pendências do assistente. True se algo pede atenção."""
    avisou = _mostrar_material(entradas)
    rec = reconhecimento(s, entradas, cfg)
    if rec:
        mostrar_reconhecimento(rec)
    pendencias = diagnostico(s, entradas, cfg).pendencias
    if pendencias:
        st.info(f"O assistente encontrou **{len(pendencias)} pendência(s)** típicas de uma edição com "
                "estrutura nova (aba sem correspondente, coluna renomeada, notação nova…). Resolva-as no "
                "Assistente, que gera um perfil para este processamento.")
        st.page_link(PAGINA_ASSISTENTE, label="Abrir o Assistente de nova edição", icon=":material/auto_fix_high:")
    return bool(avisou or (rec and rec.alertas) or pendencias)


def tela() -> None:
    """Desenha a página Gerar metadados (as cinco etapas)."""
    s = sessao()
    tema.cabecalho("Gerar metadados",
                   "Gera os JSON de importação do World Bank Metadata Editor, o censo.html navegável e o "
                   "relatório de casamento. O único insumo obrigatório é o dicionário de variáveis — os "
                   "microdados não são lidos.")
    indicador = _Indicador()

    tema.secao(1, "Envie os insumos")
    _enviar_insumos(s)
    entradas, cfg = _entradas_e_configuracao(s, indicador)

    tema.secao(2, "Confira o reconhecimento")
    atencao = {1} if _conferir(s, entradas, cfg) else set()

    tema.secao(3, "Escolha as tabelas e as opções")
    tabelas = _escolher_tabelas(s, entradas, cfg)
    gerar_html, incluir = _opcoes(s, entradas)
    completa = _saida_completa(s, cfg)
    material = tratador_para(cfg.pesquisa)
    painel_cobertura(entradas.tem_caderno, entradas.tem_questionarios,
                     material_tem_caderno=material.tem_caderno, material=material.nome)
    st.caption("⏱ " + texto_estimativa(entradas.tem_caderno, entradas.tem_questionarios))

    # Mudar arquivo ou opção descarta o resultado anterior.
    assinatura_atual = assinatura(s.uploads, (
        s.modo, gerar_html, incluir, completa, s.usar_caderno, s.usar_questionarios, tuple(sorted(tabelas))))
    if s.resultado is not None and assinatura_atual != s.assinatura:
        s.descartar_resultado()

    _validar(s, tabelas)
    ja_processado = s.resultado is not None
    indicador.mostrar(5 if ja_processado else 3, atencao)

    tema.secao(4, "Processe")
    if ja_processado:
        st.caption("Resultado já gerado abaixo — use **Processar novo arquivo** para recomeçar.")
    if st.button("Processar", type="primary", disabled=ja_processado, icon=":material/play_arrow:"):
        indicador.mostrar(3, atencao)
        _processar(s, entradas, tabelas, gerar_html, incluir, completa, assinatura_atual)

    tema.secao(5, "Baixe o resultado")
    if not ja_processado:
        st.caption("O pacote aparece aqui depois de processar.")
    mostrar_resultado(s)
