"""Lógica da interface que não depende do Streamlit (e por isso é testável).

Empacotamento, mensagens, estimativa de tempo, resumo para copiar e a
tradução de erros em orientação. A interface (`interface/`) só desenha.
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field

from censo_etl.configuracao import ESCOLAR, ConfiguracaoInvalida
from censo_etl.dominio.edicao import prefixo_edicao
from censo_etl.erros import EntradaInvalida, ProcessamentoCancelado
from censo_etl.leitores.pdf.despacho import tratador_para
from censo_etl.pipeline import ResultadoExecucao

NOME_PACOTE = "censo_escolar_metadados.zip"


@dataclass
class ResultadoApp:
    """O que sobrevive ao rerun depois de processar."""
    zip_bytes: bytes
    n_json: int
    tem_censo_html: bool
    duracao: float
    avisos: list[str] = field(default_factory=list)          # lacunas de insumo, em destaque
    # Avisos do pipeline e o log inteiro: a janela de log some no rerun que
    # mostra o resultado, então o que ela disse precisa sobreviver aqui.
    avisos_processamento: list[str] = field(default_factory=list)
    log: str = ""
    # 2.0: os artefatos em memória (nome no zip → bytes), para download avulso
    # e para regerar depois de uma revisão; o resultado do pipeline, para explorar.
    artefatos: dict[str, bytes] = field(default_factory=dict)
    # Os do processamento, sem revisão: a revisão sempre parte deles (desmarcar
    # uma rejeição a desfaz). Mesmos objetos bytes de `artefatos`: não duplica memória.
    artefatos_originais: dict[str, bytes] = field(default_factory=dict)
    resultado: ResultadoExecucao | None = None
    configuracao: tuple[str, ...] = ()


def assinatura(uploads: list, opcoes: tuple) -> tuple:
    """Identidade de uma execução (arquivos enviados + opções).

    Mudou a assinatura, o resultado anterior deixa de valer.
    """
    return tuple(sorted((u.name, u.size) for u in uploads if u is not None)), opcoes


def avisos_de_lacunas(ano: str | None, tem_caderno: bool, tem_questionarios: bool,
                      pesquisa: str = ESCOLAR) -> list[str]:
    """Lacunas que ficam na tela junto do download, para ninguém tomar o
    resultado por completo. A falta do Caderno só é lacuna no material que
    publica um (`pdf.despacho`: o Censo da Educação Superior não publica)."""
    avisos = []
    if not ano:
        avisos.append(
            "Ano da edição não determinado (nenhum insumo traz o ano no nome) — os arquivos "
            f"saíram como `{prefixo_edicao(None)}microdados_tabela_*`. Renomeie o dicionário "
            "incluindo o ano para corrigir.")
    if not tem_caderno and tratador_para(pesquisa).tem_caderno:
        avisos.append("Caderno de Conceitos ausente — `var_concept` ficou vazio.")
    if not tem_questionarios:
        avisos.append("Questionários ausentes — `var_qstn_qstnlit` ficou vazio.")
    return avisos


def artefatos(resultado: ResultadoExecucao) -> dict[str, bytes]:
    """`{nome no zip: bytes}`: `json/*.json`, censo.html e relatório. Caches ficam de fora."""
    if not resultado.jsons:
        raise EntradaInvalida("Nenhum JSON de metadados foi gerado. Verifique no log se as abas "
                              "do dicionário correspondem às tabelas selecionadas.")
    arquivos = {f"json/{caminho.name}": caminho.read_bytes() for caminho in sorted(resultado.jsons)}
    for caminho in (resultado.censo_html, resultado.relatorio):
        if caminho and caminho.is_file():
            arquivos[caminho.name] = caminho.read_bytes()
    return arquivos


def zip_de(arquivos: dict[str, bytes]) -> bytes:
    """Zip em memória dos `{nome no zip: bytes}`, na ordem dada."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for nome, conteudo in arquivos.items():
            zf.writestr(nome, conteudo)
    return buffer.getvalue()


def empacotar(resultado: ResultadoExecucao) -> bytes:
    """Zip de download: `json/*.json`, censo.html e relatório. Caches ficam de fora."""
    return zip_de(artefatos(resultado))


def aplicar_revisao(arquivos: dict[str, bytes], regerados: dict[str, bytes]) -> dict[str, bytes]:
    """Os artefatos com os JSONs, o relatório e o censo.html regerados pela revisão."""
    novos = dict(arquivos)
    for nome, conteudo in regerados.items():
        chave = f"json/{nome}" if nome.endswith("_import_metadata_editor.json") else nome
        novos[chave] = conteudo
    return novos


def _tempo(segundos: float) -> str:
    s = int(segundos)
    return f"{s // 60}m{s % 60:02d}s"


def mensagem_sucesso(r: ResultadoApp) -> str:
    """Mensagem da tela de resultado: nº de JSONs, censo.html e duração."""
    return (f"Metadados gerados — {r.n_json} .json" + (" + censo.html" if r.tem_censo_html else "")
            + f" em {_tempo(r.duracao)}.")


# Medido com o pacote completo de 2025 (i5-1135G7): ~25 s só no Caderno de
# Conceitos (três leituras de 126 páginas), ~3 s nos questionários, ~1 s no
# dicionário. Ver docs/operacao.md.
_SEGUNDOS_CADERNO, _SEGUNDOS_QUESTIONARIOS, _SEGUNDOS_BASE = 26.0, 3.0, 1.5


def estimar_segundos(tem_caderno: bool, tem_questionarios: bool) -> tuple[float, float]:
    """Faixa (mínimo, máximo) do tempo de processamento, para avisar antes de começar."""
    base = _SEGUNDOS_BASE + (_SEGUNDOS_CADERNO if tem_caderno else 0) + (
        _SEGUNDOS_QUESTIONARIOS if tem_questionarios else 0)
    return base * 0.7, base * 1.6


def texto_estimativa(tem_caderno: bool, tem_questionarios: bool) -> str:
    """Frase da estimativa de tempo mostrada antes de processar."""
    minimo, maximo = estimar_segundos(tem_caderno, tem_questionarios)
    if maximo < 15:
        return "Leva poucos segundos."
    return f"Deve levar entre {int(minimo)} e {int(maximo)} segundos (a leitura do Caderno é a parte mais lenta)."


def resumo_para_copiar(r: ResultadoApp, ano: str | None, tabelas: list[str]) -> str:
    """Texto pronto para colar num e-mail ou chamado."""
    material = tratador_para(r.resultado.pesquisa if r.resultado else ESCOLAR).nome
    linhas = [
        f"Processamento do ETL do {material} "
        "(metadados para o Metadata Editor)",
        f"Edição: {ano or 'não determinada'}",
        f"Tabelas: {', '.join(tabelas)}",
        mensagem_sucesso(r),
    ]
    if r.resultado is not None and r.resultado.saida_completa:
        linhas.append("Saída completa: tudo o que o dicionário traz foi gravado nos metadados")
    if r.configuracao and len(r.configuracao) > 1:
        linhas.append("Perfis aplicados: " + ", ".join(r.configuracao[1:]))
    if r.resultado:
        for t in r.resultado.tabelas:
            linhas.append(f"- {t.rotulo}: {t.n_variaveis} variáveis; {t.n_com_conceito} com conceito, "
                          f"{t.n_com_questao} com pergunta literal, {t.n_com_caderno} com texto do Caderno")
    if r.avisos:
        linhas += ["", "Lacunas:", *[f"- {a}" for a in r.avisos]]
    if r.avisos_processamento:
        linhas += ["", f"Avisos do processamento ({len(r.avisos_processamento)}):",
                   *[f"- {a}" for a in r.avisos_processamento]]
    return "\n".join(linhas)


def explicar_erro(exc: BaseException) -> str:
    """Falha conhecida → orientação acionável (o traceback vai para o log)."""
    if isinstance(exc, ConfiguracaoInvalida):
        return (f"Configuração inválida: {exc}. Confira o perfil enviado (ou os arquivos de config/) — "
                "o formato está em docs/configuracao.md.")
    if isinstance(exc, ProcessamentoCancelado):
        return "Processamento cancelado. Nada foi gravado."
    if isinstance(exc, EntradaInvalida):
        return str(exc)
    if isinstance(exc, zipfile.BadZipFile):
        return "O arquivo .zip está corrompido ou veio incompleto. Baixe de novo no site do INEP e refaça o upload."
    if isinstance(exc, KeyError):
        return f"Campo esperado ausente: {exc}. Verifique se o dicionário é de uma edição reconhecida do Censo."
    if isinstance(exc, UnicodeDecodeError):
        return "Não foi possível ler o texto de um arquivo (codificação não reconhecida)."
    if isinstance(exc, MemoryError):
        return "Memória insuficiente. Processe menos tabelas por vez — matrícula e docente são as maiores."
    if isinstance(exc, FileNotFoundError):
        return f"Arquivo esperado não encontrado: {exc.filename or exc}"
    if isinstance(exc, PermissionError):
        return f"Sem permissão de acesso ao arquivo: {exc.filename or exc}"
    return f"{type(exc).__name__}: {exc}"
