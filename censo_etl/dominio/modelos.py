"""O que se lê do Dicionário de Variáveis: variáveis e tabelas.

Ficam aqui, e não no leitor do `.xlsx`, porque o casamento, o JSON, o
censo.html e as ferramentas de `.sav` trabalham sobre eles sem precisar saber
de onde vieram.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Variavel:
    """Uma linha de variável do dicionário, como veio da planilha."""
    ordem: int
    nome: str
    descricao: str
    tipo: str                               # "Num", "Char" ou "Data"
    tamanho: int | float | None             # como veio da planilha
    rotulos_valor: dict = field(default_factory=dict)   # código → rótulo
    notas_aplicabilidade: list[str] = field(default_factory=list)
    anos_coleta: dict[str, str | None] = field(default_factory=dict)  # "2025" → "s"/"n"
    notas: str | None = None
    # O que só a saída completa usa (dicionario.saida_completa; D18), menos a
    # observação, que só existe no dicionário da Educação Superior e sempre vai.
    observacao: str | None = None           # coluna "Observação"
    # Cores da legenda da aba que pintam a linha: "Variável nova",
    # "Alteração de nomenclatura ou metodologia de cálculo (em 2025)"…
    destaques: list[str] = field(default_factory=list)
    # Texto em células da linha fora de todas as colunas conhecidas.
    notas_fora_das_colunas: list[str] = field(default_factory=list)


@dataclass
class DiagnosticoAba:
    """O que a leitura de uma aba estranhou, em forma estruturada (os mesmos
    fatos de `TabelaDicionario.alertas`, para o assistente de nova edição)."""
    # coluna → texto que estava no cabeçalho na posição usada como plano B
    colunas_por_posicao: dict[str, str] = field(default_factory=dict)
    tipos_desconhecidos: list[str] = field(default_factory=list)
    # (variável, linha da célula de categoria que parece código em outra notação)
    categorias_suspeitas: list[tuple[str, str]] = field(default_factory=list)
    nomes_repetidos: list[str] = field(default_factory=list)


@dataclass
class TabelaDicionario:
    """Uma aba do dicionário que é tabela: variáveis, ano e identidade (fid, nome)."""
    chave: str
    titulo: str
    variaveis: list[Variavel]
    ano_dicionario: str | None   # última coluna de "Coleta por ano"
    aba: str = ""                # nome da aba como está na planilha
    alertas: list[str] = field(default_factory=list)   # verificações de plausibilidade
    # Postos por `ler_dicionario`; None numa TabelaDicionario montada à mão,
    # que então usa o registro (config/tabelas.toml).
    fid: str | None = None
    rotulo: str | None = None        # nome da tabela: o nome da aba (`nome_de_aba`)
    base_saida: str | None = None    # o mesmo, para os arquivos (`edicao.base_saida_de_aba`)
    diagnostico: DiagnosticoAba = field(default_factory=DiagnosticoAba)
    # Qual censo publicou o dicionário (`edicao.detectar_pesquisa`): decide o
    # texto de var_universe. Posto pelo pipeline.
    pesquisa: str = "escolar"
    # Gravar tudo o que o dicionário traz (dicionario.saida_completa; D18).
    # Posto pelo pipeline.
    saida_completa: bool = False
    # Da aba, fora das linhas de variável (só a saída completa usa):
    titulos: list[str] = field(default_factory=list)       # todos, o 1º é `titulo`
    legenda: list[str] = field(default_factory=list)       # rótulos da legenda de cores
    notas_tabela: list[str] = field(default_factory=list)  # rodapé e linhas soltas, na ordem
