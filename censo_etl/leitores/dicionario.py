"""Leitura do Dicionário de Variáveis do INEP (.xlsx).

Cada aba reconhecida vira uma `TabelaDicionario`. O layout esperado de uma aba:

    ... linhas de título ("Dicionário de Variáveis - Tabela de Escola")
    N | Nome da Variável | Descrição | Tipo | Tamanho | Categoria | Coleta por ano ... | Notas
      |                  |           |      |         |           | 19 | 20 | ... | 25 |
    1 | NU_ANO_CENSO     | ...

As colunas são achadas pelo TEXTO do cabeçalho (sem acento, caixa ou
pontuação: "Tam.(1)" e "Tamanho" equivalem), não pela posição. A posição do
layout de 2022-2025 fica como plano B, com aviso. A matriz "Coleta por ano"
vai da coluna "Coleta por ano" até a de notas, ou até a primeira célula da
linha de anos que não for um ano. Colunas que só alguns dicionários têm
("Observação", no da Educação Superior) são opcionais: lidas se o cabeçalho
as nomeia, sem aviso se faltam.

Nada do que a aba traz é descartado: além das colunas, ficam guardados a
legenda de cores (e quais células de cada linha ela pinta), os títulos, as
linhas soltas (rodapé de notas) e o texto de células fora das colunas
conhecidas. Gravá-los nos metadados é decisão da saída
(`dicionario.saida_completa`, docs/decisoes.md D18).

O leitor também diz de que pesquisa é o dicionário pelo conteúdo
(`pesquisa_do_dicionario`), para quando o nome do arquivo não diz.

Os sinônimos de cabeçalho, os padrões de categoria, os tipos e o título padrão
vêm de config/dicionario.toml; o registro de tabelas, de config/tabelas.toml.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from censo_etl.configuracao import EDUCACAO_SUPERIOR, ESCOLAR, ativa
from censo_etl.dominio.edicao import base_saida_de_aba, detectar_pesquisa
from censo_etl.dominio.modelos import DiagnosticoAba, TabelaDicionario, Variavel
from censo_etl.dominio.tabelas import chaves, por_chave, primeiro_fid_novo
from censo_etl.erros import EntradaInvalida
from censo_etl.insumos.nomes import (
    assinaturas_tabela,
    chave_de_nome,
    identificar_tabela,
    melhor_assinatura,
)
from censo_etl.texto import espacos_normalizados, faixas_de_anos, normalizar

log = logging.getLogger(__name__)

_NOTA_CATEGORIA_RE = re.compile(r"^\s*-\s+(\S.*)$")          # "- Não se aplica a ..."
# "(.) Não aplicável (...)": no Censo da Educação Superior, o "." marca o valor
# ausente nos dados; a nota guarda a marca.
_NOTA_AUSENTE_RE = re.compile(r"^\s*(\(\.\)\s*\S.*)$")
# Nota que tem cara de código em outra notação ("1 = Federal", "2: Estadual"):
# provável formato novo de categoria, que viraria nota sem aviso. Um formato
# novo se aceita acrescentando o padrão em config/dicionario.toml.
_CODIGO_OUTRO_FORMATO_RE = re.compile(r"^\s*-?\d+\s*[=:.)–—]\s*\S")

__all__ = ["TabelaDicionario", "Variavel", "AbaDescoberta", "ler_dicionario", "ler_aba",
           "abas_do_dicionario", "tabelas_do_dicionario", "tabelas_em_ordem", "parse_categoria",
           "pesquisa_do_dicionario", "detectar_pesquisa_dos_insumos"]


@dataclass
class _Cabecalho:
    linha: int
    colunas: dict[str, int]
    notas: int | None                 # coluna de notas, se o cabeçalho a nomeia
    por_posicao: list[str]            # colunas que só se acharam pela posição
    opcionais: dict[str, int] = field(default_factory=dict)   # "observacao" → coluna


def parse_categoria(texto) -> tuple[dict[int, str], list[str]]:
    """Separa a célula de categorias em `{código: rótulo}` e notas de aplicabilidade.

    Linha sem padrão é continuação da anterior.
    """
    padroes = ativa().dicionario.padroes_categoria
    entradas: list[list] = []   # [tipo, código, texto]
    for linha in str(texto or "").split("\n"):
        linha = linha.rstrip()
        if not linha.strip():
            continue
        if m := next((m for p in padroes if (m := p.match(linha))), None):
            entradas.append(["codigo", int(m.group(1)), m.group(2).strip()])
        elif m := (_NOTA_CATEGORIA_RE.match(linha) or _NOTA_AUSENTE_RE.match(linha)):
            entradas.append(["nota", None, m.group(1).strip()])
        elif entradas:
            entradas[-1][2] = (entradas[-1][2] + " " + linha.strip()).strip()
        else:
            entradas.append(["nota", None, linha.strip()])
    rotulos = {codigo: txt for tipo, codigo, txt in entradas if tipo == "codigo"}
    notas = [txt for tipo, _, txt in entradas if tipo == "nota"]
    return rotulos, notas


def _texto_cabecalho(valor) -> str:
    return normalizar(str(valor)) if valor is not None else ""


def localizar_cabecalho(linhas: list[tuple]) -> _Cabecalho | None:
    """Linha de cabeçalho de uma aba de dicionário, ou None se a aba não tem uma.

    Vale a primeira linha que nomeie as colunas essenciais (nº, nome e
    descrição da variável); na falta, a primeira cuja 1ª célula é "N" (o layout
    antigo), com as colunas pelas posições conhecidas.
    """
    cfg = ativa().dicionario
    regras = cfg.colunas
    for i, linha in enumerate(linhas[:cfg.linhas_procura_cabecalho]):
        textos = [_texto_cabecalho(v) for v in linha or ()]
        colunas: dict[str, int] = {}
        for coluna, regra in regras.items():
            if (j := next((j for j, t in enumerate(textos) if t and regra.casa(t)), None)) is not None:
                colunas[coluna] = j
        if not all(c in colunas for c in cfg.essenciais):
            continue
        por_posicao = [c for c in regras if c not in colunas]
        for c in por_posicao:
            colunas[c] = regras[c].posicao
        notas = next((j for j, t in enumerate(textos) if cfg.notas.casa(t)), None)
        opcionais = {c: j for c, regra in cfg.colunas_opcionais.items()
                     if (j := next((j for j, t in enumerate(textos) if t and regra.casa(t)), None)) is not None}
        return _Cabecalho(i, colunas, notas, por_posicao, opcionais)
    for i, linha in enumerate(linhas):
        if linha and linha[0] == "N":
            return _Cabecalho(i, {c: r.posicao for c, r in regras.items()}, None,
                              [c for c in regras if c != "ordem"])
    return None


def _ano(valor) -> str | None:
    """Cabeçalho da matriz de anos: "07"/24 → "2007"/"2024"; "2024" fica; o resto não é ano."""
    texto = str(valor).strip() if valor is not None else ""
    if texto.isdigit() and len(texto) == 4:
        return texto
    if texto.isdigit() and len(texto) <= 2:
        return f"20{texto.zfill(2)}"
    return None


def _titulos(linhas: list[tuple]) -> list[str]:
    """Células acima do cabeçalho com "Dicionário de Variáveis", sem repetição, na ordem."""
    padrao = ativa().dicionario.titulo_padrao
    titulos: list[str] = []
    for linha in linhas:
        for valor in linha or ():
            if valor and padrao in str(valor) and (t := espacos_normalizados(valor)) not in titulos:
                titulos.append(t)
    return titulos


def _tipo(valor) -> str:
    """Tipo da variável: célula vazia → tipo padrão; sinônimo configurado → tipo
    conhecido; grafia de um tipo conhecido com outra caixa ("num") → ele."""
    cfg = ativa().dicionario
    if not valor:
        return cfg.tipo_padrao
    tipo = str(valor).strip()
    tipo = cfg.sinonimos_tipo.get(tipo, tipo)
    if tipo in cfg.tipos_conhecidos:
        return tipo
    chave = tipo.casefold()
    conhecidos = {t.casefold(): t for t in cfg.tipos_conhecidos}
    sinonimos = {s.casefold(): t for s, t in cfg.sinonimos_tipo.items()}
    return conhecidos.get(chave) or sinonimos.get(chave) or tipo


# ---------------------------------------------------------------------------
# Cores, legenda e o que fica fora das colunas
# ---------------------------------------------------------------------------

def _cor(celula) -> tuple | None:
    """Identidade do preenchimento de uma célula, comparável com a da legenda.

    O tom vai arredondado: o Excel grava 0,8 e 0,7999816… para a mesma cor."""
    preenchimento = getattr(celula, "fill", None)
    if preenchimento is None or not preenchimento.fill_type:
        return None
    cor = preenchimento.fgColor
    valor = {"rgb": cor.rgb, "theme": cor.theme, "indexed": cor.indexed}.get(cor.type)
    return (cor.type, valor, round(cor.tint or 0.0, 2))


def _texto(valor) -> str:
    return espacos_normalizados(valor) if valor is not None else ""


def _texto_em_linhas(valor) -> str:
    """Como `_texto`, mas mantém as quebras de linha da célula ("0. Não\n1. Sim")."""
    return "\n".join(t for linha in str(valor).splitlines() if (t := espacos_normalizados(linha))) \
        if valor is not None else ""


def _legenda(celulas: list[tuple]) -> dict[tuple, str]:
    """Legenda de cores acima do cabeçalho: célula pintada e vazia seguida, na
    mesma linha, de um texto ("■ Variável nova"). `{cor: rótulo}`, na ordem."""
    legenda: dict[tuple, str] = {}
    for linha in celulas:
        for i, celula in enumerate(linha):
            if _texto(celula.value) or (cor := _cor(celula)) is None or cor in legenda:
                continue
            if rotulo := next((t for c in linha[i + 1:] if (t := _texto(c.value))), ""):
                legenda[cor] = rotulo
            break
    return legenda


def _nome_das_colunas(cab: _Cabecalho, colunas_ano: list[tuple[int, str]], coluna_notas: int) -> dict[int, str]:
    """Coluna → o que ela é, para qualificar um destaque ("descrição", "2025")."""
    nomes = {"ordem": "N", "nome": "nome", "descricao": "descrição", "tipo": "tipo",
             "tamanho": "tamanho", "categoria": "categoria", "observacao": "observação"}
    rotulos = {j: nomes.get(c, c) for c, j in cab.colunas.items() if c != "anos"}
    rotulos.update({j: nomes.get(c, c) for c, j in cab.opcionais.items()})
    rotulos.update({j: ano for j, ano in colunas_ano})
    rotulos[coluna_notas] = "notas"
    return rotulos


def _destaques(linha: tuple, legenda: dict[tuple, str], colunas: dict[int, str], coluna_nome: int) -> list[str]:
    """Rótulos da legenda cujas cores pintam a linha. Pintada no nome = a
    variável toda; senão, diz onde: "(descrição)", "(em 2025)"."""
    if not legenda:
        return []
    pintadas: dict[str, list[int]] = {}
    for j, celula in enumerate(linha):
        if (rotulo := legenda.get(_cor(celula))) is not None:
            pintadas.setdefault(rotulo, []).append(j)
    destaques = []
    for rotulo, js in pintadas.items():
        if coluna_nome in js:
            destaques.append(rotulo)
            continue
        campos = [colunas[j] for j in js if j in colunas and not colunas[j].isdigit()]
        anos = [colunas[j] for j in js if j in colunas and colunas[j].isdigit()]
        partes = campos + ([f"em {faixas_de_anos(anos)}"] if anos else [])
        destaques.append(f"{rotulo} ({'; '.join(partes)})" if partes else rotulo)
    return destaques


def _fora_das_colunas(linha: tuple, conhecidas: set[int]) -> list[str]:
    return [t for j, valor in enumerate(linha) if j not in conhecidas and (t := _texto(valor))]


def ler_aba(chave: str, planilha) -> TabelaDicionario:
    """Lê uma aba como `TabelaDicionario`, com alertas e diagnóstico."""
    celulas = [tuple(linha) for linha in planilha.iter_rows()]
    linhas = [tuple(c.value for c in linha) for linha in celulas]
    aba = str(planilha.title)
    cab = localizar_cabecalho(linhas)
    if cab is None:
        raise EntradaInvalida(
            f'Aba "{aba}" do dicionário: linha de cabeçalho não encontrada (esperada uma linha '
            'com "N", "Nome da Variável" e "Descrição da Variável").')
    col = cab.colunas
    alertas: list[str] = []
    cabecalho = linhas[cab.linha] or ()
    diagnostico = DiagnosticoAba(colunas_por_posicao={
        c: str(cabecalho[col[c]]).strip() if col[c] < len(cabecalho) and cabecalho[col[c]] is not None else ""
        for c in cab.por_posicao})
    if cab.por_posicao:
        alertas.append("coluna(s) sem cabeçalho reconhecível, lidas pela posição do layout "
                       f"2022-2025: {', '.join(cab.por_posicao)}")

    linha_anos = linhas[cab.linha + 1] if cab.linha + 1 < len(linhas) else ()
    colunas_ano: list[tuple[int, str]] = []
    j = col["anos"]
    while j < len(linha_anos) and (cab.notas is None or j < cab.notas) and (ano := _ano(linha_anos[j])):
        colunas_ano.append((j, ano))
        j += 1
    coluna_notas = cab.notas if cab.notas is not None else j
    if not colunas_ano:
        alertas.append('matriz "Coleta por ano" vazia ou ilegível; o universo e a descontinuidade '
                       "das variáveis ficam sem fonte")

    def celula(linha: tuple, coluna: str | int):
        i = col[coluna] if isinstance(coluna, str) else coluna
        return linha[i] if i < len(linha) else None

    legenda = _legenda(celulas[:cab.linha])
    nomes_colunas = _nome_das_colunas(cab, colunas_ano, coluna_notas)
    conhecidas = {*col.values(), *cab.opcionais.values(), *(j for j, _ in colunas_ano), coluna_notas}
    coluna_observacao = cab.opcionais.get("observacao")
    titulos = _titulos(linhas[:cab.linha])
    # Texto acima do cabeçalho que não é título nem legenda também é da aba.
    notas_tabela = [t for linha in linhas[:cab.linha] for valor in linha or ()
                    if (t := _texto(valor)) and t not in titulos and t not in legenda.values()]

    variaveis = []
    for linha, linha_celulas in zip(linhas[cab.linha + 2:], celulas[cab.linha + 2:], strict=True):
        nome = str(celula(linha, "nome") or "").strip() if linha else ""
        if not linha or not isinstance(celula(linha, "ordem"), (int, float)) or not nome:
            # Linha que não é variável (rodapé "Notas: 1) Tamanho do campo…"): nota da aba.
            if texto := " ".join(t for valor in linha or () if (t := _texto(valor))):
                notas_tabela.append(texto)
            continue
        rotulos, notas_aplicabilidade = parse_categoria(celula(linha, "categoria"))
        notas = celula(linha, coluna_notas)
        observacao = celula(linha, coluna_observacao) if coluna_observacao is not None else None
        tipo, tamanho = celula(linha, "tipo"), celula(linha, "tamanho")
        variaveis.append(Variavel(
            ordem=int(celula(linha, "ordem")),
            nome=nome,
            descricao=espacos_normalizados(celula(linha, "descricao") or ""),
            tipo=_tipo(tipo),
            tamanho=tamanho if isinstance(tamanho, (int, float)) else None,
            rotulos_valor=rotulos,
            notas_aplicabilidade=notas_aplicabilidade,
            anos_coleta={
                ano: (str(v).strip().lower() if (v := celula(linha, i)) is not None else None)
                for i, ano in colunas_ano
            },
            notas=(espacos_normalizados(notas) or None) if notas else None,
            observacao=_texto_em_linhas(observacao) or None,
            destaques=_destaques(linha_celulas, legenda, nomes_colunas, col["nome"]),
            notas_fora_das_colunas=_fora_das_colunas(linha, conhecidas),
        ))

    tabela = TabelaDicionario(
        chave=chave,
        titulo=titulos[0] if titulos else ativa().dicionario.titulo_padrao,
        variaveis=variaveis,
        ano_dicionario=colunas_ano[-1][1] if colunas_ano else None,
        aba=aba,
        alertas=alertas + verificar_plausibilidade(variaveis, diagnostico),
        diagnostico=diagnostico,
        titulos=titulos,
        legenda=list(legenda.values()),
        notas_tabela=notas_tabela,
    )
    for alerta in tabela.alertas:
        log.warning('Aba "%s" do dicionário: %s.', aba.strip(), alerta)
    return tabela


def verificar_plausibilidade(variaveis: list[Variavel], diagnostico: DiagnosticoAba | None = None) -> list[str]:
    """O que, numa aba lida sem erro, indica leitura errada ou formato novo.

    `diagnostico`, se dado, recebe os mesmos fatos em forma estruturada."""
    diagnostico = diagnostico if diagnostico is not None else DiagnosticoAba()
    tipos_conhecidos = ativa().dicionario.tipos_conhecidos
    alertas = []
    if not variaveis:
        alertas.append("nenhuma variável lida (aba vazia, truncada ou com layout novo)")
    contagem: dict[str, int] = {}
    for v in variaveis:
        contagem[v.nome] = contagem.get(v.nome, 0) + 1
    if duplicadas := sorted(n for n, k in contagem.items() if k > 1):
        diagnostico.nomes_repetidos = duplicadas
        alertas.append(f"{len(duplicadas)} nome(s) de variável repetido(s): {_amostra(duplicadas)}")
    if estranhos := sorted({v.tipo for v in variaveis} - tipos_conhecidos):
        diagnostico.tipos_desconhecidos = estranhos
        alertas.append(f"tipo(s) fora de {'/'.join(sorted(tipos_conhecidos))}: {_amostra(estranhos)}")
    diagnostico.categorias_suspeitas = [
        (v.nome, n) for v in variaveis for n in v.notas_aplicabilidade if _CODIGO_OUTRO_FORMATO_RE.match(n)]
    if suspeitas := [v.nome for v in variaveis
                     if any(_CODIGO_OUTRO_FORMATO_RE.match(n) for n in v.notas_aplicabilidade)]:
        alertas.append(f"{len(suspeitas)} variável(is) com categoria em formato não reconhecido "
                       f'(esperado "1 - Rótulo"), lida(s) como nota: {_amostra(suspeitas)}')
    return alertas


def _amostra(itens: list[str], n: int = 5) -> str:
    extra = len(itens) - n
    return ", ".join(itens[:n]) + (f" (+{extra})" if extra > 0 else "")


# ---------------------------------------------------------------------------
# Descoberta das tabelas
# ---------------------------------------------------------------------------

@dataclass
class AbaDescoberta:
    """O que uma aba do dicionário virou, e por quê."""
    aba: str                    # nome como está na planilha
    chave: str | None           # None: a aba não é tabela e fica de fora
    conhecida: bool             # casou com uma tabela do registro (tabelas.py)
    fid: str | None
    rotulo: str | None
    motivo: str
    n_variaveis: int = 0
    ano_matriz: str | None = None   # último ano da matriz "Coleta por ano"
    # nome → célula do último ano da matriz ("s", "n" ou None), para conferir com os dados
    variaveis: dict[str, str | None] = field(default_factory=dict)
    base_saida: str | None = None   # nome da aba para os arquivos de saída
    # Posição da tabela conhecida na ordem canônica da configuração que a
    # descobriu: a ordenação (`tabelas_em_ordem`) não depende da configuração
    # ativa na hora de ordenar (a da Educação Superior tem outra ordem).
    posicao_canonica: int | None = None


def nome_de_aba(aba: str) -> str:
    """O nome da tabela é o nome da aba: "Cadastro_Escolas" → "Cadastro Escolas"."""
    return espacos_normalizados(aba.replace("_", " "))


def descobrir_abas(wb) -> list[AbaDescoberta]:
    """Classifica as abas da planilha, na ordem em que aparecem.

    Toda aba com cabeçalho de dicionário e ao menos uma variável é uma tabela.
    A que casa com o registro (pelo nome ou por apelido de publicação anterior)
    ganha a chave e o `fid` dele; a que não casa vira tabela nova, com chave
    tirada do nome da aba e `fid` a partir de F7.
    """
    descobertas: list[AbaDescoberta] = []
    usadas: dict[str, str] = {}
    conhecidas = por_chave()
    n_novas = 0
    for ws in wb.worksheets:
        aba = str(ws.title)
        if hasattr(ws, "reset_dimensions"):
            # Modo read_only: a dimensão gravada no arquivo pode estar errada (no
            # dicionário de 2023 ela diz uma linha só) e iter_rows pararia nela.
            ws.reset_dimensions()
        linhas = list(ws.iter_rows(values_only=True))
        cab = localizar_cabecalho(linhas)
        if cab is None:
            descobertas.append(AbaDescoberta(aba, None, False, None, None,
                                             "sem linha de cabeçalho de dicionário"))
            continue
        anos = linhas[cab.linha + 1][cab.colunas["anos"]:] if cab.linha + 1 < len(linhas) else ()
        ano_matriz, i_ultimo_ano = None, None
        for k, valor in enumerate(anos):
            if not (ano := _ano(valor)):
                break
            ano_matriz, i_ultimo_ano = ano, cab.colunas["anos"] + k

        i_ordem, i_nome = cab.colunas["ordem"], cab.colunas["nome"]
        variaveis: dict[str, str | None] = {}
        for linha in linhas[cab.linha + 2:]:
            if not linha or len(linha) <= max(i_ordem, i_nome) or not isinstance(linha[i_ordem], (int, float)):
                continue
            if nome := str(linha[i_nome] or "").strip():
                situacao = linha[i_ultimo_ano] if i_ultimo_ano is not None and i_ultimo_ano < len(linha) else None
                variaveis[nome] = str(situacao).strip().lower() if situacao is not None else None
        n = len(variaveis)
        if not n:
            descobertas.append(AbaDescoberta(aba, None, False, None, None,
                                             "cabeçalho de dicionário, mas nenhuma variável"))
            continue

        chave = identificar_tabela(aba.strip())
        if chave and chave not in usadas:
            t = conhecidas[chave]
            pelo_nome = melhor_assinatura(aba.strip(), assinaturas_tabela())[0] == chave
            motivo = ("nome casa com a tabela " if pelo_nome
                      else "equivale, em publicação anterior, à tabela ") + t.rotulo
            descobertas.append(AbaDescoberta(aba, chave, True, t.fid, nome_de_aba(aba), motivo, n,
                                             ano_matriz, variaveis, base_saida_de_aba(aba),
                                             chaves().index(chave)))
            usadas[chave] = aba
            continue

        motivo = (f'a tabela {conhecidas[chave].rotulo} já veio da aba "{usadas[chave]}"' if chave
                  else "nome não casa com nenhuma tabela conhecida")
        base = chave_de_nome(aba) or f"aba_{len(descobertas) + 1}"
        nova, k = base, 2
        while nova in conhecidas or nova in usadas:
            nova, k = f"{base}_{k}", k + 1
        usadas[nova] = aba
        descobertas.append(AbaDescoberta(
            aba, nova, False, f"F{primeiro_fid_novo() + n_novas}",
            nome_de_aba(aba), motivo, n, ano_matriz, variaveis, base_saida_de_aba(aba)))
        n_novas += 1
    return descobertas


def _ordem(d: AbaDescoberta) -> tuple[int, int]:
    """Conhecidas na ordem canônica; novas depois, na ordem do dicionário."""
    if d.conhecida and d.posicao_canonica is not None:
        return (d.posicao_canonica, 0)
    ordem = chaves()
    if d.conhecida and d.chave in ordem:
        return (ordem.index(d.chave), 0)
    return (len(ordem) + 1_000, int(d.fid[1:]))


def ler_dicionario(fonte: Path | bytes) -> dict[str, TabelaDicionario]:
    """Todas as tabelas do dicionário: as conhecidas na ordem canônica, as novas depois.

    `fonte`: caminho, `bytes` ou file-like. Abas que não são tabela são avisadas
    e ignoradas; tabelas novas, avisadas.
    """
    import openpyxl

    if isinstance(fonte, (bytes, bytearray, memoryview)):
        fonte = io.BytesIO(bytes(fonte))
    wb = openpyxl.load_workbook(fonte, data_only=True)
    tabelas: dict[str, TabelaDicionario] = {}
    for d in tabelas_em_ordem(_registrar(descobrir_abas(wb))):
        tabela = ler_aba(d.chave, wb[d.aba])
        tabela.fid, tabela.rotulo, tabela.base_saida = d.fid, d.rotulo, d.base_saida
        tabelas[d.chave] = tabela
    return tabelas


def _registrar(descobertas: list[AbaDescoberta]) -> list[AbaDescoberta]:
    for d in descobertas:
        if d.chave is None:
            log.warning('Aba "%s" do dicionário ignorada: %s.', d.aba.strip(), d.motivo)
        elif not d.conhecida:
            log.warning('Aba "%s" do dicionário (%s) vira a tabela nova "%s" (%s, %s): sem '
                        "questionário nem seções do Caderno associados. Se ela equivale a uma "
                        "tabela conhecida, acrescente um apelido em config/tabelas.toml (ou use "
                        "o Assistente de nova edição).",
                        d.aba.strip(), d.motivo, d.chave, d.rotulo, d.fid)
        elif d.motivo.startswith("equivale"):
            log.info('  Aba "%s" tratada como %s (%s): %s.', d.aba.strip(), d.rotulo, d.fid, d.motivo)
    return descobertas


def abas_do_dicionario(fonte) -> list[AbaDescoberta] | None:
    """`descobrir_abas` sobre caminho, `bytes` ou file-like. Ilegível → None."""
    import openpyxl

    if isinstance(fonte, (bytes, bytearray, memoryview)):
        fonte = io.BytesIO(bytes(fonte))
    try:
        # data_only: no dicionário de 2023 a coluna "N" é fórmula (=A10+1).
        wb = openpyxl.load_workbook(fonte, read_only=True, data_only=True)
    except Exception:
        return None
    try:
        return descobrir_abas(wb)
    finally:
        wb.close()


def tabelas_em_ordem(abas: list[AbaDescoberta]) -> list[AbaDescoberta]:
    """Só as abas que são tabela, na ordem de `ler_dicionario`."""
    return sorted((d for d in abas if d.chave), key=_ordem)


def pesquisa_do_dicionario(fonte) -> str:
    """`EDUCACAO_SUPERIOR` se o dicionário tem uma variável de
    `textos.variaveis_educacao_superior` (ex.: CO_IES); senão `ESCOLAR`.
    Para quando o nome do arquivo não diz a pesquisa. Ilegível → `ESCOLAR`."""
    import openpyxl

    marcadores = set(ativa().textos.variaveis_educacao_superior)
    if isinstance(fonte, (bytes, bytearray, memoryview)):
        fonte = io.BytesIO(bytes(fonte))
    try:
        wb = openpyxl.load_workbook(fonte, read_only=True, data_only=True)
    except Exception:
        return ESCOLAR
    try:
        for ws in wb.worksheets:
            ws.reset_dimensions()
            for linha in ws.iter_rows(values_only=True):
                if any(isinstance(v, str) and v.strip() in marcadores for v in linha):
                    return EDUCACAO_SUPERIOR
    finally:
        wb.close()
    return ESCOLAR


def detectar_pesquisa_dos_insumos(dicionario, nomes=()) -> str:
    """A pesquisa pelos nomes (do dicionário, se for caminho, e de `nomes`) e,
    se eles não disserem que é a Educação Superior, pelo conteúdo do dicionário."""
    candidatos = [*([dicionario] if isinstance(dicionario, (str, Path)) else []), *nomes]
    if detectar_pesquisa(candidatos) == EDUCACAO_SUPERIOR:
        return EDUCACAO_SUPERIOR
    return pesquisa_do_dicionario(dicionario)


def tabelas_do_dicionario(fonte) -> list[str]:
    """Chaves das tabelas do dicionário, na ordem de `ler_dicionario`. Ilegível → []."""
    return [d.chave for d in tabelas_em_ordem(abas_do_dicionario(fonte) or [])]
