"""Orquestração do serviço: insumos → JSONs + censo.html + relatório de casamento.

    resultado = gerar_metadados(dicionario, pasta_saida, pasta_questionarios,
                                caminho_caderno, ano="2025")

Só o dicionário é obrigatório. O dicionário é sempre lido inteiro: o recorte
(`tabelas_alvo`) vale só para os JSONs e o relatório; o censo.html recebe tudo
o que foi fornecido. O progresso vai para o logger `censo_etl` e, se dado,
para o callback `progresso(fração, mensagem)`; os avisos também são
devolvidos em `ResultadoExecucao.avisos`.

A pesquisa — Censo Escolar ou da Educação Superior — é identificada pelo
conteúdo e pelo nome do dicionário quando nem `pesquisa` nem `identificacao`
vêm (`leitores.material`), e decide o módulo que lê os PDFs
(`leitores.pdf.despacho`). A configuração é
recarregada para ela se for preciso (`configuracao.para_pesquisa`: o registro
de tabelas e os textos da Educação Superior vêm de config/pesquisas/). A
saída completa (D18) segue `dicionario.saida_completa` da configuração, salvo
se `saida_completa` vier.

O que este módulo NÃO faz: detectar o ano (quem chama aplica
`edicao.detectar_ano_em_cascata` e passa `ano`), escolher os perfis (quem
chama passa `configuracao`, senão vale a ativa) nem empacotar o zip
(`servico.empacotar`).
"""
from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from censo_etl import cache, configuracao
from censo_etl.configuracao import Configuracao
from censo_etl.dominio.edicao import (
    EDUCACAO_SUPERIOR,
    PESQUISAS,
    nome_censo_html,
    prefixo_edicao,
)
from censo_etl.dominio.modelos import TabelaDicionario
from censo_etl.dominio.tabelas import rotulo
from censo_etl.enriquecimento.casamento import (
    mapear_conceitos_por_variavel,
    mapear_secoes_por_variavel,
    melhor_questao,
    rotulo_conceito,
)
from censo_etl.enriquecimento.valores_especiais import IMPUTACAO, parece_sentinela, separar_codigos_especiais
from censo_etl.erros import EntradaInvalida, ProcessamentoCancelado
from censo_etl.insumos.pacote import localizar_questionarios
from censo_etl.leitores.dicionario import ler_dicionario
from censo_etl.leitores.material import Identificacao, identificar_material
from censo_etl.leitores.pdf.comum.leitor import LeitorQuestionarios
from censo_etl.leitores.pdf.contrato import FontesCaderno, TratadorMaterial
from censo_etl.leitores.pdf.despacho import tratador_para
from censo_etl.saidas.censo_html import (
    gerar_censo_html,
    montar_dicionario,
    montar_ligacoes,
    montar_questionario,
)
from censo_etl.saidas.metadata_editor import EnriquecimentoVariavel, gravar_json
from censo_etl.saidas.relatorio import LinhaRelatorio, gravar_relatorio

log = logging.getLogger(__name__)

Progresso = Callable[[float, str], None]
Cancelar = Callable[[], bool]

# Fração do progresso ao fim de cada etapa (o Caderno é, de longe, a mais lenta).
_FRACAO_DICIONARIO, _FRACAO_CADERNO, _FRACAO_HTML, _FRACAO_TABELAS = 0.05, 0.75, 0.80, 0.98


@dataclass
class ResultadoTabela:
    """Resumo e dados em memória de uma tabela processada."""
    chave: str
    rotulo: str
    json: Path
    n_variaveis: int
    n_questoes: int
    n_com_questao: int
    n_com_caderno: int
    n_com_conceito: int
    n_imputacao: int
    n_nao_resposta: int
    # Para a exploração e a revisão na interface (não vão para disco).
    tabela: TabelaDicionario | None = field(default=None, repr=False)
    enriquecimento: dict[str, EnriquecimentoVariavel] = field(default_factory=dict, repr=False)
    pontos_questao: dict[str, float] = field(default_factory=dict, repr=False)
    pontos_conceito: dict[str, float] = field(default_factory=dict, repr=False)
    questionarios: list[str] = field(default_factory=list)   # nomes dos PDFs usados


@dataclass
class ResultadoExecucao:
    """O que `gerar_metadados` devolve: caminhos gravados, tabelas e avisos."""
    ano: str | None
    pesquisa: str = "escolar"                 # edicao.ESCOLAR ou edicao.EDUCACAO_SUPERIOR
    identificacao: Identificacao | None = None   # como a pesquisa foi identificada
    saida_completa: bool = False              # D18: tudo o que o dicionário traz foi gravado
    jsons: list[Path] = field(default_factory=list)
    censo_html: Path | None = None
    relatorio: Path | None = None
    tabelas: list[ResultadoTabela] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    configuracao: tuple[str, ...] = ()        # arquivos de configuração aplicados
    # A configuração usada (com a pesquisa): regerar em memória depois de uma
    # revisão precisa dela, ou os nomes e textos sairiam os da configuração ativa.
    configuracao_usada: Configuracao | None = field(default=None, repr=False)


def gerar_metadados(
    caminho_dicionario: Path,
    pasta_saida: Path,
    pasta_questionarios: Path | None = None,
    caminho_caderno: Path | None = None,
    *,
    ano: str | None = None,
    pesquisa: str | None = None,
    identificacao: Identificacao | None = None,
    tabelas_alvo: list[str] | None = None,
    gerar_html: bool = True,
    incluir_questionarios: bool = True,
    saida_completa: bool | None = None,
    configuracao: Configuracao | None = None,
    progresso: Progresso | None = None,
    cancelar: Cancelar | None = None,
) -> ResultadoExecucao:
    """Gera os metadados. `ano` já detectado pelo chamador (None = saída sem ano).

    `pesquisa` (`edicao.PESQUISAS`) força o material; `identificacao`, se quem
    chama já identificou (`leitores.material.identificar_material`), é usada
    como veio; sem as duas, o material é identificado aqui. A pesquisa decide
    o registro de tabelas, os textos, var_universe e o módulo dos PDFs.

    `saida_completa` (None = `dicionario.saida_completa` da configuração, que
    o perfil da Educação Superior liga) grava tudo o que o dicionário traz (D18).

    `configuracao` (padrão: a ativa), ajustada à pesquisa, vale durante toda a
    execução. `cancelar()` é consultado entre as etapas; se devolver True,
    levanta `ProcessamentoCancelado`.
    """
    etapas = _Etapas(progresso, cancelar)
    ident = _identificar(configuracao, caminho_dicionario, pesquisa, identificacao)
    cfg = _configuracao_da_pesquisa(configuracao, ident.pesquisa)
    with configuracao_ativa(cfg), _coletar_avisos() as avisos:
        _registrar_material(ident)
        completa = cfg.dicionario.saida_completa if saida_completa is None else saida_completa
        resultado = _executar(caminho_dicionario, pasta_saida, pasta_questionarios,
                              caminho_caderno, ano, cfg.pesquisa, completa, tabelas_alvo, gerar_html,
                              incluir_questionarios, cfg, etapas)
    resultado.avisos = avisos
    resultado.identificacao = ident
    resultado.configuracao = cfg.origens
    resultado.configuracao_usada = cfg
    etapas.avancar(1.0, "Concluído")
    return resultado


def configuracao_ativa(cfg: Configuracao | None):
    """Contexto que ativa `cfg` (ou não muda nada, se None)."""
    return configuracao.usar(cfg)


def _identificar(cfg: Configuracao | None, caminho_dicionario: Path, pesquisa: str | None,
                 identificacao: Identificacao | None) -> Identificacao:
    """A identificação dada, a forçada por `pesquisa` ou a deduzida do dicionário."""
    if identificacao is not None:
        if pesquisa is not None and pesquisa != identificacao.pesquisa:
            raise EntradaInvalida(f"pesquisa={pesquisa!r} contradiz a identificação dada "
                                  f"({identificacao.pesquisa!r}).")
        return identificacao
    if pesquisa is not None and pesquisa not in PESQUISAS:
        raise EntradaInvalida(f"Pesquisa desconhecida: {pesquisa!r} (use {', '.join(PESQUISAS)}).")
    with configuracao.usar(cfg or configuracao.ativa()):
        return identificar_material(caminho_dicionario, forcada=pesquisa)


def _configuracao_da_pesquisa(cfg: Configuracao | None, pesquisa: str) -> Configuracao:
    """`cfg` (ou a ativa) recarregada para a pesquisa."""
    return configuracao.para_pesquisa(cfg or configuracao.ativa(), pesquisa)


def _registrar_material(ident: Identificacao) -> None:
    log.info(ident.descricao())
    if ident.aviso:
        log.warning(ident.aviso)


class _Etapas:
    """Progresso e cancelamento: o pipeline só diz onde está."""

    def __init__(self, progresso: Progresso | None, cancelar: Cancelar | None) -> None:
        self.progresso, self.cancelar = progresso, cancelar

    def avancar(self, fracao: float, mensagem: str) -> None:
        if self.cancelar and self.cancelar():
            raise ProcessamentoCancelado("Processamento cancelado pelo usuário.")
        if self.progresso:
            self.progresso(fracao, mensagem)


def _executar(
    caminho_dicionario: Path,
    pasta_saida: Path,
    pasta_questionarios: Path | None,
    caminho_caderno: Path | None,
    ano: str | None,
    pesquisa: str,
    saida_completa: bool,
    tabelas_alvo: list[str] | None,
    gerar_html: bool,
    incluir_questionarios: bool,
    cfg: Configuracao,
    etapas: _Etapas,
) -> ResultadoExecucao:
    if not caminho_dicionario.exists():
        raise EntradaInvalida(f'Arquivo não encontrado: "{caminho_dicionario}"')
    etapas.avancar(0.0, "Lendo o dicionário de variáveis")
    _registrar_inicio(caminho_dicionario, ano)
    todas, alvo = _ler_e_recortar(caminho_dicionario, tabelas_alvo)
    for tabela in todas.values():
        tabela.pesquisa = pesquisa
        tabela.saida_completa = saida_completa
    if pesquisa == EDUCACAO_SUPERIOR:
        log.info("  Pesquisa: Censo da Educação Superior (var_universe: instituições de educação superior).")
    if saida_completa:
        log.info("  Saída completa: tudo o que o dicionário traz vai para os metadados (notas da "
                 "Categoria, destaques da legenda, anos exatos, rodapé da aba).")
    pasta_saida.mkdir(parents=True, exist_ok=True)
    resultado = ResultadoExecucao(ano=ano, pesquisa=pesquisa, saida_completa=saida_completa)

    etapas.avancar(_FRACAO_DICIONARIO, "Lendo o Caderno de Conceitos")
    tratador = tratador_para(pesquisa)   # o módulo de PDF do material
    leitor = LeitorQuestionarios(tratador.extrair_questionario)
    pdfs_por_tabela = _localizar_questionarios(pasta_questionarios, todas, alvo)
    caderno = (_ler_caderno(caminho_caderno, pasta_saida, todas, cfg, tratador) if tratador.tem_caderno
               else _sem_caderno(caminho_caderno, tratador))

    etapas.avancar(_FRACAO_CADERNO, "Lendo os questionários e gerando o censo.html")
    # Os conceitos casam antes do censo.html, que mostra o conceito de cada variável.
    conceitos, pontos_conceito = _casar_conceitos(todas, caderno) if tratador.tem_caderno else ({}, {})
    resultado.censo_html = _censo_html(pasta_saida, ano, todas, caderno, pdfs_por_tabela, leitor,
                                       gerar_html, incluir_questionarios, pesquisa, tratador.tem_caderno,
                                       conceitos)

    linhas_relatorio: list[LinhaRelatorio] = []
    for i, (chave, tabela) in enumerate(alvo.items()):
        etapas.avancar(_FRACAO_HTML + (_FRACAO_TABELAS - _FRACAO_HTML) * i / len(alvo),
                       f"Gerando o JSON de {tabela.rotulo or rotulo(chave)}")
        pdfs = pdfs_por_tabela.get(chave, [])
        resumo, linhas = _processar_tabela(
            tabela, pasta_saida, ano, [p["texto"] for pdf in pdfs for p in leitor.perguntas(pdf)],
            caderno.secoes_por_variavel.get(chave, {}), conceitos.get(chave, {}), tratador.tem_caderno)
        resumo.pontos_conceito = pontos_conceito.get(chave, {})
        resumo.questionarios = [pdf.name for pdf in pdfs]
        resultado.tabelas.append(resumo)
        resultado.jsons.append(resumo.json)
        linhas_relatorio.extend(linhas)

    etapas.avancar(_FRACAO_TABELAS, "Gravando o relatório de casamento")
    resultado.relatorio = gravar_relatorio(linhas_relatorio, pasta_saida, ano)
    if resultado.relatorio:
        log.info("  Relatório de casamento: %s (%d linhas) — revise antes de publicar.",
                 resultado.relatorio.name, len(linhas_relatorio))
    log.info('JSONs gravados em: "%s"', pasta_saida.resolve())
    return resultado


def _registrar_inicio(caminho_dicionario: Path, ano: str | None) -> None:
    log.info('Lendo dicionário: "%s"', caminho_dicionario)
    if ano:
        log.info("  Edição: %s — saída como %smicrodados_tabela_*", ano, prefixo_edicao(ano))
    else:
        log.warning("Ano da edição não determinado; a saída sai sem ano (%smicrodados_tabela_*).",
                    prefixo_edicao(None))


def _censo_html(pasta_saida: Path, ano: str | None, todas: dict, caderno: FontesCaderno,
                pdfs_por_tabela: dict[str, list[Path]], leitor: LeitorQuestionarios,
                gerar_html: bool, incluir_questionarios: bool, pesquisa: str,
                tem_caderno: bool, conceitos: dict[str, dict[str, dict]]) -> Path | None:
    """Questionários estruturados (lidos mesmo sem HTML: aquecem o leitor) e o censo.html."""
    ids_por_pdf: dict[str, str] = {}
    questionarios_html = (_questionarios_html(pdfs_por_tabela, leitor, ids_por_pdf)
                          if incluir_questionarios else [])
    if not incluir_questionarios:
        log.info("  Questionários (PDF) não serão incluídos no censo.html.")
    if not gerar_html:
        log.info("  Geração de censo.html desativada pelo usuário.")
        return None
    ligacoes = montar_ligacoes(
        {chave: [ids_por_pdf[p.name] for p in pdfs if p.name in ids_por_pdf]
         for chave, pdfs in pdfs_por_tabela.items()}, conceitos)
    return _gravar_censo_html(pasta_saida / nome_censo_html(ano), caderno, questionarios_html,
                              montar_dicionario(todas), pesquisa, ano, tem_caderno, ligacoes)


def _casar_conceitos(todas: dict, caderno: FontesCaderno) -> tuple[dict, dict[str, dict[str, float]]]:
    """`var_concept` de todas as tabelas do dicionário, e a pontuação de cada casamento."""
    pontos: dict[str, dict[str, float]] = {}
    conceitos = mapear_conceitos_por_variavel(
        caderno.conceitos, {chave: t.variaveis for chave, t in todas.items()}, pontos)
    if caderno.conceitos:
        log.info("  Conceitos casados a %d variável(is) em %d tabela(s) (var_concept).",
                 sum(len(m) for m in conceitos.values()), len(conceitos))
    return conceitos, pontos


# ---------------------------------------------------------------------------
# Etapas
# ---------------------------------------------------------------------------

def _ler_e_recortar(
    caminho: Path, tabelas_alvo: list[str] | None
) -> tuple[dict[str, TabelaDicionario], dict[str, TabelaDicionario]]:
    todas = ler_dicionario(caminho)
    if not todas:
        raise EntradaInvalida("Nenhuma aba reconhecida no dicionário.")
    pedidas = list(tabelas_alvo) if tabelas_alvo else list(todas)
    alvo = {chave: t for chave, t in todas.items() if chave in pedidas}
    if faltantes := [t for t in pedidas if t not in todas]:
        log.warning("Sem aba no dicionário para: %s", ", ".join(faltantes))
    if not alvo:
        raise EntradaInvalida("Nenhuma aba do dicionário correspondeu às tabelas solicitadas.")
    log.info("  Abas lidas: %s", ", ".join(todas))
    log.info("  JSONs a gerar: %s", ", ".join(alvo))
    return todas, alvo


def _localizar_questionarios(pasta: Path | None, todas: dict, alvo: dict) -> dict[str, list[Path]]:
    """PDFs de cada tabela do dicionário (os de fora do recorte vão para o censo.html)."""
    if pasta is None or not pasta.is_dir():
        log.warning("Pasta de questionários não informada; var_qstn_qstnlit ficará vazio.")
        return {}
    log.info('Questionários: "%s"', pasta.resolve())
    pdfs = {}
    for chave in todas:
        if achados := localizar_questionarios(pasta, chave):
            pdfs[chave] = achados
        elif chave in alvo:
            log.warning("Questionário PDF não encontrado para %s.", chave)
    return pdfs


def _impressao_casamento(cfg: Configuracao) -> str:
    """O que da configuração muda o mapa por seção do Caderno; vazio se for o padrão."""
    secoes = ("tabelas", "casamento")
    return "" if configuracao.e_padrao(cfg, *secoes) else cfg.impressao(*secoes)


def _ler_caderno(caminho: Path | None, pasta_saida: Path, todas: dict, cfg: Configuracao,
                 tratador: TratadorMaterial) -> FontesCaderno:
    """As duas leituras do Caderno (pelo módulo do material), cada uma com seu cache versionado."""
    variaveis = {chave: t.variaveis for chave, t in todas.items()}
    nomes = {chave: [v.nome for v in vs] for chave, vs in variaveis.items()}

    log.info("Metadados do Caderno de Conceitos:")
    caminho_cache = pasta_saida / cache.CACHE_SECOES
    impressao = cache.impressao_digital(caminho, nomes, _impressao_casamento(cfg))
    secoes = cache.ler(caminho_cache, impressao)
    if secoes is not None:
        log.info("  Metadados do Caderno já estruturados: %s (leitura do PDF dispensada)", caminho_cache.name)
    elif caminho and caminho.is_file():
        log.info("  Extraindo conceitos do Caderno: %s ...", caminho.name)
        try:
            secoes = mapear_secoes_por_variavel(tratador.extrair_secoes(caminho), variaveis)
        except Exception as exc:
            log.error("Não foi possível ler o Caderno: %s", exc)
        else:
            log.info("  Conceitos alinhados a %d variável(is) em %d tabela(s).",
                     sum(len(m) for m in secoes.values()), len(secoes))
            cache.gravar(caminho_cache, impressao, secoes)
    if not secoes:
        log.warning("Nenhum metadado do Caderno disponível; "
                    "var_txt/var_qstn_ivuinstr do Caderno ficarão vazios.")

    conceitos: list[dict] = []
    quadros: list[dict] = []
    if caminho and caminho.is_file():
        caminho_cache = pasta_saida / cache.CACHE_CONCEITOS
        impressao = cache.impressao_digital(caminho)   # depende só do PDF
        try:
            dados = cache.ler(caminho_cache, impressao)
            if dados is not None:
                log.info("  Conceitos já estruturados: %s (leitura do PDF dispensada)", caminho_cache.name)
            else:
                dados = {"conceitos": tratador.extrair_conceitos(caminho), "quadros": tratador.extrair_quadros(caminho)}
                cache.gravar(caminho_cache, impressao, dados)
            conceitos, quadros = dados["conceitos"], dados["quadros"]
        except Exception as exc:
            log.warning("Não foi possível extrair conceitos/quadros do Caderno: %s", exc)
    return FontesCaderno(secoes or {}, conceitos, quadros)


def _sem_caderno(caminho: Path | None, tratador: TratadorMaterial) -> FontesCaderno:
    """Material sem Caderno de Conceitos: nada a ler, e a falta não é lacuna."""
    log.info("Caderno de Conceitos: o %s não publica um; var_concept, var_txt e var_qstn_ivuinstr "
             "não se aplicam.", tratador.nome)
    if caminho:
        log.info("  %s ignorado: não é material do %s.", caminho.name, tratador.nome)
    return FontesCaderno({}, [], [])


def _questionarios_html(pdfs_por_tabela: dict[str, list[Path]], leitor: LeitorQuestionarios,
                        ids_por_pdf: dict[str, str] | None = None) -> list[dict]:
    """Um bloco por PDF (o de Turma serve duas tabelas e aparece uma vez).

    `ids_por_pdf`, se dado, recebe `{nome do PDF: id do bloco}`."""
    blocos, vistos = [], set()
    for chave, pdfs in pdfs_por_tabela.items():
        for i, pdf in enumerate(pdfs):
            if pdf.name in vistos:
                continue
            vistos.add(pdf.name)
            if perguntas := leitor.perguntas(pdf):
                blocos.append(montar_questionario(chave if i == 0 else f"{chave}_{i + 1}", pdf, perguntas))
                if ids_por_pdf is not None:
                    ids_por_pdf[pdf.name] = blocos[-1]["id"]
    if blocos:
        log.info("  Questionários estruturados: %d pergunta(s) em %d questionário(s).",
                 sum(len(b["perguntas"]) for b in blocos), len(blocos))
    return blocos


def _gravar_censo_html(destino: Path, caderno: FontesCaderno,
                       questionarios: list[dict], dicionario: list[dict], pesquisa: str,
                       ano: str | None, tem_caderno: bool, ligacoes: dict) -> Path | None:
    if not (caderno.conceitos or caderno.quadros or questionarios or dicionario):
        log.warning("Nenhuma fonte disponível; censo.html não será gerado.")
        return None
    log.info("Gerando censo.html (dicionário + Caderno de Conceitos + questionários)...")
    try:
        caminho = gerar_censo_html(destino, caderno.conceitos, caderno.quadros, questionarios, dicionario,
                                   pesquisa=pesquisa, ano=ano, tem_caderno=tem_caderno, ligacoes=ligacoes)
    except Exception as exc:
        log.warning("Não foi possível gerar censo.html: %s", exc)
        return None
    log.info("  OK: %s (%d conceitos, %d quadros, %d questionário(s), %d variáveis em %d tabela(s))",
             caminho.name, len(caderno.conceitos), len(caderno.quadros), len(questionarios),
             sum(len(t["variaveis"]) for t in dicionario), len(dicionario))
    return caminho


def enriquecer(
    tabela: TabelaDicionario, questoes: list[str], caderno: dict[str, dict], conceitos: dict[str, dict]
) -> tuple[dict[str, EnriquecimentoVariavel], dict[str, float]]:
    """Enriquecimento de cada variável e a pontuação da questão casada.

    O casamento com as questões (caro: variáveis × questões) é resolvido uma
    vez e reaproveitado no JSON, no log e no relatório."""
    casamento = {v.nome: melhor_questao(v.descricao, questoes) for v in tabela.variaveis}
    enriquecimento = {
        v.nome: EnriquecimentoVariavel(casamento[v.nome][0], caderno.get(v.nome), conceitos.get(v.nome))
        for v in tabela.variaveis
    }
    return enriquecimento, {nome: pontos for nome, (q, pontos) in casamento.items() if q}


def linhas_do_relatorio(
    tabela: TabelaDicionario, enriquecimento: dict[str, EnriquecimentoVariavel],
    pontos_questao: dict[str, float], revisao: dict[str, str] | None = None,
) -> list[LinhaRelatorio]:
    """Uma linha por variável. `revisao` ({variável: resumo}) preenche a coluna
    de revisão manual, que só existe quando houve revisão."""
    linhas = []
    for v in tabela.variaveis:
        _, especiais = separar_codigos_especiais(v.rotulos_valor)
        extra = enriquecimento.get(v.nome) or EnriquecimentoVariavel()
        linha = LinhaRelatorio(
            tabela=tabela.chave,
            variavel=v.nome,
            descricao=v.descricao,
            conceito=rotulo_conceito((extra.conceito or {}).get("conceito", "")),
            tem_var_txt="sim" if (extra.caderno or {}).get("var_txt") else "",
            questao=extra.questao,
            score_questao=f"{pontos_questao[v.nome]:.3f}" if extra.questao else "",
            valores_especiais=" ".join(f"{c}={tipo}" for c, (tipo, _) in sorted(especiais.items())),
        )
        if revisao is not None:
            linha.revisao = revisao.get(v.nome, "")
        linhas.append(linha)
    return linhas


def _processar_tabela(
    tabela: TabelaDicionario,
    pasta_saida: Path,
    ano: str | None,
    questoes: list[str],
    caderno: dict[str, dict],
    conceitos: dict[str, dict],
    tem_caderno: bool = True,
) -> tuple[ResultadoTabela, list[LinhaRelatorio]]:
    """JSON da tabela, linhas do relatório e avisos (sem os do Caderno, se o
    material não tem um)."""
    enriquecimento, pontos_questao = enriquecer(tabela, questoes, caderno, conceitos)
    caminho = gravar_json(tabela, pasta_saida, ano, enriquecimento)
    linhas = linhas_do_relatorio(tabela, enriquecimento, pontos_questao)

    n_imputacao = n_nao_resposta = 0
    sentinelas_sem_marcador: list[str] = []
    for v in tabela.variaveis:
        reais, especiais = separar_codigos_especiais(v.rotulos_valor)
        n_imputacao += sum(1 for tipo, _ in especiais.values() if tipo == IMPUTACAO)
        n_nao_resposta += sum(1 for tipo, _ in especiais.values() if tipo != IMPUTACAO)
        sentinelas_sem_marcador += [f"{v.nome}:{c}=“{r[:60]}”" for c, r in reais.items() if parece_sentinela(c)]

    resumo = ResultadoTabela(
        chave=tabela.chave, rotulo=tabela.rotulo or rotulo(tabela.chave), json=caminho,
        n_variaveis=len(tabela.variaveis),
        n_questoes=len(questoes), n_com_questao=len(pontos_questao),
        n_com_caderno=len(caderno), n_com_conceito=len(conceitos),
        n_imputacao=n_imputacao, n_nao_resposta=n_nao_resposta,
        tabela=tabela, enriquecimento=enriquecimento, pontos_questao=pontos_questao,
    )
    _registrar_tabela(resumo, sentinelas_sem_marcador, tem_caderno)
    return resumo, linhas


def _registrar_tabela(r: ResultadoTabela, sentinelas_sem_marcador: list[str], tem_caderno: bool = True) -> None:
    """Linha de resumo e avisos da tabela. Tabela sem nenhum metadado semântico
    é sempre sintoma de problema, por isso é avisada."""
    n = r.n_variaveis
    detalhes = [f"{n} vars", f"{r.n_questoes} questões PDF"]
    if r.n_questoes:
        detalhes.append(f"{r.n_com_questao}/{n} vars com questão")
    if r.n_com_caderno:
        detalhes.append(f"{r.n_com_caderno}/{n} vars com conceito")
    if r.n_com_conceito:
        detalhes.append(f"{r.n_com_conceito}/{n} vars com var_concept")
    log.info("  OK: %s  (%s)", r.json.name, ", ".join(detalhes))

    nome = r.rotulo
    if r.n_questoes == 0:
        log.warning("%s: nenhuma questão disponível — var_qstn_qstnlit ficará vazio nas %d variáveis.",
                    nome, n)
    elif r.n_com_questao == 0:
        log.warning("%s: %d questões extraídas, mas nenhuma casou com as variáveis — "
                    "var_qstn_qstnlit vazio.", nome, r.n_questoes)
    if tem_caderno and r.n_com_conceito == 0:
        log.warning("%s: nenhum conceito do Caderno casou — var_concept ficará vazio nas %d variáveis.",
                    nome, n)
    if r.n_imputacao or r.n_nao_resposta:
        log.info("    Valores especiais: %d código(s) em var_invalrng + var_imputation "
                 "(%d de tratamento de consistência, %d de não-resposta).",
                 r.n_imputacao + r.n_nao_resposta, r.n_imputacao, r.n_nao_resposta)
    if sentinelas_sem_marcador:
        extra = len(sentinelas_sem_marcador) - 5
        log.warning("%s: %d código(s) com forma de sentinela seguem valendo como CATEGORIA REAL "
                    "porque o rótulo não casou com nenhum marcador conhecido — confira e, se for o "
                    "caso, acrescente o marcador em config/valores_especiais.toml (ou use o "
                    "Assistente de nova edição): %s%s",
                    nome, len(sentinelas_sem_marcador), "; ".join(sentinelas_sem_marcador[:5]),
                    f" (+{extra})" if extra > 0 else "")


# ---------------------------------------------------------------------------
# Avisos
# ---------------------------------------------------------------------------

class _ColetorAvisos(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.mensagens: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.mensagens.append(record.getMessage())


@contextlib.contextmanager
def _coletar_avisos():
    """Guarda as mensagens de aviso emitidas por qualquer módulo do pacote."""
    coletor = _ColetorAvisos()
    raiz = logging.getLogger("censo_etl")
    raiz.addHandler(coletor)
    try:
        yield coletor.mensagens
    finally:
        raiz.removeHandler(coletor)
