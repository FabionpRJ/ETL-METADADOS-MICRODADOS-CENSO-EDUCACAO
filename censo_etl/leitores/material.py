"""Identificação do tipo de material: Censo Escolar ou Censo da Educação Superior.

    identificacao = identificar_material(dicionario, nomes, forcada=None)
    identificacao.pesquisa      # edicao.ESCOLAR | edicao.EDUCACAO_SUPERIOR
    identificacao.descricao()   # "Material identificado: Censo Escolar (pelo conteúdo do dicionário)"

Sinais, do mais forte para o mais fraco:

1. **forçada** — `--pesquisa` na CLI ou `pesquisa=` na API: vence tudo;
2. **conteúdo do dicionário** — variáveis que só existem num dos censos
   (`textos.variaveis_educacao_superior`, `textos.variaveis_escolar`);
   decide quando só um lado aparece;
3. **nomes** — do dicionário, do zip e dos PDFs
   (`textos.marcadores_educacao_superior`, `textos.marcadores_escolar`);
4. **nada decidiu** — Censo Escolar, como sempre foi, mas com aviso.

Quando conteúdo e nome discordam, vence o conteúdo, com aviso que cita os dois.

`localizar_insumos_do_material(raiz)` localiza os insumos de uma árvore
extraída com o perfil do material: os questionários de cada censo têm nomes
próprios ("MÓDULO CURSO" só é questionário no perfil da Educação Superior).

O que este módulo NÃO faz: registrar nada no log nem escolher o módulo de PDF
(quem chama mostra `descricao()`/`aviso`; o módulo vem de `pdf.despacho`,
de onde também vem o nome do censo).
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

from censo_etl import configuracao
from censo_etl.configuracao import EDUCACAO_SUPERIOR, ESCOLAR, PESQUISAS, ativa
from censo_etl.erros import EntradaInvalida
from censo_etl.insumos.pacote import InsumosLocalizados, localizar_insumos
from censo_etl.leitores.pdf.despacho import tratador_para
from censo_etl.texto import sem_acento

FORCADA, CONTEUDO, NOME, PADRAO = "forcada", "conteudo", "nome", "padrao"
_ORIGEM = {FORCADA: "informado na execução", CONTEUDO: "pelo conteúdo do dicionário",
           NOME: "pelo nome dos arquivos", PADRAO: "não identificado; tratado como Censo Escolar"}

FALHA = ("Não foi possível identificar se o material é do Censo Escolar ou do Censo da Educação "
         "Superior (o dicionário não tem {variaveis} e os nomes dos arquivos não dizem); ele foi "
         "tratado como Censo Escolar. Se for outro, informe na linha de comando: --pesquisa {opcoes}.")
CONTRADICAO = ("O dicionário é do {conteudo} (tem {variavel}), mas o nome dos arquivos sugere o "
               "{nome}. Vale o conteúdo do dicionário: material tratado como {conteudo}.")


@dataclass(frozen=True)
class Identificacao:
    """Qual censo publicou o material, por qual sinal e o que avisar."""
    pesquisa: str
    origem: str
    aviso: str | None = None

    @property
    def nome(self) -> str:
        """Nome do censo, o mesmo do módulo de PDF que trata o material."""
        return _nome(self.pesquisa)

    def descricao(self) -> str:
        """Frase informativa para a tela e o log."""
        if self.origem == PADRAO:
            return f"Material não identificado: {_ORIGEM[PADRAO]}"
        return f"Material identificado: {self.nome} ({_ORIGEM[self.origem]})"


def _nome(pesquisa: str) -> str:
    return tratador_para(pesquisa).nome


def _marcadores_de_variavel() -> dict[str, frozenset[str]]:
    textos = ativa().textos
    return {EDUCACAO_SUPERIOR: frozenset(textos.variaveis_educacao_superior),
            ESCOLAR: frozenset(textos.variaveis_escolar)}


def _marcadores_de_nome() -> dict[str, list[str]]:
    textos = ativa().textos
    return {EDUCACAO_SUPERIOR: [_comparavel(m) for m in textos.marcadores_educacao_superior],
            ESCOLAR: [_comparavel(m) for m in textos.marcadores_escolar]}


def _comparavel(texto: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sem_acento(texto).lower()).split())


def pesquisas_no_conteudo(fonte) -> dict[str, str]:
    """`{pesquisa: variável que a denunciou}` achadas no dicionário (caminho ou
    bytes). Ilegível → {}."""
    import openpyxl

    marcadores = _marcadores_de_variavel()
    if isinstance(fonte, (bytes, bytearray, memoryview)):
        fonte = io.BytesIO(bytes(fonte))
    try:
        wb = openpyxl.load_workbook(fonte, read_only=True, data_only=True)
    except Exception:
        return {}
    achadas: dict[str, str] = {}
    try:
        for ws in wb.worksheets:
            ws.reset_dimensions()
            for linha in ws.iter_rows(values_only=True):
                for valor in linha:
                    if not isinstance(valor, str):
                        continue
                    for pesquisa, nomes in marcadores.items():
                        if pesquisa not in achadas and valor.strip() in nomes:
                            achadas[pesquisa] = valor.strip()
                if len(achadas) == len(marcadores):
                    return achadas
    finally:
        wb.close()
    return achadas


def pesquisas_nos_nomes(nomes) -> set[str]:
    """Pesquisas cujos marcadores aparecem em algum dos nomes (só o nome do arquivo)."""
    marcadores = _marcadores_de_nome()
    achadas: set[str] = set()
    for nome in nomes:
        if nome is None:
            continue
        texto = _comparavel(Path(str(nome)).name)
        achadas |= {p for p, ms in marcadores.items() if any(m and m in texto for m in ms)}
    return achadas


def identificar_material(dicionario, nomes=(), forcada: str | None = None) -> Identificacao:
    """Qual censo publicou o material (ver a docstring do módulo).

    `dicionario`: caminho ou bytes do .xlsx; `nomes`: outros nomes (zip, PDFs);
    `forcada`: a pesquisa informada por quem executa (None = detectar)."""
    if forcada is not None:
        if forcada not in PESQUISAS:
            raise EntradaInvalida(f"Pesquisa desconhecida: {forcada!r} (use {', '.join(PESQUISAS)}).")
        return Identificacao(forcada, FORCADA)

    conteudo = pesquisas_no_conteudo(dicionario)
    candidatos = [*([dicionario] if isinstance(dicionario, (str, Path)) else []), *nomes]
    pelo_nome = pesquisas_nos_nomes(candidatos)

    if len(conteudo) == 1:
        (pesquisa, variavel), = conteudo.items()
        aviso = None
        if pelo_nome and pesquisa not in pelo_nome:
            outro = _nome(next(iter(pelo_nome - {pesquisa})))
            aviso = CONTRADICAO.format(conteudo=_nome(pesquisa), variavel=variavel, nome=outro)
        return Identificacao(pesquisa, CONTEUDO, aviso)
    if len(pelo_nome) == 1:
        return Identificacao(next(iter(pelo_nome)), NOME)

    variaveis = " nem ".join(sorted({v for vs in _marcadores_de_variavel().values() for v in vs}))
    return Identificacao(ESCOLAR, PADRAO, FALHA.format(variaveis=variaveis, opcoes=" | ".join(PESQUISAS)))


def localizar_insumos_do_material(raiz: Path, nomes=(), forcada: str | None = None
                                  ) -> tuple[InsumosLocalizados, Identificacao | None]:
    """Insumos da árvore `raiz`, localizados com o perfil do material, e a
    identificação (None sem dicionário). Se o material é o da configuração
    ativa, é a mesma localização de `insumos.localizar_insumos`."""
    achados = localizar_insumos(raiz)
    if achados.dicionario is None:
        return achados, None
    identificacao = identificar_material(achados.dicionario, [raiz, *nomes], forcada)
    base = ativa()
    if identificacao.pesquisa != base.pesquisa:
        with configuracao.usar(configuracao.para_pesquisa(base, identificacao.pesquisa)):
            achados = localizar_insumos(raiz)
    return achados, identificacao
