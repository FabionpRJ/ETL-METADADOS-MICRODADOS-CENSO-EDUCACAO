"""Comparação estrutural entre os dicionários de duas edições.

Responde "o que mudou do ano passado para cá?" antes de processar:

- abas que aparecem, somem ou foram renomeadas. Duas abas são a mesma tabela
  quando têm a mesma chave (a tabela conhecida, ou a mesma tabela nova) ou,
  se não, quando os conjuntos de variáveis se parecem (Jaccard ≥ 0,5);
- variáveis novas, removidas, alteradas (tipo, tamanho, descrição,
  categorias) e descontinuadas pela matriz "Coleta por ano".

Não decide nada: é insumo para o Assistente de nova edição e para quem revisa.
Lê os dois dicionários com a configuração ativa.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

from censo_etl import configuracao
from censo_etl.dominio.modelos import TabelaDicionario, Variavel
from censo_etl.leitores.dicionario import detectar_pesquisa_dos_insumos, ler_dicionario

LIMIAR_RENOMEADA = 0.5

NOVA, REMOVIDA, ALTERADA, DESCONTINUADA = "nova", "removida", "alterada", "descontinuada"
ROTULO_MUDANCA = {NOVA: "Variável nova", REMOVIDA: "Variável removida",
                  ALTERADA: "Variável alterada", DESCONTINUADA: "Descontinuada na edição nova"}
_PLURAL = {NOVA: "nova(s)", REMOVIDA: "removida(s)", ALTERADA: "alterada(s)", DESCONTINUADA: "descontinuada(s)"}


@dataclass
class ParTabelas:
    """Uma tabela nas duas edições (uma das abas pode faltar)."""
    aba_antiga: str | None
    aba_nova: str | None
    rotulo: str
    como: str                    # por que as duas abas são a mesma tabela
    similaridade: float | None = None   # Jaccard dos nomes de variáveis
    n_antigas: int = 0
    n_novas: int = 0

    @property
    def situacao(self) -> str:
        if self.aba_antiga is None:
            return "tabela nova"
        if self.aba_nova is None:
            return "tabela removida"
        return "renomeada" if self.aba_antiga.strip() != self.aba_nova.strip() else "mesma aba"


@dataclass
class DiferencaVariavel:
    """Uma variável que entrou, saiu, mudou ou foi descontinuada."""
    tabela: str
    variavel: str
    mudanca: str                  # NOVA, REMOVIDA, ALTERADA, DESCONTINUADA
    detalhe: str = ""


@dataclass
class ComparacaoEdicoes:
    """Resultado da comparação: pares de tabelas e diferenças por variável."""
    ano_antigo: str | None
    ano_novo: str | None
    pares: list[ParTabelas] = field(default_factory=list)
    diferencas: list[DiferencaVariavel] = field(default_factory=list)

    def contagem(self, tabela: str) -> dict[str, int]:
        """`{mudança: quantidade}` das variáveis de uma tabela."""
        contagem = dict.fromkeys(ROTULO_MUDANCA, 0)
        for d in self.diferencas:
            if d.tabela == tabela:
                contagem[d.mudanca] += 1
        return contagem

    def como_texto(self) -> str:
        linhas = [f"Edição antiga: {self.ano_antigo or '?'}  →  edição nova: {self.ano_novo or '?'}", ""]
        for par in self.pares:
            c = self.contagem(par.rotulo)
            sim = f", {par.similaridade:.0%} das variáveis em comum" if par.similaridade is not None else ""
            linhas.append(f"{par.rotulo}: {par.situacao} ({par.como}{sim}) — "
                          f"{par.n_antigas} → {par.n_novas} variáveis; "
                          + (", ".join(f"{n} {_PLURAL[m]}" for m, n in c.items() if n) or "sem mudanças"))
            for d in self.diferencas:
                if d.tabela == par.rotulo:
                    linhas.append(f"    {ROTULO_MUDANCA[d.mudanca]:30} {d.variavel}"
                                  + (f" — {d.detalhe}" if d.detalhe else ""))
        return "\n".join(linhas)

    def csv_bytes(self) -> bytes:
        """`;`, utf-8-sig (Excel pt-BR), uma linha por diferença."""
        texto = io.StringIO(newline="")
        w = csv.writer(texto, delimiter=";")
        w.writerow(["tabela", "variavel", "mudanca", "detalhe"])
        for d in self.diferencas:
            w.writerow([d.tabela, d.variavel, ROTULO_MUDANCA[d.mudanca], d.detalhe])
        return texto.getvalue().encode("utf-8-sig")


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def _ano(tabelas: dict[str, TabelaDicionario]) -> str | None:
    anos = [t.ano_dicionario for t in tabelas.values() if t.ano_dicionario]
    return max(anos) if anos else None


def parear_tabelas(antigas: dict[str, TabelaDicionario], novas: dict[str, TabelaDicionario]
                   ) -> list[tuple[TabelaDicionario | None, TabelaDicionario | None, str, float | None]]:
    """Pares (antiga, nova, como, similaridade), na ordem das tabelas novas."""
    pares = []
    sobra_antigas = dict(antigas)
    for chave, nova in novas.items():
        if chave in sobra_antigas:
            antiga = sobra_antigas.pop(chave)
            pares.append((antiga, nova, "mesma tabela", _jaccard(_nomes(antiga), _nomes(nova))))
    sobra_novas = {c: t for c, t in novas.items() if c not in antigas}
    for nova in sobra_novas.values():
        candidatas = sorted(((_jaccard(_nomes(a), _nomes(nova)), c) for c, a in sobra_antigas.items()),
                            reverse=True)
        if candidatas and candidatas[0][0] >= LIMIAR_RENOMEADA:
            sim, c = candidatas[0]
            pares.append((sobra_antigas.pop(c), nova, "variáveis em comum", sim))
        else:
            pares.append((None, nova, "sem correspondente na edição antiga", None))
    pares += [(antiga, None, "sem correspondente na edição nova", None) for antiga in sobra_antigas.values()]
    return pares


def _nomes(tabela: TabelaDicionario) -> set[str]:
    return {v.nome.upper() for v in tabela.variaveis}


def _alteracoes(antiga: Variavel, nova: Variavel) -> list[str]:
    mudou = []
    if antiga.tipo != nova.tipo:
        mudou.append(f"tipo {antiga.tipo} → {nova.tipo}")
    if antiga.tamanho != nova.tamanho:
        mudou.append(f"tamanho {antiga.tamanho} → {nova.tamanho}")
    if " ".join(antiga.descricao.split()).lower() != " ".join(nova.descricao.split()).lower():
        mudou.append("descrição")
    if (antiga.observacao or "") != (nova.observacao or ""):
        mudou.append("observação")
    if antiga.rotulos_valor != nova.rotulos_valor:
        a, n = set(antiga.rotulos_valor), set(nova.rotulos_valor)
        partes = []
        if n - a:
            partes.append(f"+{len(n - a)} código(s)")
        if a - n:
            partes.append(f"−{len(a - n)} código(s)")
        if not partes:
            partes.append("rótulos")
        mudou.append("categorias (" + ", ".join(partes) + ")")
    return mudou


def comparar_tabelas(rotulo: str, antiga: TabelaDicionario, nova: TabelaDicionario,
                     ano_antigo: str | None, ano_novo: str | None) -> list[DiferencaVariavel]:
    """Diferenças entre as variáveis de uma tabela nas duas edições."""
    por_nome_antiga = {v.nome.upper(): v for v in antiga.variaveis}
    por_nome_nova = {v.nome.upper(): v for v in nova.variaveis}
    diferencas = []
    for nome, v in por_nome_nova.items():
        anterior = por_nome_antiga.get(nome)
        if anterior is None:
            diferencas.append(DiferencaVariavel(rotulo, v.nome, NOVA, v.descricao))
            continue
        if mudou := _alteracoes(anterior, v):
            diferencas.append(DiferencaVariavel(rotulo, v.nome, ALTERADA, "; ".join(mudou)))
        if (ano_novo and v.anos_coleta.get(ano_novo) == "n"
                and (not ano_antigo or anterior.anos_coleta.get(ano_antigo) != "n")):
            diferencas.append(DiferencaVariavel(rotulo, v.nome, DESCONTINUADA,
                                                f'"n" em {ano_novo} na matriz "Coleta por ano"'))
    diferencas += [DiferencaVariavel(rotulo, v.nome, REMOVIDA, v.descricao)
                   for nome, v in por_nome_antiga.items() if nome not in por_nome_nova]
    return diferencas


def comparar(antigas: dict[str, TabelaDicionario], novas: dict[str, TabelaDicionario]) -> ComparacaoEdicoes:
    """Compara dois dicionários já lidos (`{chave: TabelaDicionario}`)."""
    ano_antigo, ano_novo = _ano(antigas), _ano(novas)
    comparacao = ComparacaoEdicoes(ano_antigo, ano_novo)
    for antiga, nova, como, sim in parear_tabelas(antigas, novas):
        base = nova or antiga
        rotulo = base.rotulo or base.chave
        comparacao.pares.append(ParTabelas(
            aba_antiga=antiga.aba if antiga else None, aba_nova=nova.aba if nova else None,
            rotulo=rotulo, como=como, similaridade=sim,
            n_antigas=len(antiga.variaveis) if antiga else 0, n_novas=len(nova.variaveis) if nova else 0))
        if antiga and nova:
            comparacao.diferencas += comparar_tabelas(rotulo, antiga, nova, ano_antigo, ano_novo)
        elif nova:
            comparacao.diferencas += [DiferencaVariavel(rotulo, v.nome, NOVA, v.descricao) for v in nova.variaveis]
        else:
            comparacao.diferencas += [DiferencaVariavel(rotulo, v.nome, REMOVIDA, v.descricao)
                                      for v in antiga.variaveis]
    return comparacao


def comparar_dicionarios(antigo: Path | bytes, novo: Path | bytes) -> ComparacaoEdicoes:
    """Lê os dois dicionários (caminho ou bytes) e compara, com o registro de
    tabelas da pesquisa do dicionário novo (Censo Escolar ou Educação Superior)."""
    cfg = configuracao.para_pesquisa(configuracao.ativa(), detectar_pesquisa_dos_insumos(novo))
    with configuracao.usar(cfg):
        return comparar(ler_dicionario(antigo), ler_dicionario(novo))
