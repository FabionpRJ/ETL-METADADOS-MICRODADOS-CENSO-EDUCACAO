"""Da sessão para o núcleo: entradas, ano, configuração, reconhecimento e disco.

Sem desenho: as telas chamam estas funções e decidem o que mostrar. Os
cálculos caros (ler o índice do zip, o dicionário, o diagnóstico) são
memorizados na sessão pela impressão digital dos arquivos e do perfil.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from censo_etl import configuracao
from censo_etl.analise.assistente import DiagnosticoEdicao, diagnosticar, diagnosticar_arquivos
from censo_etl.analise.reconhecimento import Reconhecimento, reconhecer_nomes, reconhecer_zip
from censo_etl.dominio.edicao import ESCOLAR, detectar_ano_em_cascata
from censo_etl.erros import EntradaInvalida
from censo_etl.insumos.pacote import (
    NomesClassificados,
    extrair_insumos_zip,
    inspecionar_zip,
    ler_membro_zip,
    listar_zip,
    primeira_linha_zip,
)
from censo_etl.leitores.dicionario import AbaDescoberta, abas_do_dicionario
from censo_etl.leitores.material import Identificacao, identificar_material, localizar_insumos_do_material
from interface.estado import MODO_ZIP, ArquivoEnviado, Sessao

_MEMO: dict[str, object] = {}   # por processo; chaves incluem a impressão dos arquivos
_MEMO_MAX = 16


def memo(chave: str, calcular):
    """Valor memorizado por `chave` (que inclui a impressão digital dos insumos)."""
    if chave not in _MEMO:
        if len(_MEMO) >= _MEMO_MAX:
            _MEMO.pop(next(iter(_MEMO)))
        _MEMO[chave] = calcular()
    return _MEMO[chave]


@dataclass
class Entradas:
    """O que a sessão traz, já conferido, em qualquer dos dois modos."""
    modo: str
    dicionario_bytes: bytes
    nome_dicionario: str
    zip: ArquivoEnviado | None = None
    info: NomesClassificados | None = None
    tem_caderno: bool = False
    tem_questionarios: bool = False
    outros_nomes: tuple[str, ...] = ()         # insumos que podem dar o ano

    @property
    def impressao(self) -> str:
        if self.zip:
            return self.zip.impressao
        return ArquivoEnviado(self.nome_dicionario, self.dicionario_bytes).impressao + ":" + "|".join(self.outros_nomes)


def preparar(s: Sessao) -> Entradas | None:
    """Entradas da sessão; None sem dicionário. Zip ilegível ou sem dicionário → EntradaInvalida."""
    if s.modo == MODO_ZIP:
        if s.zip is None:
            return None
        info = memo(f"info:{s.zip.impressao}", lambda: inspecionar_zip(s.zip.arquivo()))
        if info is None:
            raise EntradaInvalida("O .zip não pôde ser lido — arquivo corrompido ou incompleto.")
        if not info.dicionario:
            raise EntradaInvalida("Nenhum dicionário encontrado dentro do zip. É esperado um `.xlsx` com "
                                  "'dicionário' no nome — ou, na falta dele, um único `.xlsx` no pacote.")
        conteudo = memo(f"dic:{s.zip.impressao}", lambda: ler_membro_zip(s.zip.arquivo(), info.dicionario))
        info = _classificar_com_perfil(s, info, conteudo)
        return Entradas(MODO_ZIP, conteudo, info.dicionario, s.zip, info,
                        tem_caderno=bool(info.caderno), tem_questionarios=bool(info.questionarios),
                        outros_nomes=tuple(n for n in (info.caderno, *info.questionarios, s.zip.nome) if n))
    if s.dicionario is None:
        return None
    caderno = s.caderno if s.usar_caderno else None
    questionarios = s.questionarios if s.usar_questionarios else []
    return Entradas(s.modo, s.dicionario.dados, s.dicionario.nome,
                    tem_caderno=caderno is not None, tem_questionarios=bool(questionarios),
                    outros_nomes=tuple(a.nome for a in (caderno, *questionarios) if a))


def _classificar_com_perfil(s: Sessao, info: NomesClassificados, conteudo: bytes) -> NomesClassificados:
    """O zip classificado com o perfil do material: os questionários de cada
    censo têm nomes próprios. No material da configuração padrão, o mesmo `info`."""
    ident = memo(f"ident:{s.zip.impressao}",
                 lambda: identificar_material(conteudo, [s.zip.nome, info.dicionario]))
    if ident.pesquisa == configuracao.ativa().pesquisa:
        return info

    def calcular():
        with configuracao.usar(configuracao.padrao_da_pesquisa(ident.pesquisa)):
            return inspecionar_zip(s.zip.arquivo())
    return memo(f"info:{ident.pesquisa}:{s.zip.impressao}", calcular)


def ano_previsto(entradas: Entradas) -> str | None:
    """Ano pela cascata do 1.0, só pelos nomes (o processamento confirma)."""
    return detectar_ano_em_cascata(Path(entradas.nome_dicionario), [Path(n) for n in entradas.outros_nomes])


def identificacao_prevista(entradas: Entradas) -> Identificacao:
    """Qual censo publicou o material (`leitores.material`: conteúdo do
    dicionário, depois os nomes), memorizado. Só informa: nada pede ao usuário."""
    return memo(f"ident-prev:{entradas.impressao}", lambda: identificar_material(
        entradas.dicionario_bytes, [entradas.nome_dicionario, *entradas.outros_nomes]))


def pesquisa_prevista(entradas: Entradas) -> str:
    """A pesquisa de `identificacao_prevista`."""
    return identificacao_prevista(entradas).pesquisa


def configuracao_da_sessao(s: Sessao, ano: str | None, pesquisa: str = ESCOLAR) -> configuracao.Configuracao:
    """Padrão + perfil da `pesquisa` + `config/edicoes/<ano>.toml` + o perfil enviado (ou vindo do assistente)."""
    perfis = [(s.perfil.nome, s.perfil.dados)] if s.perfil else []
    impressao = s.perfil.impressao if s.perfil else "-"
    return memo(f"cfg:{pesquisa}:{ano}:{impressao}",
                lambda: configuracao.carregar(ano=ano, perfis=perfis, pesquisa=pesquisa))


def abas(entradas: Entradas, cfg: configuracao.Configuracao) -> list[AbaDescoberta]:
    """Abas descobertas no dicionário, com a configuração `cfg` (memorizado)."""
    def calcular():
        with configuracao.usar(cfg):
            return abas_do_dicionario(entradas.dicionario_bytes) or []
    return memo(f"abas:{entradas.impressao}:{cfg.impressao()}", calcular)


def reconhecimento(s: Sessao, entradas: Entradas, cfg: configuracao.Configuracao) -> Reconhecimento | None:
    """Relatório de reconhecimento das entradas, com a configuração `cfg` (memorizado)."""
    lista = abas(entradas, cfg)

    def calcular():
        with configuracao.usar(cfg):
            if entradas.zip:
                return reconhecer_zip(entradas.zip.arquivo(), abas=lista)
            nomes = [entradas.nome_dicionario, *(a.nome for a in (s.questionarios if s.usar_questionarios else []))]
            # O Caderno foi indicado à mão: o relatório não o julga pelo nome.
            return reconhecer_nomes(nomes, lambda nome: None, abas=lista, julgar_caderno=False)
    return memo(f"rec:{entradas.impressao}:{cfg.impressao()}", calcular)


def diagnostico(s: Sessao, entradas: Entradas, cfg: configuracao.Configuracao) -> DiagnosticoEdicao:
    """Pendências para uma edição nova (lê o dicionário inteiro: memorizado)."""
    def calcular():
        with configuracao.usar(cfg):
            if entradas.zip:
                arquivo = entradas.zip.arquivo()
                nomes = listar_zip(arquivo) or {}
                return diagnosticar(nomes, entradas.dicionario_bytes, pacote=entradas.zip.nome,
                                    primeira_linha=lambda n: primeira_linha_zip(entradas.zip.arquivo(), n))
            return diagnosticar_arquivos(entradas.dicionario_bytes, entradas.nome_dicionario,
                                         list(entradas.outros_nomes))
    return memo(f"diag:{entradas.impressao}:{cfg.impressao()}", calcular)


def _gravar(arquivo: ArquivoEnviado, pasta: Path) -> Path:
    """Em disco com o nome original: o nome identifica o questionário e o ano."""
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / Path(arquivo.nome).name
    caminho.write_bytes(arquivo.dados)
    return caminho


def materializar(s: Sessao, entradas: Entradas, pasta: Path) -> tuple[Path, Path | None, Path | None, list[Path]]:
    """(dicionário, caderno, pasta de questionários, nomes extras para o ano)."""
    if entradas.zip:
        extrair_insumos_zip(entradas.zip.arquivo(), pasta)
        # Nada depende do nome das pastas do INEP: são deduzidas dos arquivos,
        # com o perfil do material (os questionários de cada censo têm nomes próprios).
        achados, _ = localizar_insumos_do_material(pasta, [entradas.zip.nome])
        if achados.dicionario is None:
            raise EntradaInvalida("Dicionário .xlsx não encontrado dentro do zip.")
        return achados.dicionario, achados.caderno, achados.pasta_questionarios, [Path(entradas.zip.nome)]
    dicionario = _gravar(s.dicionario, pasta / "dicionario")
    caderno = _gravar(s.caderno, pasta / "caderno") if entradas.tem_caderno else None
    pasta_q = None
    if entradas.tem_questionarios:
        pasta_q = pasta / "questionarios"
        for arquivo in s.questionarios:
            _gravar(arquivo, pasta_q)
    return dicionario, caderno, pasta_q, []
