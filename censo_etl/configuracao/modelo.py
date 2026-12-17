"""Modelo tipado da configuração e a validação que o monta a partir do TOML.

Cada seção dos arquivos de `config/` vira uma dataclass imutável. A validação
recusa chave desconhecida (pega erro de digitação), tipo errado, `fid`
repetido, limiar fora de [0, 1] e expressão regular inválida, sempre dizendo
o arquivo e a chave. Não lê disco: recebe o dicionário já mesclado por
`carga.py`.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from functools import cached_property

from censo_etl.erros import EntradaInvalida

SECOES_CADERNO = ("escola", "turma", "pessoa_fisica")
COLUNAS_DICIONARIO = ("ordem", "nome", "descricao", "tipo", "tamanho", "categoria", "anos")
# Colunas que só alguns dicionários têm: achadas pelo texto do cabeçalho, sem
# plano B pela posição e sem alerta quando faltam ("Observação" só existe no
# dicionário do Censo da Educação Superior).
COLUNAS_OPCIONAIS = ("observacao",)

# Qual censo do INEP publicou os insumos. O Censo Escolar é a configuração
# padrão (config/*.toml); outra pesquisa aplica config/pesquisas/<pesquisa>.toml.
ESCOLAR = "escolar"
EDUCACAO_SUPERIOR = "educacao_superior"
PESQUISAS = (ESCOLAR, EDUCACAO_SUPERIOR)


class ConfiguracaoInvalida(EntradaInvalida):
    """Arquivo de configuração (padrão ou perfil de edição) com erro."""


# ---------------------------------------------------------------------------
# Seções
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TabelaConhecida:
    """Tratamento próprio de uma tabela que já conhecemos (config/tabelas.toml)."""
    chave: str
    fid: str
    rotulo: str
    base_saida: str
    assinatura: frozenset[str]
    questionarios: tuple[frozenset[str], ...]
    secoes_caderno: tuple[str, ...]
    apelidos: tuple[frozenset[str], ...] = ()

    @property
    def assinatura_questionario(self) -> frozenset[str]:
        """A primeira assinatura de questionário (a única, na configuração padrão)."""
        return self.questionarios[0] if self.questionarios else frozenset()


@dataclass(frozen=True)
class Identificacao:
    """config/identificacao.toml: ruído, limiares e pesos da identificação pelo nome."""
    limiar_nome: float
    tokens_ruido: frozenset[str]
    caderno_limiar: float
    caderno_pesos: dict[str, float]
    tokens_nao_caderno: frozenset[str]
    dicionario_token: str
    dicionario_peso: float
    dicionario_bonus: dict[str, float]
    csv_limiar_colunas: float
    csv_margem_colunas: float
    delimitadores: tuple[str, ...]


@dataclass(frozen=True)
class RegraColuna:
    """Como reconhecer uma coluna do dicionário pelo texto normalizado do cabeçalho."""
    igual: frozenset[str] = frozenset()
    comeca_com: tuple[str, ...] = ()
    posicao: int | None = None

    def casa(self, texto: str) -> bool:
        return texto in self.igual or texto.startswith(self.comeca_com)


@dataclass(frozen=True)
class LeituraDicionario:
    """config/dicionario.toml: como ler as abas do Dicionário de Variáveis."""
    titulo_padrao: str
    tipos_conhecidos: frozenset[str]
    tipo_padrao: str
    sinonimos_tipo: dict[str, str]
    linhas_procura_cabecalho: int
    essenciais: tuple[str, ...]
    padroes_categoria: tuple[re.Pattern, ...]
    colunas: dict[str, RegraColuna]
    notas: RegraColuna
    # Colunas que só alguns dicionários têm (COLUNAS_OPCIONAIS), pelo texto.
    colunas_opcionais: dict[str, RegraColuna] = field(default_factory=dict)
    # Grava nos metadados TUDO o que o dicionário traz, inclusive o que o
    # ETL_1.0 descartava (notas da Categoria, destaques da legenda, notas de
    # rodapé, células fora das colunas conhecidas). Desligado no padrão para a
    # saída do Censo Escolar continuar idêntica à do 1.0 (docs/decisoes.md D18).
    saida_completa: bool = False


@dataclass(frozen=True)
class ValoresEspeciais:
    """config/valores_especiais.toml: marcadores e frases dos códigos especiais."""
    marcadores_imputacao: tuple[str, ...]
    marcadores_nao_resposta: tuple[str, ...]
    frase_imputacao: str
    frase_nao_resposta: str
    frase_outro: str


@dataclass(frozen=True)
class Casamento:
    """config/casamento.toml: limiares e regras de pontuação dos casamentos."""
    limiar_questao: float
    razao_maxima_palavras: int
    limiar_conceito: float
    caracteres_inicio_igual: int
    pontuacao_inicio_igual: float


@dataclass(frozen=True)
class Formato:
    """config/formato.toml: largura, decimais e convenções de estatísticas."""
    largura_numerica_padrao: int
    decimais: dict[str, int]
    prefixos_continuos: frozenset[str]
    nomes_continuos: frozenset[str]
    prefixos_identificador: frozenset[str]
    nomes_identificador: frozenset[str]


# Modos (botões) do censo.html, pela chave do bloco de dados que cada um mostra.
MODOS_CENSO_HTML = ("conceitos", "dicionario", "quadros", "questionarios")
# Modos que dependem do Caderno de Conceitos: somem quando o material não o
# publica (`TratadorMaterial.tem_caderno`), qualquer que seja a configuração.
MODOS_DO_CADERNO = ("conceitos", "quadros")


@dataclass(frozen=True)
class ModoCensoHtml:
    """Um botão de modo do censo.html: a chave do bloco de dados e o rótulo."""
    chave: str
    rotulo: str


@dataclass(frozen=True)
class TextosCensoHtml:
    """[textos.censo_html]: títulos e textos do censo.html de cada pesquisa (D20).

    `titulo` aceita `{ano}` (a edição); sem ano conhecido, o marcador some."""
    titulo: str
    subtitulo: str
    fonte: str
    unidade: str
    nome_curto: str
    modos: tuple[ModoCensoHtml, ...]

    def titulo_da_edicao(self, ano: str | None) -> str:
        if ano:
            return self.titulo.replace("{ano}", str(ano))
        return " ".join(self.titulo.replace("{ano}", "").split())


@dataclass(frozen=True)
class Textos:
    """config/textos.toml: textos fixos gravados nos metadados."""
    prefixo_edicao: str
    universo: str
    universo_sem_ano: str
    marcadores_educacao_superior: tuple[str, ...]
    variaveis_educacao_superior: tuple[str, ...]
    marcadores_escolar: tuple[str, ...]
    variaveis_escolar: tuple[str, ...]
    universo_educacao_superior: str
    universo_educacao_superior_sem_ano: str
    coletado_um_ano: str
    coletado_intervalo: str
    descontinuada: str
    # Saída completa (D18): anos exatos, outras marcações da matriz, destaques
    # da legenda, notas fora das colunas e notas da tabela.
    coletado_anos: str
    marca_coleta: str
    destaque: str
    nota_fora_das_colunas: str
    legenda: str
    outro_titulo: str
    censo_html: TextosCensoHtml


@dataclass(frozen=True)
class Configuracao:
    """A configuração inteira, imutável, com índices derivados memorizados."""
    tabelas: tuple[TabelaConhecida, ...]
    identificacao: Identificacao
    dicionario: LeituraDicionario
    valores_especiais: ValoresEspeciais
    casamento: Casamento
    formato: Formato
    textos: Textos
    # Arquivos aplicados, na ordem (padrão primeiro, perfis depois).
    origens: tuple[str, ...] = ()
    # Como foi carregada: permite recarregar a mesma configuração para outra
    # pesquisa (`carga.para_pesquisa`) sem perder o perfil da edição nem os enviados.
    pesquisa: str = ESCOLAR
    ano: str | None = None
    perfis: tuple = field(default=(), compare=False, repr=False)
    pasta: object = field(default=None, compare=False, repr=False)
    # O dicionário mesclado de onde tudo saiu: base da impressão digital e do
    # comparativo com o padrão.
    bruto: dict = field(default_factory=dict, compare=False, repr=False)

    @cached_property
    def por_chave(self) -> dict[str, TabelaConhecida]:
        return {t.chave: t for t in self.tabelas}

    @cached_property
    def chaves(self) -> tuple[str, ...]:
        return tuple(self.por_chave)

    @cached_property
    def primeiro_fid_novo(self) -> int:
        """fid das tabelas novas: F7, F8, … (depois do maior fid conhecido)."""
        return max((int(t.fid[1:]) for t in self.tabelas), default=0) + 1

    @cached_property
    def assinaturas_tabela(self) -> dict[str, frozenset[str]]:
        return {t.chave: t.assinatura for t in self.tabelas}

    @cached_property
    def assinaturas_com_apelidos(self) -> tuple[tuple[str, frozenset[str]], ...]:
        """Assinatura principal e apelidos de outras publicações, para abas e CSVs."""
        return tuple((t.chave, a) for t in self.tabelas for a in (t.assinatura, *t.apelidos))

    @cached_property
    def assinaturas_questionario(self) -> tuple[tuple[str, frozenset[str]], ...]:
        """Pares (tabela, assinatura de PDF); uma tabela pode ter vários."""
        return tuple((t.chave, a) for t in self.tabelas for a in t.questionarios)

    def impressao(self, *secoes: str) -> str:
        """SHA-256 (16 hex) das seções pedidas (todas, sem argumento)."""
        dados = {s: self.bruto.get(s) for s in secoes} if secoes else self.bruto
        texto = json.dumps(dados, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Validação
# ---------------------------------------------------------------------------

class _Leitor:
    """Lê uma seção do TOML mesclado, conferindo tipo e chaves conhecidas."""

    def __init__(self, dados: dict, onde: str) -> None:
        if not isinstance(dados, dict):
            raise ConfiguracaoInvalida(f"{onde}: esperada uma tabela TOML, veio {type(dados).__name__}.")
        self.dados, self.onde, self.lidas = dados, onde, set()

    def _erro(self, chave: str, msg: str) -> ConfiguracaoInvalida:
        return ConfiguracaoInvalida(f"{self.onde}.{chave}: {msg}")

    def _bruto(self, chave: str, padrao=...):
        self.lidas.add(chave)
        if chave not in self.dados:
            if padrao is ...:
                raise self._erro(chave, "chave obrigatória ausente.")
            return padrao
        return self.dados[chave]

    def texto(self, chave: str, padrao=...) -> str:
        valor = self._bruto(chave, padrao)
        if not isinstance(valor, str):
            raise self._erro(chave, f"esperado texto, veio {valor!r}.")
        return valor

    def inteiro(self, chave: str, padrao=..., minimo: int = 0) -> int:
        valor = self._bruto(chave, padrao)
        if not isinstance(valor, int) or isinstance(valor, bool) or valor < minimo:
            raise self._erro(chave, f"esperado inteiro ≥ {minimo}, veio {valor!r}.")
        return valor

    def numero(self, chave: str, padrao=...) -> float:
        valor = self._bruto(chave, padrao)
        if not isinstance(valor, (int, float)) or isinstance(valor, bool):
            raise self._erro(chave, f"esperado número, veio {valor!r}.")
        return valor

    def limiar(self, chave: str) -> float:
        valor = self.numero(chave)
        if not 0 <= valor <= 1:
            raise self._erro(chave, f"limiar deve estar entre 0 e 1, veio {valor!r}.")
        return valor

    def textos(self, chave: str, padrao=..., vazio: bool = True) -> tuple[str, ...]:
        valor = self._bruto(chave, padrao)
        if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
            raise self._erro(chave, f"esperada lista de textos, veio {valor!r}.")
        if not vazio and not valor:
            raise self._erro(chave, "a lista não pode ser vazia.")
        return tuple(valor)

    def listas_de_textos(self, chave: str, padrao=...) -> tuple[frozenset[str], ...]:
        valor = self._bruto(chave, padrao)
        if not isinstance(valor, list) or not all(
                isinstance(v, list) and v and all(isinstance(x, str) for x in v) for v in valor):
            raise self._erro(chave, f'esperada lista de listas de palavras, ex. [["unidade", "coleta"]]; veio {valor!r}.')
        return tuple(frozenset(v) for v in valor)

    def mapa(self, chave: str, tipo, padrao=...) -> dict:
        valor = self._bruto(chave, padrao)
        if not isinstance(valor, dict) or not all(
                isinstance(v, tipo) and not isinstance(v, bool) for v in valor.values()):
            raise self._erro(chave, f"esperada tabela de {getattr(tipo, '__name__', tipo)}, veio {valor!r}.")
        return dict(valor)

    def secao(self, chave: str) -> _Leitor:
        return _Leitor(self._bruto(chave), f"{self.onde}.{chave}")

    def fim(self) -> None:
        if extras := sorted(set(self.dados) - self.lidas):
            raise ConfiguracaoInvalida(f"{self.onde}: chave(s) desconhecida(s): {', '.join(extras)}.")


_CHAVE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_FID_RE = re.compile(r"^F[1-9]\d*$")


def _tabelas(dados: dict) -> tuple[TabelaConhecida, ...]:
    raiz = _Leitor(dados, "tabelas")
    tabelas, fids = [], {}
    for chave in dados:
        if not _CHAVE_RE.match(chave):
            raise ConfiguracaoInvalida(f'tabelas.{chave}: chave de tabela deve ser minúscula, sem acento '
                                       '(letras, números e "_").')
        t = raiz.secao(chave)
        fid = t.texto("fid")
        if not _FID_RE.match(fid):
            raise ConfiguracaoInvalida(f'tabelas.{chave}.fid: esperado "F" seguido de número, veio {fid!r}.')
        if fid in fids:
            raise ConfiguracaoInvalida(f"tabelas.{chave}.fid: {fid} já é o fid de {fids[fid]}.")
        fids[fid] = chave
        secoes = t.textos("secoes_caderno", [])
        if invalidas := [s for s in secoes if s not in SECOES_CADERNO]:
            raise ConfiguracaoInvalida(f"tabelas.{chave}.secoes_caderno: {invalidas} não existe(m); "
                                       f"seções do Caderno: {', '.join(SECOES_CADERNO)}.")
        assinatura = t.textos("assinatura", vazio=False)
        tabelas.append(TabelaConhecida(
            chave=chave, fid=fid, rotulo=t.texto("rotulo"), base_saida=t.texto("base_saida"),
            assinatura=frozenset(assinatura), questionarios=t.listas_de_textos("questionarios", []),
            secoes_caderno=secoes, apelidos=t.listas_de_textos("apelidos", [])))
        t.fim()
    if not tabelas:
        raise ConfiguracaoInvalida("tabelas: nenhuma tabela conhecida configurada.")
    return tuple(tabelas)


def _identificacao(dados: dict) -> Identificacao:
    r = _Leitor(dados, "identificacao")
    cad, dic, csv = r.secao("caderno"), r.secao("dicionario"), r.secao("csv")
    resultado = Identificacao(
        limiar_nome=r.limiar("limiar_nome"),
        tokens_ruido=frozenset(r.textos("tokens_ruido")),
        caderno_limiar=cad.numero("limiar"),
        caderno_pesos=cad.mapa("pesos", (int, float)),
        tokens_nao_caderno=frozenset(cad.textos("tokens_nao_caderno")),
        dicionario_token=dic.texto("token"),
        dicionario_peso=dic.numero("peso"),
        dicionario_bonus=dic.mapa("bonus", (int, float), {}),
        csv_limiar_colunas=csv.limiar("limiar_colunas"),
        csv_margem_colunas=csv.limiar("margem_colunas"),
        delimitadores=csv.textos("delimitadores", vazio=False),
    )
    for leitor in (cad, dic, csv, r):
        leitor.fim()
    return resultado


def _booleano(leitor: _Leitor, chave: str, padrao: bool) -> bool:
    valor = leitor._bruto(chave, padrao)
    if not isinstance(valor, bool):
        raise leitor._erro(chave, f"esperado true ou false, veio {valor!r}.")
    return valor


def _regra(leitor: _Leitor, com_posicao: bool) -> RegraColuna:
    regra = RegraColuna(
        igual=frozenset(leitor.textos("igual", [])),
        comeca_com=leitor.textos("comeca_com", []),
        posicao=leitor.inteiro("posicao") if com_posicao else None,
    )
    if not (regra.igual or regra.comeca_com):
        raise ConfiguracaoInvalida(f"{leitor.onde}: informe `igual` ou `comeca_com`.")
    leitor.fim()
    return regra


def _dicionario(dados: dict) -> LeituraDicionario:
    r = _Leitor(dados, "dicionario")
    padroes = []
    for i, padrao in enumerate(r.textos("padroes_categoria", vazio=False)):
        try:
            compilado = re.compile(padrao)
        except re.error as exc:
            raise ConfiguracaoInvalida(f"dicionario.padroes_categoria[{i}]: expressão inválida ({exc}).") from None
        if compilado.groups != 2:
            raise ConfiguracaoInvalida(f"dicionario.padroes_categoria[{i}]: a expressão precisa de 2 grupos "
                                       "(código e rótulo).")
        padroes.append(compilado)
    colunas_brutas = r.secao("colunas")
    if faltam := [c for c in COLUNAS_DICIONARIO if c not in colunas_brutas.dados]:
        raise ConfiguracaoInvalida(f"dicionario.colunas: faltam {', '.join(faltam)}.")
    colunas = {c: _regra(colunas_brutas.secao(c), com_posicao=True) for c in COLUNAS_DICIONARIO}
    colunas_brutas.fim()
    opcionais_brutas = _Leitor(r._bruto("colunas_opcionais", {}), "dicionario.colunas_opcionais")
    opcionais = {c: _regra(opcionais_brutas.secao(c), com_posicao=False)
                 for c in COLUNAS_OPCIONAIS if c in opcionais_brutas.dados}
    opcionais_brutas.fim()
    essenciais = r.textos("essenciais")
    if invalidas := [e for e in essenciais if e not in COLUNAS_DICIONARIO]:
        raise ConfiguracaoInvalida(f"dicionario.essenciais: {invalidas} não é coluna conhecida.")
    resultado = LeituraDicionario(
        titulo_padrao=r.texto("titulo_padrao"),
        tipos_conhecidos=frozenset(r.textos("tipos_conhecidos", vazio=False)),
        tipo_padrao=r.texto("tipo_padrao"),
        sinonimos_tipo=r.mapa("sinonimos_tipo", str, {}),
        linhas_procura_cabecalho=r.inteiro("linhas_procura_cabecalho", minimo=1),
        essenciais=essenciais,
        padroes_categoria=tuple(padroes),
        colunas=colunas,
        notas=_regra(r.secao("notas"), com_posicao=False),
        colunas_opcionais=opcionais,
        saida_completa=_booleano(r, "saida_completa", False),
    )
    r.fim()
    return resultado


def _valores_especiais(dados: dict) -> ValoresEspeciais:
    r = _Leitor(dados, "valores_especiais")
    frases = r.secao("frases")
    resultado = ValoresEspeciais(
        marcadores_imputacao=r.textos("marcadores_imputacao"),
        marcadores_nao_resposta=r.textos("marcadores_nao_resposta"),
        frase_imputacao=frases.texto("imputacao"),
        frase_nao_resposta=frases.texto("nao_resposta"),
        frase_outro=frases.texto("outro"),
    )
    frases.fim()
    r.fim()
    return resultado


def _casamento(dados: dict) -> Casamento:
    r = _Leitor(dados, "casamento")
    q, c = r.secao("questao"), r.secao("conceito")
    resultado = Casamento(
        limiar_questao=q.limiar("limiar"),
        razao_maxima_palavras=q.inteiro("razao_maxima_palavras", minimo=1),
        limiar_conceito=c.limiar("limiar"),
        caracteres_inicio_igual=c.inteiro("caracteres_inicio_igual", minimo=1),
        pontuacao_inicio_igual=c.limiar("pontuacao_inicio_igual"),
    )
    for leitor in (q, c, r):
        leitor.fim()
    return resultado


def _formato(dados: dict) -> Formato:
    r = _Leitor(dados, "formato")
    f, e = r.secao("formato"), r.secao("estatisticas")
    resultado = Formato(
        largura_numerica_padrao=f.inteiro("largura_numerica_padrao", minimo=1),
        decimais=f.mapa("decimais", int),
        prefixos_continuos=frozenset(e.textos("prefixos_continuos")),
        nomes_continuos=frozenset(e.textos("nomes_continuos")),
        prefixos_identificador=frozenset(e.textos("prefixos_identificador")),
        nomes_identificador=frozenset(e.textos("nomes_identificador")),
    )
    for leitor in (f, e, r):
        leitor.fim()
    return resultado


def _modos_censo_html(leitor: _Leitor) -> tuple[ModoCensoHtml, ...]:
    valor = leitor._bruto("modos")
    if not isinstance(valor, list) or not valor or not all(
            isinstance(m, dict) and set(m) == {"chave", "rotulo"}
            and all(isinstance(x, str) and x for x in m.values()) for m in valor):
        raise leitor._erro("modos", 'esperada lista não vazia de { chave = "…", rotulo = "…" }; '
                                    f"veio {valor!r}.")
    chaves = [m["chave"] for m in valor]
    if desconhecidas := [c for c in chaves if c not in MODOS_CENSO_HTML]:
        raise leitor._erro("modos", f"modo(s) desconhecido(s): {', '.join(desconhecidas)} "
                                    f"(use {', '.join(MODOS_CENSO_HTML)}).")
    if len(set(chaves)) != len(chaves):
        raise leitor._erro("modos", "modo repetido.")
    return tuple(ModoCensoHtml(m["chave"], m["rotulo"]) for m in valor)


def _censo_html(leitor: _Leitor) -> TextosCensoHtml:
    resultado = TextosCensoHtml(
        **{campo: leitor.texto(campo) for campo in TextosCensoHtml.__dataclass_fields__ if campo != "modos"},
        modos=_modos_censo_html(leitor))
    leitor.fim()
    return resultado


def _textos(dados: dict) -> Textos:
    r = _Leitor(dados, "textos")
    listas = {"marcadores_educacao_superior", "variaveis_educacao_superior",
              "marcadores_escolar", "variaveis_escolar"}
    resultado = Textos(**{campo: r.textos(campo, vazio=False) if campo in listas else r.texto(campo)
                          for campo in Textos.__dataclass_fields__ if campo != "censo_html"},
                       censo_html=_censo_html(r.secao("censo_html")))
    r.fim()
    return resultado


ARQUIVOS = ("tabelas", "identificacao", "dicionario", "valores_especiais", "casamento", "formato", "textos")


def montar(bruto: dict, origens: tuple[str, ...] = (), **como_carregada) -> Configuracao:
    """`Configuracao` a partir do dicionário mesclado `{arquivo: conteúdo}`.

    `como_carregada`: `pesquisa`, `ano`, `perfis` e `pasta`, guardados para recarregar."""
    if extras := sorted(set(bruto) - set(ARQUIVOS)):
        raise ConfiguracaoInvalida(f"seção(ões) desconhecida(s): {', '.join(extras)}. "
                                   f"Seções válidas: {', '.join(ARQUIVOS)}.")
    if faltam := [a for a in ARQUIVOS if a not in bruto]:
        raise ConfiguracaoInvalida(f"seção(ões) ausente(s): {', '.join(faltam)}.")
    return Configuracao(
        tabelas=_tabelas(bruto["tabelas"]),
        identificacao=_identificacao(bruto["identificacao"]),
        dicionario=_dicionario(bruto["dicionario"]),
        valores_especiais=_valores_especiais(bruto["valores_especiais"]),
        casamento=_casamento(bruto["casamento"]),
        formato=_formato(bruto["formato"]),
        textos=_textos(bruto["textos"]),
        origens=origens,
        bruto=bruto,
        **como_carregada,
    )
