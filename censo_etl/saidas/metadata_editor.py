"""JSON de importação do World Bank Metadata Editor (DDI-CodeBook 2.5).

Um arquivo por tabela: `{"datafile": {...}, "variables": [...]}`, com os 35
campos por variável na ordem abaixo. A procedência de cada campo está em
docs/especificacao.md; textos fixos em config/textos.toml e convenções de
estatística em config/formato.toml.

`montar_payload` / `serializar_json` não tocam em disco: a interface regera o
JSON em memória depois de uma revisão de casamentos (`analise.revisao`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from censo_etl.configuracao import ativa
from censo_etl.dominio.edicao import nome_saida_json, nome_saida_sav
from censo_etl.dominio.modelos import TabelaDicionario, Variavel
from censo_etl.dominio.tabelas import por_chave
from censo_etl.enriquecimento import formato
from censo_etl.enriquecimento.casamento import rotulo_conceito
from censo_etl.enriquecimento.valores_especiais import descrever_imputacao, separar_codigos_especiais

_PREFIXO_RE = re.compile(r"^([A-Z]+)_")


@dataclass
class EnriquecimentoVariavel:
    """O que as fontes opcionais acrescentam a uma variável."""
    questao: str = ""                    # var_qstn_qstnlit
    caderno: dict | None = None          # {var_txt?, var_destaque?, var_qstn_ivuinstr?}
    conceito: dict | None = None         # conceito casado (var_concept)


def universo_publicacao(ano: str | int | None, pesquisa: str = "escolar") -> str:
    """`var_universe`: a população, igual em todas as tabelas da edição (D5).

    Censo Escolar: escolas de educação básica; Censo da Educação Superior
    (`pesquisa="educacao_superior"`): instituições de educação superior,
    públicas e privadas."""
    textos = ativa().textos
    if pesquisa == "educacao_superior":
        modelo, sem_ano = textos.universo_educacao_superior, textos.universo_educacao_superior_sem_ano
    else:
        modelo, sem_ano = textos.universo, textos.universo_sem_ano
    return modelo.format(ano=ano) if ano else sem_ano


def anos_coletados(var: Variavel) -> str:
    """"Coletado em 2025" ou "Coletado em: 2019–2025" (anos marcados "s")."""
    anos = sorted(ano for ano, valor in var.anos_coleta.items() if valor == "s")
    if not anos:
        return ""
    textos = ativa().textos
    if len(anos) == 1:
        return textos.coletado_um_ano.format(ano=anos[0])
    return textos.coletado_intervalo.format(inicio=anos[0], fim=anos[-1])


def nota_descontinuada(var: Variavel, ano_dicionario: str | None) -> str:
    """"n" na coluna do ano do dicionário = descontinuada naquele ano.

    Critério literal, decidido em reunião (docs/decisoes.md D4): vale também
    para variáveis com "n" em todos os anos.
    """
    if ano_dicionario and var.anos_coleta.get(ano_dicionario) == "n":
        return ativa().textos.descontinuada.format(ano=ano_dicionario)
    return ""


def opcoes_estatisticas(var: Variavel) -> dict:
    """`sum_stats_options`. Sem pesos: o Censo é enumeração completa (D10).

    Só categorias REAIS tornam a variável categórica — códigos especiais não
    contam (senão os CNPJ, cuja única "categoria" é "Sem declaração", pediriam
    frequência de 200 mil valores).
    """
    cfg = ativa().formato
    opcoes = {
        "wgt": False, "freq": False, "missing": True, "vald": True,
        "min": False, "max": False, "mean": False, "mean_wgt": False,
        "stdev": False, "stdev_wgt": False,
    }
    continua = {"min": True, "max": True, "mean": True, "stdev": True}
    m = _PREFIXO_RE.match(var.nome)
    prefixo = m.group(1) if m else ""
    categorias_reais, _ = separar_codigos_especiais(var.rotulos_valor)

    if var.tipo == "Data":
        opcoes.update(min=True, max=True)
    elif var.nome in cfg.nomes_identificador:
        pass
    elif var.nome in cfg.nomes_continuos or prefixo in cfg.prefixos_continuos:
        opcoes.update(continua)
    elif categorias_reais:
        opcoes["freq"] = True
    elif var.tipo == "Num" and prefixo not in cfg.prefixos_identificador:
        opcoes.update(continua)
    return opcoes


def formato_declarado(var: Variavel) -> dict:
    """`var_format` da variável: `A{n}` para texto e data, `F{w}.{d}` para número."""
    if var.tipo in ("Char", "Data"):
        return {
            "type": "character", "schema": "other", "readstat_type": "string",
            "data_format": f"A{int(var.tamanho) if var.tamanho else 1}",
            "is_date": var.tipo == "Data",
        }
    return {
        "type": "numeric", "schema": "other", "readstat_type": "double",
        "data_format": formato.formato_numerico(var.tipo, var.nome, var.tamanho),
        "is_date": False,
    }


def _juntar(*partes: str) -> str:
    return "\n".join(p for p in partes if p).strip()


def montar_variavel(
    var: Variavel,
    indice: int,
    fid: str,
    universo: str,
    ano_dicionario: str | None,
    extra: EnriquecimentoVariavel | None = None,
) -> dict:
    """Os 35 campos de uma variável, na ordem do Metadata Editor."""
    extra = extra or EnriquecimentoVariavel()
    caderno = extra.caderno or {}
    _, especiais = separar_codigos_especiais(var.rotulos_valor)
    opcoes = opcoes_estatisticas(var)
    intervalo = "contin" if opcoes["mean"] else "discrete"
    var_format = formato_declarado(var)
    titulo_conceito = rotulo_conceito((extra.conceito or {}).get("conceito", ""))

    return {
        "uid":                  str(indice),
        "sid":                  fid.replace("F", ""),
        "fid":                  fid,
        "vid":                  f"V{indice}",
        "name":                 var.nome,
        "labl":                 var.descricao,
        "sort_order":           str(indice - 1),
        "var_intrvl":           intervalo,
        "loc_width":            formato.largura(var.tamanho),
        # Códigos especiais: declarados como inválidos, mas o rótulo é mantido
        # em var_catgry_labels — quem lê o metadado precisa saber o que 88888 é.
        "var_invalrng":         {"values": [str(c) for c in sorted(especiais)]},
        "var_valrng":           {"range": {"UNITS": "REAL", "count": 0, "min": "", "max": ""}},
        "var_sumstat":          [],
        "var_catgry":           [],
        "var_catgry_labels":    [{"value": str(c), "labl": t} for c, t in sorted(var.rotulos_valor.items())],
        "var_format":           var_format,
        "var_format_original":  var_format,
        "file_id":              fid,
        "interval_type":        intervalo,
        "sum_stats_options":    opcoes,
        "var_concept":          [[{"concept": titulo_conceito, "vocab": "", "vocabURI": ""}]]
                                if titulo_conceito else [[]],
        "var_wgt_id":           "",
        "var_universe":         universo,
        "var_txt":              caderno.get("var_txt") or var.descricao,
        "var_security":         "",
        # Para quem ANALISA: notas do dicionário, anos de coleta, descontinuidade (D3).
        "var_notes":            _juntar(var.notas or "", anos_coletados(var),
                                        nota_descontinuada(var, ano_dicionario)),
        "var_respunit":         "",
        "var_qstn_preqtxt":     "",
        "var_qstn_qstnlit":     extra.questao,
        "var_qstn_postqtxt":    "",
        "var_forward":          "",
        "var_backward":         "",
        # Para quem PREENCHE: orientação e destaques do Caderno (D3).
        "var_qstn_ivuinstr":    _juntar(caderno.get("var_qstn_ivuinstr") or "",
                                        caderno.get("var_destaque") or ""),
        "var_codinstr":         "",
        "var_imputation":       descrever_imputacao(especiais),
        "var_derivation":       "",
    }


def fid_da_tabela(tabela: TabelaDicionario) -> str:
    """O que `ler_dicionario` atribuiu; numa tabela montada à mão, o do registro."""
    return tabela.fid or por_chave()[tabela.chave].fid


def montar_datafile(tabela: TabelaDicionario, ano: str | None) -> dict:
    """Cabeçalho do JSON. `file_name` declara o `.sav` a que o metadado se refere
    (é por ele que o Metadata Editor os amarra); `case_count` sai 0 porque os
    microdados não são lidos (D8)."""
    fid = fid_da_tabela(tabela)
    return {
        "file_id":    fid,
        "fid":        fid,
        "file_name":  nome_saida_sav(tabela.chave, ano, tabela.base_saida),
        "labl":       tabela.titulo,
        "var_count":  len(tabela.variaveis),
        "case_count": 0,
    }


def montar_payload(
    tabela: TabelaDicionario,
    ano: str | None,
    enriquecimento: dict[str, EnriquecimentoVariavel],
) -> dict:
    """O JSON inteiro de uma tabela (`datafile` + `variables`), em memória."""
    fid = fid_da_tabela(tabela)
    # O universo segue o ano do DICIONÁRIO, não o ano que nomeia a saída (D5).
    universo = universo_publicacao(tabela.ano_dicionario or ano, tabela.pesquisa)
    return {
        "datafile": montar_datafile(tabela, ano),
        "variables": [
            montar_variavel(v, i, fid, universo, tabela.ano_dicionario, enriquecimento.get(v.nome))
            for i, v in enumerate(tabela.variaveis, start=1)
        ],
    }


def serializar_json(payload: dict) -> bytes:
    """Os bytes exatos do arquivo: UTF-8, `ensure_ascii=False`, `indent=2`, sem quebra final."""
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def nome_json(tabela: TabelaDicionario, ano: str | None) -> str:
    """Nome do arquivo JSON da tabela na convenção de saída."""
    return nome_saida_json(tabela.chave, ano, tabela.base_saida)


def gravar_json(
    tabela: TabelaDicionario,
    pasta_saida: Path,
    ano: str | None,
    enriquecimento: dict[str, EnriquecimentoVariavel],
) -> Path:
    """Grava o JSON da tabela em `pasta_saida` e devolve o caminho."""
    pasta_saida.mkdir(parents=True, exist_ok=True)
    caminho = pasta_saida / nome_json(tabela, ano)
    caminho.write_bytes(serializar_json(montar_payload(tabela, ano, enriquecimento)))
    return caminho
