"""Assistente de nova edição: pendências de um pacote e o perfil que as resolve.

Quando chega um pacote com estrutura diferente, o caminho normal NÃO é editar
Python: é dizer, para cada coisa que o ETL estranhou, o que ela é. Cada
pendência traz opções, e cada opção é um pedaço de perfil TOML
(docs/configuracao.md). `gerar_perfil` junta as escolhas num arquivo que vai
para `config/edicoes/<ano>.toml` ou é enviado junto dos insumos.

Pendências que o assistente reconhece:

| tipo              | o que é                                        | opções                                  |
|-------------------|------------------------------------------------|-----------------------------------------|
| tabela_nova       | aba que não casa com nenhuma tabela conhecida  | manter nova, registrar, apelido de X    |
| questionario      | PDF de questionário sem tabela nesta edição,   | ignorar, questionário da tabela X       |
|                   | ou PDF que o nome não classifica               |                                         |
| caderno           | nenhum PDF se diz Caderno de Conceitos         | nenhum, o PDF X é o Caderno             |
|                   | (só no material que publica Caderno)           |                                         |
| coluna            | coluna do dicionário lida pela posição         | aceitar o cabeçalho, manter             |
| categoria         | categoria em notação nova ("1 = Sim")          | aceitar a notação, manter como nota     |
| tipo              | tipo fora de Num/Char/Data                     | equivale a Num/Char/Data, manter        |
| sentinela         | código com forma de sentinela sem marcador     | imputação, não-resposta, categoria real |

A sugestão de cada pendência é conservadora: quando a escolha é decisão de
conteúdo (ligar um questionário a outra tabela, dizer que um código é
imputação), a sugestão é não mudar nada.

O módulo que lê os PDFs (Censo Escolar ou Educação Superior) não é pendência:
segue o material identificado (`leitores/material`, `leitores/pdf/despacho`).
Layout novo de PDF é código, no módulo do material (`leitores/pdf/<material>/`).

Não grava nada: devolve o texto do perfil.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from censo_etl import configuracao
from censo_etl.analise.reconhecimento import Reconhecimento, reconhecer_nomes
from censo_etl.dominio.modelos import TabelaDicionario
from censo_etl.dominio.tabelas import por_chave
from censo_etl.enriquecimento.valores_especiais import (
    normalizar_rotulo,
    parece_sentinela,
    separar_codigos_especiais,
)
from censo_etl.insumos.nomes import (
    identificar_questionario,
    nome_nao_e_caderno,
    pontuar_caderno,
    tokens_arquivo,
)
from censo_etl.insumos.pacote import (
    EXTENSOES_DICIONARIO,
    classificar_nomes,
    inspecionar_zip,
    ler_membro_zip,
    listar_zip,
    primeira_linha_zip,
)
from censo_etl.leitores.dicionario import AbaDescoberta, abas_do_dicionario, ler_dicionario
from censo_etl.leitores.pdf.despacho import tratador_para
from censo_etl.texto import normalizar

MANTER = "manter"


@dataclass
class Opcao:
    """Uma resposta possível para uma pendência, com o pedaço de perfil que ela gera."""
    id: str
    rotulo: str
    perfil: dict = field(default_factory=dict)   # pedaço de perfil; {} = não muda nada


@dataclass
class Pendencia:
    """Algo que o ETL estranhou no pacote, com as opções e a sugestão."""
    id: str
    tipo: str
    titulo: str
    detalhe: str
    opcoes: list[Opcao]
    sugestao: str            # id da opção sugerida

    def opcao(self, id_opcao: str) -> Opcao:
        return next(o for o in self.opcoes if o.id == id_opcao)


@dataclass
class DiagnosticoEdicao:
    """Pendências e avisos de um pacote, e o que é preciso para montar o perfil."""
    ano: str | None
    pendencias: list[Pendencia] = field(default_factory=list)
    # O que o assistente não resolve por perfil, mas quem processa precisa saber.
    avisos: list[str] = field(default_factory=list)
    reconhecimento: Reconhecimento | None = None
    # chave → registro completo de cada tabela nova, para quem a cita num perfil
    registros_novos: dict[str, dict] = field(default_factory=dict)

    def como_texto(self) -> str:
        linhas = [f"Edição: {self.ano or 'não determinada'} — {len(self.pendencias)} pendência(s)"]
        linhas += [f"[aviso] {a}" for a in self.avisos]
        for p in self.pendencias:
            linhas.append(f"\n[{p.tipo}] {p.titulo}\n    {p.detalhe}")
            for o in p.opcoes:
                marca = "*" if o.id == p.sugestao else " "
                linhas.append(f"   {marca} {o.id}: {o.rotulo}")
        if not self.pendencias:
            linhas.append("Nada a resolver: a configuração atual reconhece tudo o que o pacote traz.")
        return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Diagnóstico
# ---------------------------------------------------------------------------

def diagnosticar_pacote(caminho: Path) -> DiagnosticoEdicao:
    """Diagnóstico de um .zip do INEP ou de uma pasta já extraída."""
    if caminho.is_dir():
        nomes = {str(p.relative_to(caminho)): str(p.relative_to(caminho))
                 for p in sorted(caminho.rglob("*")) if p.is_file()}

        def ler(n: str) -> bytes:
            return (caminho / n).read_bytes()

        def primeira(n: str) -> bytes:
            with open(caminho / n, "rb") as fh:
                return fh.readline(1 << 20)
    else:
        nomes = listar_zip(caminho)
        if nomes is None:
            raise configuracao.ConfiguracaoInvalida(f'"{caminho}" não é um .zip legível.')

        def ler(n: str) -> bytes | None:
            return ler_membro_zip(caminho, n)

        def primeira(n: str) -> bytes | None:
            return primeira_linha_zip(caminho, n)
    dicionario = classificar_nomes(list(nomes)).dicionario
    conteudo = ler(dicionario) if dicionario else None
    return diagnosticar(nomes, conteudo, pacote=caminho.name, primeira_linha=primeira)


def diagnosticar_zip_enviado(arquivo) -> DiagnosticoEdicao | None:
    """Diagnóstico de um zip em memória (upload da interface). None se ilegível."""
    nomes = listar_zip(arquivo)
    info = inspecionar_zip(arquivo)
    if nomes is None or info is None:
        return None
    conteudo = ler_membro_zip(arquivo, info.dicionario) if info.dicionario else None
    pacote = Path(str(getattr(arquivo, "name", "pacote.zip"))).name
    return diagnosticar(nomes, conteudo, pacote=pacote, primeira_linha=lambda n: primeira_linha_zip(arquivo, n))


def diagnosticar(
    nomes: dict[str, str] | list[str],
    dicionario: bytes | None,
    *,
    pacote: str | None = None,
    julgar_caderno: bool = True,
    primeira_linha=None,
) -> DiagnosticoEdicao:
    """Núcleo: `nomes` (internos → legíveis) e os bytes do dicionário."""
    legivel = nomes if isinstance(nomes, dict) else {n: n for n in nomes}
    abas = abas_do_dicionario(dicionario) if dicionario else None
    achados = classificar_nomes(list(legivel))
    rec = reconhecer_nomes(legivel, lambda n: dicionario if n == achados.dicionario else None, pacote,
                           abas, julgar_caderno=julgar_caderno, primeira_linha=primeira_linha)
    diag = DiagnosticoEdicao(ano=rec.ano, reconhecimento=rec, avisos=list(rec.alertas))
    tabelas = _ler_tabelas(dicionario) if dicionario and abas else {}

    _tabelas_novas(diag, abas or [])
    chaves_edicao = {d.chave: d.rotulo for d in abas or [] if d.chave}
    pdfs = [n for n in legivel if n.lower().endswith(".pdf")]
    _questionarios(diag, legivel, pdfs, achados, chaves_edicao)
    if julgar_caderno:
        _caderno(diag, legivel, pdfs, achados)
    _dicionario(diag, tabelas)
    _sentinelas(diag, tabelas)
    return diag


def _ler_tabelas(dicionario: bytes) -> dict[str, TabelaDicionario]:
    try:
        return ler_dicionario(dicionario)
    except Exception:   # o reconhecimento já acusa o dicionário ilegível
        return {}


def _tabelas_novas(diag: DiagnosticoEdicao, abas: list[AbaDescoberta]) -> None:
    conhecidas = por_chave()
    presentes = {d.chave for d in abas if d.conhecida}
    for d in abas:
        if not d.chave or d.conhecida:
            continue
        tokens = sorted(tokens_arquivo(d.aba))
        registro = {"fid": d.fid, "rotulo": d.rotulo or d.chave,
                    "base_saida": d.base_saida or f"tabela_{d.chave}", "assinatura": tokens or [d.chave]}
        diag.registros_novos[d.chave] = registro
        opcoes = [
            Opcao(MANTER, f"Manter como tabela nova ({d.fid}), sem questionário nem Caderno"),
            Opcao("registrar", f'Registrar "{d.rotulo}" como tabela conhecida, com fid fixo nas próximas '
                               "edições", {"tabelas": {d.chave: dict(registro)}}),
        ]
        if tokens:
            for chave, t in conhecidas.items():
                opcoes.append(Opcao(
                    f"apelido:{chave}",
                    f"É a tabela {t.rotulo} ({t.fid}) com outro nome"
                    + (" — essa tabela já veio de outra aba" if chave in presentes else ""),
                    {"acrescentar": {"tabelas": {chave: {"apelidos": [tokens]}}}}))
        diag.pendencias.append(Pendencia(
            f"tabela_nova:{d.aba.strip()}", "tabela_nova", f'Aba "{d.aba.strip()}" não corresponde a tabela conhecida',
            f"{d.n_variaveis} variável(is); {d.motivo}. Sem decisão, ela gera um JSON {d.fid} sem "
            "questionário nem seções do Caderno.", opcoes, MANTER))


def _opcoes_questionario(tokens: list[str], chaves_edicao: dict[str, str]) -> list[Opcao]:
    opcoes = [Opcao(MANTER, "Ignorar este PDF")]
    for chave, rotulo in chaves_edicao.items():
        opcoes.append(Opcao(f"tabela:{chave}", f"É (também) questionário da tabela {rotulo}",
                            {"acrescentar": {"tabelas": {chave: {"questionarios": [tokens]}}}}))
    return opcoes


def _questionarios(diag: DiagnosticoEdicao, legivel: dict[str, str], pdfs: list[str], achados,
                   chaves_edicao: dict[str, str]) -> None:
    if not chaves_edicao:
        return
    for pdf in pdfs:
        tokens = sorted(tokens_arquivo(Path(pdf).stem))
        if not tokens or pdf == achados.caderno or nome_nao_e_caderno(Path(pdf).name):
            continue
        if (chave := identificar_questionario(Path(pdf).name)) is not None:
            if chave in chaves_edicao:
                continue   # serve a uma tabela da edição (ou perdeu para outro PDF da mesma tabela)
            rotulo = por_chave()[chave].rotulo
            detalhe = (f"É o questionário de {rotulo}, mas o dicionário desta edição não tem essa tabela. "
                       "Ligá-lo a outra tabela é decisão de conteúdo (docs/decisoes.md, decisões pendentes).")
        elif pontuar_caderno(Path(pdf).name) > 0:
            continue   # candidato a Caderno: tratado em _caderno
        else:
            detalhe = "O nome não indica questionário de nenhuma tabela conhecida nem o Caderno."
        diag.pendencias.append(Pendencia(
            f"questionario:{legivel[pdf]}", "questionario", f'PDF "{Path(legivel[pdf]).name}" sem uso',
            detalhe, _opcoes_questionario(tokens, chaves_edicao), MANTER))


def _caderno(diag: DiagnosticoEdicao, legivel: dict[str, str], pdfs: list[str], achados) -> None:
    # Material sem Caderno (Educação Superior): não há o que procurar.
    if achados.caderno or not tratador_para(configuracao.ativa().pesquisa).tem_caderno:
        return
    questionarios = set(achados.questionarios)
    candidatos = [p for p in pdfs if p not in questionarios and not nome_nao_e_caderno(Path(p).name)]
    if not candidatos:
        return
    limiar = configuracao.ativa().identificacao.caderno_limiar
    opcoes = [Opcao(MANTER, "Nenhum destes é o Caderno (no processamento, a 1ª página ainda é conferida)")]
    for pdf in candidatos:
        tokens = sorted(tokens_arquivo(Path(pdf).stem))
        if not tokens:
            continue
        # Cada palavra do nome vale uma fração do limiar: só um nome com TODAS
        # elas chega lá, e um nome parecido de outro documento não.
        peso = round(limiar / len(tokens) + 1e-6, 6)
        opcoes.append(Opcao(f"caderno:{legivel[pdf]}", f'"{Path(legivel[pdf]).name}" é o Caderno de Conceitos',
                            {"acrescentar": {"identificacao": {"caderno": {"pesos": dict.fromkeys(tokens, peso)}}}}))
    diag.pendencias.append(Pendencia(
        "caderno", "caderno", "Caderno de Conceitos não encontrado pelo nome",
        "Sem Caderno, var_concept, var_txt e var_qstn_ivuinstr ficam vazios.", opcoes, MANTER))


_SEPARADOR_RE = re.compile(r"^\s*-?\d+\s*([=:.)–—])")


def _dicionario(diag: DiagnosticoEdicao, tabelas: dict[str, TabelaDicionario]) -> None:
    colunas: dict[tuple[str, str], list[str]] = {}
    separadores: dict[str, list[str]] = {}
    tipos: dict[str, list[str]] = {}
    for t in tabelas.values():
        for coluna, texto in t.diagnostico.colunas_por_posicao.items():
            colunas.setdefault((coluna, texto), []).append(t.aba.strip())
        for variavel, linha in t.diagnostico.categorias_suspeitas:
            if m := _SEPARADOR_RE.match(linha):
                separadores.setdefault(m.group(1), []).append(f"{variavel}: {linha[:40]}")
        for tipo in t.diagnostico.tipos_desconhecidos:
            tipos.setdefault(tipo, []).append(t.aba.strip())

    for (coluna, texto), abas in colunas.items():
        normalizado = normalizar(texto) if texto else ""
        if not normalizado:
            diag.avisos.append(f'Coluna "{coluna}" sem cabeçalho nas abas {", ".join(abas)}: lida pela posição.')
            continue
        diag.pendencias.append(Pendencia(
            f"coluna:{coluna}:{normalizado}", "coluna", f'Coluna "{texto}" lida pela posição como "{coluna}"',
            f"Abas: {', '.join(abas)}. O cabeçalho não tem o texto esperado para a coluna {coluna}.",
            [Opcao("aceitar", f'"{texto}" é a coluna {coluna}',
                   {"acrescentar": {"dicionario": {"colunas": {coluna: {"igual": [normalizado]}}}}}),
             Opcao(MANTER, "Continuar lendo pela posição (com o alerta)")],
            "aceitar"))

    for sep, exemplos in separadores.items():
        padrao = rf"^\s*(-?\d+)\s*{re.escape(sep)}\s*(\S.*)$"
        diag.pendencias.append(Pendencia(
            f"categoria:{sep}", "categoria", f'Categorias na notação "1 {sep} Rótulo"',
            f"{len(exemplos)} linha(s), ex.: {'; '.join(exemplos[:3])}. Sem decisão, viram nota de aplicabilidade "
            "e a variável fica sem rótulos de valor.",
            [Opcao("aceitar", f'Ler "N {sep} Rótulo" como código e rótulo',
                   {"acrescentar": {"dicionario": {"padroes_categoria": [padrao]}}}),
             Opcao(MANTER, "Manter como nota")],
            "aceitar"))

    for tipo, abas in tipos.items():
        sugestao = _tipo_provavel(tipo)
        opcoes = [Opcao(f"tipo:{alvo}", f'"{tipo}" equivale a {alvo}',
                        {"dicionario": {"sinonimos_tipo": {tipo: alvo}}}) for alvo in ("Num", "Char", "Data")]
        opcoes.append(Opcao(MANTER, "Manter (o JSON trata como numérico)"))
        diag.pendencias.append(Pendencia(
            f"tipo:{tipo}", "tipo", f'Tipo "{tipo}" desconhecido', f"Abas: {', '.join(sorted(set(abas)))}.",
            opcoes, f"tipo:{sugestao}" if sugestao else MANTER))


def _tipo_provavel(tipo: str) -> str | None:
    t = normalizar(tipo)
    if t.startswith(("int", "num", "dec", "real", "float")):
        return "Num"
    if t.startswith(("char", "car", "text", "str", "alfa")):
        return "Char"
    if t.startswith("dat"):
        return "Data"
    return None


def _sentinelas(diag: DiagnosticoEdicao, tabelas: dict[str, TabelaDicionario]) -> None:
    por_rotulo: dict[str, tuple[str, list[str]]] = {}
    for t in tabelas.values():
        for v in t.variaveis:
            reais, _ = separar_codigos_especiais(v.rotulos_valor)
            for codigo, rotulo in reais.items():
                if parece_sentinela(codigo) and (chave := normalizar_rotulo(rotulo)):
                    por_rotulo.setdefault(chave, (rotulo, []))[1].append(f"{v.nome}={codigo}")
    for chave, (rotulo, exemplos) in por_rotulo.items():
        diag.pendencias.append(Pendencia(
            f"sentinela:{chave}", "sentinela", f'Código especial sem marcador: “{rotulo[:80]}”',
            f"{len(exemplos)} ocorrência(s), ex.: {', '.join(exemplos[:4])}. Sem decisão, o código segue como "
            "categoria real (entra nas frequências).",
            [Opcao("imputacao", "É marca de imputação/valor tratado (vai para var_invalrng e var_imputation)",
                   {"acrescentar": {"valores_especiais": {"marcadores_imputacao": [chave]}}}),
             Opcao("nao_resposta", "É marca de não-resposta (vai para var_invalrng e var_imputation)",
                   {"acrescentar": {"valores_especiais": {"marcadores_nao_resposta": [chave]}}}),
             Opcao(MANTER, "É categoria real")],
            MANTER))


# ---------------------------------------------------------------------------
# Perfil
# ---------------------------------------------------------------------------

def _juntar(destino: dict, pedaco: dict) -> None:
    """Mescla `pedaco` em `destino`; listas se estendem sem repetir."""
    for chave, valor in pedaco.items():
        if isinstance(valor, dict):
            _juntar(destino.setdefault(chave, {}), valor)
        elif isinstance(valor, list):
            atual = destino.setdefault(chave, [])
            atual.extend(v for v in valor if v not in atual)
        else:
            destino[chave] = valor


def montar_perfil(diag: DiagnosticoEdicao, escolhas: dict[str, str]) -> dict:
    """O perfil (dicionário TOML) das `escolhas` `{id da pendência: id da opção}`.

    Pendência sem escolha fica com a sugestão. Uma tabela nova citada por
    alguma escolha (ex. ganhar um questionário) é registrada junto, senão o
    perfil não carregaria.
    """
    perfil: dict = {}
    for p in diag.pendencias:
        _juntar(perfil, copy.deepcopy(p.opcao(escolhas.get(p.id, p.sugestao)).perfil))
    citadas = set(perfil.get("acrescentar", {}).get("tabelas", {})) | set(perfil.get("tabelas", {}))
    registrar = [c for c in diag.registros_novos if c in citadas]   # na ordem do dicionário
    # O fid de cada tabela registrada é numerado DEPOIS das escolhas: se outra
    # aba nova virou apelido de uma conhecida, ela deixa de ocupar um F7, F8…
    usados = {t.fid for t in configuracao.ativa().tabelas}
    proximo = configuracao.ativa().primeiro_fid_novo
    for chave in registrar:
        while f"F{proximo}" in usados:
            proximo += 1
        registro = {**diag.registros_novos[chave], "fid": f"F{proximo}"}
        usados.add(registro["fid"])
        destino = perfil.setdefault("tabelas", {}).setdefault(chave, {})
        destino.update({k: v for k, v in registro.items() if k not in destino or k == "fid"})
    return perfil


def gerar_perfil(diag: DiagnosticoEdicao, escolhas: dict[str, str]) -> str:
    """Texto TOML do perfil, com cabeçalho explicativo, já validado (carrega sem erro)."""
    perfil = montar_perfil(diag, escolhas)
    decisoes = [f"- {p.titulo}: {p.opcao(escolhas.get(p.id, p.sugestao)).rotulo}" for p in diag.pendencias]
    destino = f"config/edicoes/{diag.ano}.toml" if diag.ano else "config/edicoes/<ano>.toml"
    cabecalho = [
        f"# Perfil de edição gerado pelo Assistente de nova edição em {date.today():%d/%m/%Y}"
        + (f" para a edição {diag.ano}." if diag.ano else "."),
        f"# Para valer sempre, salve como {destino} no repositório; para um uso só,",
        "# envie este arquivo junto dos insumos na interface (ou use --perfil na CLI).",
        "# Formato e significado de cada chave: docs/configuracao.md.",
        "#",
        "# Decisões:",
        *[f"#   {d}" for d in decisoes],
        "",
    ]
    texto = "\n".join(cabecalho) + ("\n" + configuracao.para_toml(perfil) if perfil else
                                    "\n# Nenhuma mudança: todas as pendências ficaram como estão.\n")
    configuracao.carregar(ano=None, perfis=[("perfil gerado", texto)])   # falha aqui, não na hora de usar
    return texto


def diagnosticar_arquivos(dicionario: bytes, nome_dicionario: str, outros: list[str]) -> DiagnosticoEdicao:
    """Diagnóstico do modo "arquivos separados": o Caderno foi indicado à mão."""
    nomes = [nome_dicionario, *outros]
    if not nome_dicionario.lower().endswith(EXTENSOES_DICIONARIO):
        nomes[0] = f"{nome_dicionario}.xlsx"
    return diagnosticar(nomes, dicionario, julgar_caderno=False)


