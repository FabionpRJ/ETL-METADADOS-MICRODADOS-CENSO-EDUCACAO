# Referência dos módulos

> **Gerado automaticamente** por `scripts/gerar_referencia.py` a partir das
> docstrings do código. Não edite à mão: mude a docstring e rode
> `python scripts/gerar_referencia.py`. Um teste falha se este arquivo
> estiver desatualizado.

Para cada módulo: o que ele faz (a docstring) e o que ele expõe — funções e
classes públicas, com a assinatura e a primeira linha da docstring. Nomes
com `_` inicial são internos ao módulo e ficam de fora.

## Núcleo — `censo_etl/`

Sem Streamlit; usado pela interface, pela CLI e pelos testes.

### [`censo_etl/__init__.py`](../../censo_etl/__init__.py)

ETL de metadados do Censo Escolar e do Censo da Educação Superior (INEP) para o World Bank Metadata Editor.

Ponto de entrada da biblioteca: `censo_etl.pipeline.gerar_metadados`.
Especificação completa em docs/especificacao.md.

### [`censo_etl/__main__.py`](../../censo_etl/__main__.py)

Permite `python -m censo_etl`: repassa para `censo_etl.cli.main`.

### [`censo_etl/analise/__init__.py`](../../censo_etl/analise/__init__.py)

Análises sobre insumos e resultados: reconhecimento do pacote, comparação de edições,
assistente de nova edição, revisão de casamentos e indicadores de qualidade.

### [`censo_etl/analise/assistente.py`](../../censo_etl/analise/assistente.py)

Assistente de nova edição: pendências de um pacote e o perfil que as resolve.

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

Público:

- classe `Opcao` — Uma resposta possível para uma pendência, com o pedaço de perfil que ela gera.
- classe `Pendencia` — Algo que o ETL estranhou no pacote, com as opções e a sugestão.
- classe `DiagnosticoEdicao` — Pendências e avisos de um pacote, e o que é preciso para montar o perfil.
- `diagnosticar_pacote(caminho: Path) -> DiagnosticoEdicao` — Diagnóstico de um .zip do INEP ou de uma pasta já extraída.
- `diagnosticar_zip_enviado(arquivo) -> DiagnosticoEdicao | None` — Diagnóstico de um zip em memória (upload da interface). None se ilegível.
- `diagnosticar(nomes: dict[str, str] | list[str], dicionario: bytes | None, *, pacote: str | None=None, julgar_caderno: bool=True, primeira_linha=None) -> DiagnosticoEdicao` — Núcleo: `nomes` (internos → legíveis) e os bytes do dicionário.
- `montar_perfil(diag: DiagnosticoEdicao, escolhas: dict[str, str]) -> dict` — O perfil (dicionário TOML) das `escolhas` `{id da pendência: id da opção}`.
- `gerar_perfil(diag: DiagnosticoEdicao, escolhas: dict[str, str]) -> str` — Texto TOML do perfil, com cabeçalho explicativo, já validado (carrega sem erro).
- `diagnosticar_arquivos(dicionario: bytes, nome_dicionario: str, outros: list[str]) -> DiagnosticoEdicao` — Diagnóstico do modo "arquivos separados": o Caderno foi indicado à mão.

### [`censo_etl/analise/comparacao_edicoes.py`](../../censo_etl/analise/comparacao_edicoes.py)

Comparação estrutural entre os dicionários de duas edições.

Responde "o que mudou do ano passado para cá?" antes de processar:

- abas que aparecem, somem ou foram renomeadas. Duas abas são a mesma tabela
  quando têm a mesma chave (a tabela conhecida, ou a mesma tabela nova) ou,
  se não, quando os conjuntos de variáveis se parecem (Jaccard ≥ 0,5);
- variáveis novas, removidas, alteradas (tipo, tamanho, descrição,
  categorias) e descontinuadas pela matriz "Coleta por ano".

Não decide nada: é insumo para o Assistente de nova edição e para quem revisa.
Lê os dois dicionários com a configuração ativa.

Público:

- classe `ParTabelas` — Uma tabela nas duas edições (uma das abas pode faltar).
- classe `DiferencaVariavel` — Uma variável que entrou, saiu, mudou ou foi descontinuada.
- classe `ComparacaoEdicoes` — Resultado da comparação: pares de tabelas e diferenças por variável.
  - `contagem(self, tabela: str) -> dict[str, int]` — `{mudança: quantidade}` das variáveis de uma tabela.
  - `csv_bytes(self) -> bytes` — `;`, utf-8-sig (Excel pt-BR), uma linha por diferença.
- `parear_tabelas(antigas: dict[str, TabelaDicionario], novas: dict[str, TabelaDicionario]) -> list[tuple[TabelaDicionario | None, TabelaDicionario | None, str, float | None]]` — Pares (antiga, nova, como, similaridade), na ordem das tabelas novas.
- `comparar_tabelas(rotulo: str, antiga: TabelaDicionario, nova: TabelaDicionario, ano_antigo: str | None, ano_novo: str | None) -> list[DiferencaVariavel]` — Diferenças entre as variáveis de uma tabela nas duas edições.
- `comparar(antigas: dict[str, TabelaDicionario], novas: dict[str, TabelaDicionario]) -> ComparacaoEdicoes` — Compara dois dicionários já lidos (`{chave: TabelaDicionario}`).
- `comparar_dicionarios(antigo: Path | bytes, novo: Path | bytes) -> ComparacaoEdicoes` — Lê os dois dicionários (caminho ou bytes) e compara, com o registro de tabelas da pesquisa do dicionário novo (Censo Escolar ou Educação Superior).

### [`censo_etl/analise/qualidade.py`](../../censo_etl/analise/qualidade.py)

Indicadores de qualidade de um processamento, para a tela "Explorar resultado".

Por tabela: quantas variáveis receberam cada metadado semântico. Por variável:
o que cada fonte deu e com que pontuação, para filtrar o que merece revisão
("sem conceito", "casamento abaixo de X", "tem valor especial").

Só lê o `ResultadoExecucao` em memória; não toca em disco.

Público:

- classe `QualidadeTabela` — Quantas variáveis de uma tabela receberam cada metadado semântico.
- `qualidade(resultado: ResultadoExecucao) -> list[QualidadeTabela]` — Indicadores por tabela de um processamento.
- `linhas_variaveis(resultado: ResultadoExecucao) -> list[dict]` — Uma linha por variável de todas as tabelas processadas, com a origem e a pontuação de cada metadado semântico (pontuação None = sem casamento).
- `menor_pontuacao(linha: dict) -> float | None` — A pior pontuação entre os casamentos da variável (None se não teve nenhum).
- `json_da_variavel(resultado: ResultadoExecucao, tabela: str, variavel: str) -> dict | None` — O objeto da variável como sai no JSON de importação.

### [`censo_etl/analise/reconhecimento.py`](../../censo_etl/analise/reconhecimento.py)

Relatório de reconhecimento de um pacote de insumos, antes de processar.

Diz o que cada arquivo e cada aba do dicionário viraram e, principalmente, o
que ficou de fora e por quê. É o instrumento para conferir um pacote de um
ano novo: a interface o mostra antes do botão Processar, e a CLI o imprime
com `python -m censo_etl reconhecer`.

Lê só os nomes dos arquivos, o dicionário e a 1ª linha de cada CSV, que é
conferida com as variáveis do dicionário. PDFs não são abertos, então um
Caderno que só se reconhece pelo texto da 1ª página aparece aqui como
"não encontrado pelo nome" e é procurado de novo no processamento.

Público:

- classe `Item` — Um arquivo ou aba do pacote, o que virou e por quê.
  - `folga(self) -> float | None` — Distância ao limiar: perto de 0 é uma decisão "por pouco".
- classe `Reconhecimento` — Relatório de reconhecimento: itens, ano detectado, alertas e notas.
- `reconhecer_zip(arquivo, abas: list[AbaDescoberta] | None=None) -> Reconhecimento | None` — Relatório de um .zip (caminho ou file-like). None se o zip for ilegível.
- `reconhecer_pasta(raiz: Path, abas: list[AbaDescoberta] | None=None) -> Reconhecimento` — Relatório de uma árvore de arquivos já extraída.
- `reconhecer_nomes(nomes: dict[str, str] | list[str], ler: Callable[[str], bytes | None], pacote: str | None=None, abas: list[AbaDescoberta] | None=None, *, julgar_caderno: bool=True, primeira_linha: Callable[[str], bytes | None] | None=None) -> Reconhecimento` — Núcleo do relatório.

### [`censo_etl/analise/revisao.py`](../../censo_etl/analise/revisao.py)

Revisão manual dos casamentos por similaridade, antes de publicar.

Depois de processar, quem revisa pode REJEITAR o que um casamento atribuiu a
uma variável: a pergunta literal, o conceito, a definição do Caderno ou a
orientação de preenchimento. Rejeitar só remove; nada é inventado no lugar.

As rejeições são aplicadas sobre o resultado em memória (`ResultadoTabela`
guarda a tabela lida e o enriquecimento), sem rodar o pipeline de novo, e
podem ser exportadas/importadas como um JSON pequeno para continuar depois.
Sem rejeição, nada muda: os artefatos são os do processamento.

Público:

- classe `Rejeicao` — Um campo de uma variável cujo casamento foi rejeitado na revisão.
- `aplicar(extra: EnriquecimentoVariavel, campos: set[str]) -> EnriquecimentoVariavel` — Cópia do enriquecimento sem os `campos` rejeitados.
- `regerar(resultado: ResultadoExecucao, rejeicoes: set[Rejeicao], censo_html: bytes | None=None) -> dict[str, bytes]` — `{nome do arquivo: bytes}` dos JSONs e do relatório com as rejeições aplicadas.
- `para_json(rejeicoes: set[Rejeicao], ano: str | None=None) -> bytes` — Arquivo de revisão para guardar e retomar depois.
- `de_json(conteudo: bytes) -> set[Rejeicao]` — Lê um arquivo de `para_json`. Erro de formato → ValueError com a causa.

### [`censo_etl/cache.py`](../../censo_etl/cache.py)

Caches da extração do Caderno, versionados por impressão digital das entradas.

Formato gravado: `{"_fingerprint": "<16 hex>", "dados": ...}`. Um cache só é
reaproveitado se foi gerado pelo mesmo PDF, pelo mesmo dicionário e no mesmo
formato; senão é refeito. (Invalidar por mera existência reaproveitava, numa
pasta fixa, os conceitos de outra edição.)

Público:

- `impressao_digital(caminho_pdf: Path | None, nomes_por_tabela: dict[str, list[str]] | None=None, configuracao: str='') -> str` — SHA-256 (16 hex) da versão do formato, dos bytes do PDF, dos nomes de variáveis e, se a configuração que afeta o casamento não for a padrão, da impressão dela (`configuracao`; vazio = padrão).
- `ler(caminho: Path, impressao: str)` — Os dados do cache, ou None se ausente, ilegível, antigo ou de outras entradas.
- `gravar(caminho: Path, impressao: str, dados) -> None` — Grava `dados` com a impressão digital no formato do cache.

### [`censo_etl/cli.py`](../../censo_etl/cli.py)

Linha de comando.

    python -m censo_etl reconhecer pacote.zip|pasta [--perfil perfil.toml]
    python -m censo_etl gerar [dicionario.xlsx] [pasta_saida] [pasta_questionarios] [caderno.pdf]
                              [--ano 2026] [--pesquisa educacao_superior] [--completo]
                              [--tabelas ...] [--perfil perfil.toml]
    python -m censo_etl comparar dicionario_antigo.xlsx dicionario_novo.xlsx [--csv saida.csv]
    python -m censo_etl assistente pacote.zip|pasta [--saida perfil.toml]
    python -m censo_etl configuracao [--ano 2026] [--pesquisa educacao_superior] [--perfil perfil.toml]
    python -m censo_etl criar-sav-vazio [pasta_json] [pasta_saida] [--tabelas ...]
    python -m censo_etl popular-sav [pasta_csv] [pasta_sav] [--modo {1,2}] [--tabelas ...]

`--perfil` aplica um perfil de edição (o arquivo que o Assistente de nova
edição gera) por cima da configuração padrão e de `config/edicoes/<ano>.toml`.
O material (Censo Escolar ou da Educação Superior) é identificado sozinho,
pelo conteúdo do dicionário e, se ele não disser, pelos nomes; cada comando
mostra "Material identificado: …". Ele escolhe o módulo que lê os PDFs
(`leitores/pdf/ceb` ou `leitores/pdf/ces`) e, na Educação Superior, aplica
`config/pesquisas/educacao_superior.toml` antes do perfil da edição.
`--pesquisa` só serve para forçar quando a identificação falhar.

Os scripts da raiz do ETL_1.0 (gerar_json_metadata_editor.py, criar_sav_vazio.py,
popular_sav.py) continuam aqui, com os mesmos argumentos.

Público:

- `criar_parser() -> argparse.ArgumentParser` — O `argparse` com todos os subcomandos.
- `main(argv: list[str] | None=None) -> int` — Ponto de entrada da CLI; converte `EntradaInvalida` em código de saída.

### [`censo_etl/configuracao/__init__.py`](../../censo_etl/configuracao/__init__.py)

Configuração do ETL: o conhecimento de domínio que muda entre edições.

Tudo o que, no ETL_1.0, era constante no código (tabelas conhecidas, palavras
de ruído, marcadores de valor especial, sinônimos de cabeçalho, limiares,
textos fixos) vem de `config/*.toml`, com perfis por edição por cima
(`carga.py`). A configuração padrão reproduz o 1.0 byte a byte.

Os módulos não recebem a configuração por parâmetro: leem a **ativa**, que é
a padrão até alguém fazer

    with usar(carregar(ano="2026")):
        gerar_metadados(...)

A ativa vive numa `ContextVar`, então cada sessão do Streamlit (uma thread por
execução de script) enxerga a sua, sem estado global compartilhado.

Público:

- `padrao() -> Configuracao` — A configuração de `config/*.toml`, sem perfil (lida uma vez por processo).
- `padrao_da_pesquisa(pesquisa: str) -> Configuracao` — O padrão com o perfil da `pesquisa` (o próprio padrão, para o Censo Escolar).
- `ativa() -> Configuracao` — A configuração em uso neste contexto (a padrão, se ninguém fez `usar`).
- `usar(configuracao: Configuracao | None)` — Torna `configuracao` a ativa dentro do bloco (None = não muda nada).
- `e_padrao(configuracao: Configuracao, *secoes: str) -> bool` — As `secoes` (todas, sem argumento) são iguais às do padrão?

### [`censo_etl/configuracao/carga.py`](../../censo_etl/configuracao/carga.py)

Leitura dos arquivos de configuração e aplicação dos perfis de edição.

Ordem de precedência (a de baixo sobrescreve a de cima):

1. `config/<seção>.toml` — o padrão (Censo Escolar), igual ao comportamento do ETL_1.0;
2. `config/pesquisas/<pesquisa>.toml` — perfil da pesquisa, quando não é o Censo
   Escolar (ex.: `educacao_superior.toml`). A seção `[tabelas]` dele SUBSTITUI o
   registro inteiro: as tabelas de outra pesquisa não são as do Censo Escolar;
3. `config/edicoes/<ano>.toml` — perfil da edição, se existir para o ano detectado;
4. perfis passados por quem chama (o arquivo enviado na interface, `--perfil` na CLI).

Num perfil, o nome da tabela TOML é a seção (`[identificacao]`,
`[tabelas.escola]`, `[dicionario.colunas.categoria]`). O que vem nele
SUBSTITUI o valor anterior; para ACRESCENTAR a uma lista ou tabela sem
repeti-la inteira, use a mesma chave sob `[acrescentar...]`:

    [acrescentar.tabelas.escola]
    apelidos = [["cadastro", "escolar"]]

Uma tabela que não existia (`[tabelas.avaliacao]`) é acrescentada no fim, com
todos os campos obrigatórios.

Público:

- `ler_toml(fonte: Path | str | bytes, nome: str='') -> dict` — TOML de um caminho, texto ou bytes, com o erro dizendo o arquivo e a linha.
- `ler_padrao(pasta: Path=PASTA_PADRAO) -> dict` — `{seção: conteúdo}` dos arquivos padrão.
- `aplicar_perfil(bruto: dict, perfil: dict, nome: str) -> None` — Aplica um perfil (já lido do TOML) sobre `bruto`, no lugar.
- `perfil_da_edicao(ano: str | None, pasta: Path=PASTA_PADRAO) -> Path | None` — `config/edicoes/<ano>.toml`, se existir.
- `perfil_da_pesquisa(pesquisa: str, pasta: Path=PASTA_PADRAO) -> Path | None` — `config/pesquisas/<pesquisa>.toml`, se existir (o Censo Escolar é o padrão, sem perfil).
- `aplicar_perfil_da_pesquisa(bruto: dict, perfil: dict, nome: str) -> None` — Como `aplicar_perfil`, mas `[tabelas]` troca o registro inteiro.
- `carregar(ano: str | None=None, perfis: list[tuple[str, bytes | str | Path]] | None=None, pasta: Path=PASTA_PADRAO, pesquisa: str=ESCOLAR) -> Configuracao` — Configuração do padrão + perfil da `pesquisa` + perfil da edição `ano` + `perfis` [(nome, conteúdo)].
- `para_pesquisa(cfg: Configuracao, pesquisa: str) -> Configuracao` — A mesma configuração (edição e perfis enviados) recarregada para `pesquisa`.

### [`censo_etl/configuracao/escrita.py`](../../censo_etl/configuracao/escrita.py)

Escrita de TOML para os perfis de edição gerados pelo assistente.

A biblioteca padrão só lê TOML (`tomllib`). O que o assistente grava é pouco
variado: tabelas aninhadas, textos, números, booleanos e listas (inclusive
listas de listas). Este escritor cobre só isso e o teste confere a volta por
`tomllib`.

Público:

- `para_toml(dados: dict, comentarios: dict[str, str] | None=None) -> str` — Texto TOML de `dados`. `comentarios[caminho]` vai acima da tabela `[caminho]`.

### [`censo_etl/configuracao/modelo.py`](../../censo_etl/configuracao/modelo.py)

Modelo tipado da configuração e a validação que o monta a partir do TOML.

Cada seção dos arquivos de `config/` vira uma dataclass imutável. A validação
recusa chave desconhecida (pega erro de digitação), tipo errado, `fid`
repetido, limiar fora de [0, 1] e expressão regular inválida, sempre dizendo
o arquivo e a chave. Não lê disco: recebe o dicionário já mesclado por
`carga.py`.

Público:

- classe `ConfiguracaoInvalida` — Arquivo de configuração (padrão ou perfil de edição) com erro.
- classe `TabelaConhecida` — Tratamento próprio de uma tabela que já conhecemos (config/tabelas.toml).
  - `assinatura_questionario(self) -> frozenset[str]` — A primeira assinatura de questionário (a única, na configuração padrão).
- classe `Identificacao` — config/identificacao.toml: ruído, limiares e pesos da identificação pelo nome.
- classe `RegraColuna` — Como reconhecer uma coluna do dicionário pelo texto normalizado do cabeçalho.
- classe `LeituraDicionario` — config/dicionario.toml: como ler as abas do Dicionário de Variáveis.
- classe `ValoresEspeciais` — config/valores_especiais.toml: marcadores e frases dos códigos especiais.
- classe `Casamento` — config/casamento.toml: limiares e regras de pontuação dos casamentos.
- classe `Formato` — config/formato.toml: largura, decimais e convenções de estatísticas.
- classe `ModoCensoHtml` — Um botão de modo do censo.html: a chave do bloco de dados e o rótulo.
- classe `TextosCensoHtml` — [textos.censo_html]: títulos e textos do censo.html de cada pesquisa (D20).
- classe `Textos` — config/textos.toml: textos fixos gravados nos metadados.
- classe `Configuracao` — A configuração inteira, imutável, com índices derivados memorizados.
  - `primeiro_fid_novo(self) -> int` — fid das tabelas novas: F7, F8, … (depois do maior fid conhecido).
  - `assinaturas_com_apelidos(self) -> tuple[tuple[str, frozenset[str]], ...]` — Assinatura principal e apelidos de outras publicações, para abas e CSVs.
  - `assinaturas_questionario(self) -> tuple[tuple[str, frozenset[str]], ...]` — Pares (tabela, assinatura de PDF); uma tabela pode ter vários.
  - `impressao(self, *secoes: str) -> str` — SHA-256 (16 hex) das seções pedidas (todas, sem argumento).
- `montar(bruto: dict, origens: tuple[str, ...]=(), **como_carregada) -> Configuracao` — `Configuracao` a partir do dicionário mesclado `{arquivo: conteúdo}`.

### [`censo_etl/dominio/__init__.py`](../../censo_etl/dominio/__init__.py)

Domínio: modelos do dicionário, registro de tabelas conhecidas, ano da edição e nomes de saída.

### [`censo_etl/dominio/edicao.py`](../../censo_etl/dominio/edicao.py)

Ano da edição e nomes dos artefatos de saída.

A saída segue a convenção da publicação do INEP, qualquer que seja o formato
do insumo:

    ceb2025_microdados_tabela_de_gestor_import_metadata_editor.json
    └┬┘└─┬┘ └────┬───┘ └───────┬───────┘
     │   │       │             └─ nome da aba do dicionário ("Tabela_de_Gestor");
     │   │       │                numa tabela montada à mão, Tabela.base_saida
     │   │       └─ fixo
     │   └─ ano da edição (vazio se não determinado — nunca inventado)
     └─ prefixo da edição (config/textos.toml, `prefixo_edicao`)

Público:

- `detectar_pesquisa(nomes) -> str` — `EDUCACAO_SUPERIOR` se algum nome (dicionário, zip…) traz um marcador de `textos.marcadores_educacao_superior`; senão `ESCOLAR`.
- `prefixo_edicao(ano: str | int | None) -> str` — `ceb2025_`, ou `ceb_` sem ano.
- `base_saida_de_aba(aba: str) -> str | None` — Nome da aba em forma de arquivo: "Tabela_de_Matrícula" → "tabela_de_matricula", "Cadastro Escolas" → "cadastro_escolas". Sem o "microdados_" inicial, que o nome de saída já tem.
- `nome_saida(tabela: str, ano: str | int | None, base: str | None=None) -> str` — Nome-base do artefato de uma tabela, ex. `ceb2025_microdados_tabela_de_gestor`.
- `nome_saida_json(tabela: str, ano: str | int | None, base: str | None=None) -> str` — Nome do JSON de importação de uma tabela.
- `nome_saida_sav(tabela: str, ano: str | int | None, base: str | None=None) -> str` — Nome do `.sav` que o JSON declara em `datafile.file_name`.
- `nome_censo_html(ano: str | int | None) -> str` — `ceb<ano>_censo.html`.
- `nome_relatorio(ano: str | int | None) -> str` — `ceb<ano>_relatorio_casamento.csv`.
- `ano_de_texto(texto: str) -> str | None` — Último ano plausível no texto.
- `ano_do_csv(caminho: Path) -> str | None` — Valor de `NU_ANO_CENSO` (ou coluna com `ANO_CENSO`) na 1ª linha de dados.
- `detectar_ano_censo(pasta_csv: Path | None=None, nomes_extra=None) -> str | None` — Ano da edição, na ordem: `NU_ANO_CENSO` nos dados → nome dos CSVs → `nomes_extra`. Entre vários candidatos vence o mais frequente; sem nenhum, None.
- `detectar_ano_em_cascata(dicionario: Path, outros_nomes) -> str | None` — O dicionário decide sozinho; os demais insumos só entram se ele não tiver ano.

### [`censo_etl/dominio/modelos.py`](../../censo_etl/dominio/modelos.py)

O que se lê do Dicionário de Variáveis: variáveis e tabelas.

Ficam aqui, e não no leitor do `.xlsx`, porque o casamento, o JSON, o
censo.html e as ferramentas de `.sav` trabalham sobre eles sem precisar saber
de onde vieram.

Público:

- classe `Variavel` — Uma linha de variável do dicionário, como veio da planilha.
- classe `DiagnosticoAba` — O que a leitura de uma aba estranhou, em forma estruturada (os mesmos fatos de `TabelaDicionario.alertas`, para o assistente de nova edição).
- classe `TabelaDicionario` — Uma aba do dicionário que é tabela: variáveis, ano e identidade (fid, nome).

### [`censo_etl/dominio/tabelas.py`](../../censo_etl/dominio/tabelas.py)

Registro das tabelas conhecidas, lido de `config/tabelas.toml`.

Não é a lista do que existe: as tabelas de uma edição são as abas do seu
dicionário (`leitores.dicionario.descobrir_abas`). Este registro só dá, às
tabelas que já conhecemos, o `fid`, o(s) questionário(s) e as seções do
Caderno. Uma aba que não casa com nenhuma vira tabela nova, sem eles.

O NOME da tabela (exibição e arquivos de saída) é o nome da aba, não o daqui:
"Cadastro_Escolas" em 2022 sai "Cadastro Escolas" / `cadastro_escolas`.
`rotulo` e `base_saida` só valem para uma TabelaDicionario montada à mão e
para as mensagens que citam a tabela sem ter o dicionário.

A ordem do arquivo é a ordem canônica: define a ordem das abas lidas, dos
JSONs gerados e o desempate da identificação por nome. Tabelas novas vêm
depois, na ordem do dicionário.

As funções leem a configuração ATIVA (`censo_etl.configuracao.ativa`), então
um perfil de edição que acrescente um apelido vale em todo o pacote.

Público:

- `tabelas() -> tuple[TabelaConhecida, ...]` — As tabelas conhecidas, na ordem canônica.
- `por_chave() -> dict[str, TabelaConhecida]` — `{chave: TabelaConhecida}`.
- `chaves() -> tuple[str, ...]` — Chaves das tabelas conhecidas, na ordem canônica.
- `primeiro_fid_novo() -> int` — fid das tabelas novas: F7, F8, … na ordem do dicionário.
- `rotulo(chave: str) -> str` — Nome de exibição de uma tabela conhecida (a própria chave, se não for).

### [`censo_etl/enriquecimento/__init__.py`](../../censo_etl/enriquecimento/__init__.py)

O que se acrescenta às variáveis do dicionário: casamentos com os PDFs, valores
especiais e formato numérico declarado.

### [`censo_etl/enriquecimento/casamento.py`](../../censo_etl/enriquecimento/casamento.py)

Casamento por similaridade entre variáveis do dicionário e os textos dos PDFs.

Três casamentos, todos auditáveis no relatório de casamento:

- descrição da variável ↔ questão do questionário   → `var_qstn_qstnlit`
- descrição ↔ bloco do Caderno por seção            → `var_txt`, `var_qstn_ivuinstr`
- descrição ↔ conceito do Caderno por conceito       → `var_concept`

Sem casamento acima do limiar a variável fica sem o campo: não se força
casamento duvidoso. Limiares: config/casamento.toml.

Além do que vai para o JSON, cada casamento guarda o título que venceu e a
pontuação (chaves com `_` inicial), para a revisão na interface. O JSON só lê
`var_txt`, `var_destaque` e `var_qstn_ivuinstr`.

Público:

- `pontuar_questao(descricao: str, questao: str) -> float` — F1 entre as palavras específicas da descrição e as da questão.
- `melhor_questao(descricao: str, questoes: list[str]) -> tuple[str, float]` — `(texto, pontuação)` da melhor questão, ou `("", 0.0)` abaixo do limiar.
- `pontuar_conceito(descricao: str, titulo: str) -> float` — F1 entre a descrição (ou só a parte antes de " - ") e o título do conceito; mesmo começo (30 caracteres normalizados, na configuração padrão) garante ao menos 0,85.
- `rotulo_conceito(titulo: str) -> str` — Título do conceito para `var_concept`: Title Case se vier em caixa alta.
- `mapear_secoes_por_variavel(secoes: dict[str, dict[str, list]], variaveis_por_tabela: dict[str, list[Variavel]]) -> dict[str, dict[str, dict]]` — `{tabela: {variavel: {var_txt?, var_destaque?, var_qstn_ivuinstr?}}}`.
- `mapear_conceitos_por_variavel(conceitos: list[dict], variaveis_por_tabela: dict[str, list[Variavel]], pontuacoes: dict[str, dict[str, float]] | None=None) -> dict[str, dict[str, dict]]` — `{tabela: {variavel: conceito}}` para `var_concept`.

### [`censo_etl/enriquecimento/formato.py`](../../censo_etl/enriquecimento/formato.py)

Formato numérico declarado — fonte única para o JSON e para o `.sav`.

Se os dois calculassem por conta própria voltariam a divergir (o JSON emitia
`F{n}.0` e o `.sav` saía com o padrão `F8.2` do pyreadstat). Largura padrão e
casas decimais por variável: config/formato.toml.

Público:

- `decimais(tipo: str, nome: str) -> int` — Casas decimais de uma variável numérica (0 se não configurada).
- `largura(tamanho) -> int` — A do dicionário quando houver, senão o padrão; no mínimo 1.
- `formato_numerico(tipo: str, nome: str, tamanho) -> str` — Formato SPSS, ex. `F8.0` / `F20.6`. A largura comporta ponto e casas.

### [`censo_etl/enriquecimento/valores_especiais.py`](../../censo_etl/enriquecimento/valores_especiais.py)

Códigos do dicionário que NÃO são categoria (docs/especificacao.md §7.2).

O dicionário lista, junto das categorias, marcas de que o valor observado não
existe ou foi tratado pelo produtor — em 2025: 88888 ("valor extremo"),
9 ("Não informado"), 99999999999999 ("Sem declaração").

Quem decide é o RÓTULO, nunca o número: no mesmo dicionário o `8` é categoria
real e o `9` é "Não informado". A forma do número só audita
(`parece_sentinela`). Os dois tipos vão para `var_invalrng` e `var_imputation`
(decisão registrada em docs/decisoes.md).

Marcadores e frases: config/valores_especiais.toml.

Público:

- `marcadores_imputacao() -> tuple[str, ...]` — Marcadores de imputação da configuração ativa.
- `marcadores_nao_resposta() -> tuple[str, ...]` — Marcadores de não-resposta da configuração ativa.
- `frase_por_tipo(tipo: str) -> str` — Natureza de um tipo de código especial, para `var_imputation`.
- `normalizar_rotulo(rotulo) -> str` — Como os marcadores são comparados: sem acento, sem caixa, espaço normalizado.
- `classificar_codigo_especial(rotulo) -> str | None` — `IMPUTACAO`, `NAO_RESPOSTA` ou None (categoria real). Imputação tem precedência.
- `parece_sentinela(codigo) -> bool` — Só para AUDITORIA: repetição de 8 ou 9 com 2+ dígitos (88, 999, 88888...).
- `separar_codigos_especiais(rotulos_valor: dict | None) -> tuple[dict, dict]` — `(reais, especiais)`, com `especiais = {codigo: (tipo, rotulo)}`.
- `descrever_imputacao(especiais: dict | None) -> str` — Texto de `var_imputation`: um item por código, com a natureza de cada um.

### [`censo_etl/erros.py`](../../censo_etl/erros.py)

Exceções de domínio.

A biblioteca sinaliza entrada inválida com exceção; só o CLI converte em
código de saída.

Público:

- classe `EntradaInvalida` — Insumo ausente, ilegível ou sem o conteúdo esperado.
- classe `ProcessamentoCancelado` — O chamador pediu para parar (callback `cancelar` do pipeline).

### [`censo_etl/insumos/__init__.py`](../../censo_etl/insumos/__init__.py)

Insumos do INEP: identificação pelo nome, pacote (zip ou pasta) e CSVs.

Reexporta a API de `pacote`, usada pela interface, pela CLI e pelos scripts.

### [`censo_etl/insumos/leitura_csv.py`](../../censo_etl/insumos/leitura_csv.py)

CSVs de microdados: formato e identificação por conteúdo (camadas 2 e 3).

Só as ferramentas standalone de `.sav` e a detecção de ano por
`NU_ANO_CENSO` leem CSV; o serviço de metadados não.

Público:

- `detectar_encoding(caminho: Path) -> str` — Codificação do arquivo, validando-o INTEIRO.
- `detectar_delimitador(caminho: Path, encoding: str) -> str` — O separador mais frequente no cabeçalho, contado fora de aspas.
- `delimitador_da_linha(cabecalho: str) -> str` — O separador mais frequente na linha, contado fora de aspas (`;` no empate).
- `primeiras_linhas(caminho: Path) -> tuple[list[str], list[str]]` — Nomes de coluna (maiúsculos) e valores da primeira linha de dados.
- `cabecalho_de_bytes(linha: bytes) -> list[str]` — Colunas (maiúsculas) a partir só dos bytes da 1ª linha, sem ler o arquivo.
- `ler_cabecalho_csv(caminho: Path) -> list[str]` — Só a primeira linha: as tabelas grandes passam de 100 MB.
- `identificar_tabela_por_cabecalho(colunas, variaveis_por_tabela: dict[str, set[str]]) -> tuple[str | None, float]` — Tabela cujas variáveis do dicionário mais cobrem o cabeçalho.
- classe `IdentificacaoCsv` — Como um CSV foi identificado: tabela, camada, pontuação e conflito.
- classe `ResolucaoCsvs` — Resultado de `resolver_csvs`: CSV por tabela, detalhes e não resolvidos.
- `resolver_csvs(pasta: Path | None, variaveis_por_tabela: dict[str, set[str]] | None=None) -> ResolucaoCsvs` — Identifica os CSVs de `pasta` por nome e, havendo variáveis, por cabeçalho.

### [`censo_etl/insumos/nomes.py`](../../censo_etl/insumos/nomes.py)

Identificação de insumos pelo NOME (camada 1 da identificação).

O nome vira um conjunto de tokens significativos e é pontuado contra a
assinatura de cada tabela. Ano, prefixo de edição, palavras de embalagem e
marcadores de versão são descartados em qualquer posição, então
`Tabela_Escola_2025` e `ceb2025_microdados_tabela_escola` dão no mesmo.
Ver docs/identificacao.md.

Público:

- `tokens_ruido() -> frozenset[str]` — Palavras que aparecem nos nomes mas não dizem QUAL tabela é.
- `limiar_nome() -> float` — Separa "Escola" (1.00) de "Cadastro Escola Nova" (0.33), outro formulário.
- `limiar_caderno() -> float` — Pontuação mínima para um PDF ser o Caderno de Conceitos.
- `assinaturas_tabela() -> dict[str, frozenset[str]]` — `{chave: assinatura}` das tabelas conhecidas (sem apelidos).
- `assinaturas_com_apelidos() -> tuple[tuple[str, frozenset[str]], ...]` — Assinatura principal e apelidos de outras publicações, para abas e CSVs.
- `assinaturas_questionario() -> tuple[tuple[str, frozenset[str]], ...]` — Pares (tabela, assinatura de PDF); uma tabela pode ter mais de um questionário.
- `tokens_arquivo(texto: str) -> set[str]` — Conjunto de tokens significativos de um nome de arquivo ou aba.
- `pontuar_assinatura(tokens: set[str], assinatura: frozenset[str]) -> float` — Fração do nome explicada pela assinatura, que precisa estar inteira.
- `melhor_assinatura(nome: str, assinaturas) -> tuple[str | None, float]` — Melhor chave para `nome` e sua pontuação; empate vai para a assinatura mais específica. Abaixo do limiar de nome devolve `(None, pontos)`.
- `identificar_tabela(nome: str) -> str | None` — Tabela conhecida a que um CSV, uma aba do dicionário ou um artefato gerado se refere.
- `palavras_uteis(nome: str) -> list[str]` — Palavras do nome sem o ruído e sem números, na ordem e grafia originais ("Tabela_de_Avaliação_2026" → ["Avaliação"]).
- `chave_de_nome(nome: str) -> str` — Chave para uma tabela nova: as palavras úteis do nome da aba, sem acento ("Tabela_de_Avaliação" → "avaliacao").
- `identificar_questionario(nome: str) -> str | None` — Tabela a que um questionário PDF se refere.
- `nome_nao_e_caderno(nome: str) -> bool` — O nome diz que o PDF é outro documento do pacote (leia-me, nota técnica…).
- `pontuar_caderno(nome: str) -> float` — O quanto um nome de PDF parece ser o Caderno de Conceitos.
- `pontuar_dicionario(nome: str) -> float` — O quanto um nome de planilha parece ser o Dicionário de Variáveis.

### [`censo_etl/insumos/pacote.py`](../../censo_etl/insumos/pacote.py)

Localização dos insumos do INEP num pacote (zip ou árvore extraída).

Nada procura por nome de PASTA, que já mudou entre publicações: os arquivos
são reconhecidos pelo próprio nome e as pastas deduzidas de onde eles caíram.
A prévia do zip e a extração real usam a mesma `classificar_nomes`, então não
podem discordar.

Público:

- classe `NomesClassificados` — Resultado de `classificar_nomes`, com os nomes como vieram.
- classe `InsumosLocalizados` — Resultado de `localizar_insumos` numa árvore extraída.
- `classificar_nomes(nomes) -> NomesClassificados` — Classifica nomes (entradas de zip ou caminhos relativos) sem tocar em disco.
- `eh_caderno_pelo_texto(caminho: Path) -> bool` — A 1ª página do Caderno traz o próprio título. Só usado quando o nome não decide, porque abrir PDF custa caro.
- `pasta_dominante(caminhos: list[Path]) -> Path | None` — Pasta com mais arquivos da lista; empate vai para a mais rasa.
- `localizar_insumos(raiz: Path) -> InsumosLocalizados` — Dicionário, Caderno e pastas de CSV e de questionários numa árvore extraída.
- `localizar_questionarios(pasta: Path | None, tabela: str) -> list[Path]` — PDFs de questionário da tabela em `pasta`, um por assinatura configurada (config/tabelas.toml, `questionarios`), na ordem da configuração e sem repetir. Para cada assinatura vence a maior pontuação de nome ("quest_escola" 1.00 ganha de "cadastro_escola_nova" 0.33).
- `localizar_questionario(pasta: Path | None, tabela: str) -> Path | None` — O primeiro questionário da tabela (o único, na configuração padrão).
- `inspecionar_zip(arquivo) -> NomesClassificados | None` — Classifica o conteúdo do zip lendo só o índice central. None se ilegível.
- `nome_legivel(info: zipfile.ZipInfo) -> str` — Nome da entrada para exibição.
- `listar_zip(arquivo) -> dict[str, str] | None` — `{nome no zip: nome legível}` dos arquivos (sem pastas). None se ilegível.
- `primeira_linha_zip(arquivo, nome: str, limite: int=1 << 20) -> bytes | None` — Só a 1ª linha de um membro do zip, descompactando o mínimo (o CSV de Escola tem 140 MB).
- `ler_membro_zip(arquivo, nome: str) -> bytes | None` — Um único arquivo de dentro do zip, sem extrair o resto.
- `extrair_insumos_zip(arquivo, destino: Path) -> None` — Extrai só `.xlsx`/`.xls`/`.pdf`; os CSVs de microdados ficam no arquivo.

### [`censo_etl/leitores/__init__.py`](../../censo_etl/leitores/__init__.py)

Leitores dos insumos: o Dicionário de Variáveis (.xlsx) e os PDFs (`leitores.pdf`).

### [`censo_etl/leitores/dicionario.py`](../../censo_etl/leitores/dicionario.py)

Leitura do Dicionário de Variáveis do INEP (.xlsx).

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

Público:

- `parse_categoria(texto) -> tuple[dict[int, str], list[str]]` — Separa a célula de categorias em `{código: rótulo}` e notas de aplicabilidade.
- `localizar_cabecalho(linhas: list[tuple]) -> _Cabecalho | None` — Linha de cabeçalho de uma aba de dicionário, ou None se a aba não tem uma.
- `ler_aba(chave: str, planilha) -> TabelaDicionario` — Lê uma aba como `TabelaDicionario`, com alertas e diagnóstico.
- `verificar_plausibilidade(variaveis: list[Variavel], diagnostico: DiagnosticoAba | None=None) -> list[str]` — O que, numa aba lida sem erro, indica leitura errada ou formato novo.
- classe `AbaDescoberta` — O que uma aba do dicionário virou, e por quê.
- `nome_de_aba(aba: str) -> str` — O nome da tabela é o nome da aba: "Cadastro_Escolas" → "Cadastro Escolas".
- `descobrir_abas(wb) -> list[AbaDescoberta]` — Classifica as abas da planilha, na ordem em que aparecem.
- `ler_dicionario(fonte: Path | bytes) -> dict[str, TabelaDicionario]` — Todas as tabelas do dicionário: as conhecidas na ordem canônica, as novas depois.
- `abas_do_dicionario(fonte) -> list[AbaDescoberta] | None` — `descobrir_abas` sobre caminho, `bytes` ou file-like. Ilegível → None.
- `tabelas_em_ordem(abas: list[AbaDescoberta]) -> list[AbaDescoberta]` — Só as abas que são tabela, na ordem de `ler_dicionario`.
- `pesquisa_do_dicionario(fonte) -> str` — `EDUCACAO_SUPERIOR` se o dicionário tem uma variável de `textos.variaveis_educacao_superior` (ex.: CO_IES); senão `ESCOLAR`. Para quando o nome do arquivo não diz a pesquisa. Ilegível → `ESCOLAR`.
- `detectar_pesquisa_dos_insumos(dicionario, nomes=()) -> str` — A pesquisa do material: `leitores.material.identificar_material` (o conteúdo do dicionário vale mais que os nomes; ver docs/decisoes.md D19).
- `tabelas_do_dicionario(fonte) -> list[str]` — Chaves das tabelas do dicionário, na ordem de `ler_dicionario`. Ilegível → [].

### [`censo_etl/leitores/material.py`](../../censo_etl/leitores/material.py)

Identificação do tipo de material: Censo Escolar ou Censo da Educação Superior.

    identificacao = identificar_material(dicionario, nomes, forcada=None)
    identificacao.pesquisa      # edicao.ESCOLAR | edicao.EDUCACAO_SUPERIOR
    identificacao.descricao()   # "Material identificado: Censo Escolar (pelo conteúdo do dicionário)"

Sinais, do mais forte para o mais fraco:

1. **forçada** — `--pesquisa` na CLI ou `pesquisa=` na API: vence tudo;
2. **conteúdo do dicionário** — variáveis que só existem num dos censos
   (`textos.variaveis_<pesquisa>`: `CO_ENTIDADE`, `CO_IES`); decide quando só
   um censo aparece;
3. **nomes** — do dicionário, do zip e dos PDFs (`textos.marcadores_<pesquisa>`);
4. **nada decidiu** — Censo Escolar, como sempre foi, mas com aviso.

Quando conteúdo e nome discordam, vence o conteúdo, com aviso que cita os dois.

`localizar_insumos_do_material(raiz)` localiza os insumos de uma árvore
extraída com o perfil do material: os questionários de cada censo têm nomes
próprios ("MÓDULO CURSO" só é questionário no perfil da Educação Superior).

O que este módulo NÃO faz: registrar nada no log nem escolher o módulo de PDF
(quem chama mostra `descricao()`/`aviso`; o módulo vem de `pdf.despacho`,
de onde também vem o nome do censo).

Público:

- classe `Identificacao` — Qual censo publicou o material, por qual sinal e o que avisar.
  - `nome(self) -> str` — Nome do censo, o mesmo do módulo de PDF que trata o material.
  - `descricao(self) -> str` — Frase informativa para a tela e o log.
- `pesquisas_no_conteudo(fonte) -> dict[str, str]` — `{pesquisa: variável que a denunciou}` achadas no dicionário (caminho ou bytes). Ilegível → {}.
- `pesquisas_nos_nomes(nomes) -> set[str]` — Pesquisas cujos marcadores aparecem em algum dos nomes (só o nome do arquivo).
- `identificar_material(dicionario, nomes=(), forcada: str | None=None) -> Identificacao` — Qual censo publicou o material (ver a docstring do módulo).
- `localizar_insumos_do_material(raiz: Path, nomes=(), forcada: str | None=None) -> tuple[InsumosLocalizados, Identificacao | None]` — Insumos da árvore `raiz`, localizados com o perfil do material, e a identificação (None sem dicionário). Se o material é o da configuração ativa, é a mesma localização de `insumos.localizar_insumos`.

### [`censo_etl/leitores/pdf/__init__.py`](../../censo_etl/leitores/pdf/__init__.py)

Extração dos PDFs do INEP (questionários e Caderno de Conceitos).

Só extraem; o casamento com as variáveis fica em `censo_etl.casamento`.

### [`censo_etl/leitores/pdf/ceb/__init__.py`](../../censo_etl/leitores/pdf/ceb/__init__.py)

Módulo do Censo Escolar da Educação Básica (CEB): Caderno de Conceitos e questionários.

Os leitores daqui são os do ETL_1.0 (paridade byte a byte, docs/decisoes.md):

- `questionarios` — questões numeradas ("1 - Nome") e, no formulário de Turma,
  rótulos por corpo de fonte;
- `caderno_secoes` — blocos CONCEITOS/ORIENTAÇÕES por seção (escola, turma, pessoa física);
- `caderno_conceitos` — conceitos pela tipografia, para o censo.html e var_concept;
- `caderno_quadros` — os seis quadros de referência do anexo.

`TRATADOR` os expõe pelo contrato comum (`leitores/pdf/contrato`). Nada do
Censo da Educação Superior entra aqui.

Público:

- classe `TratadorCEB` — Censo Escolar: tem Caderno de Conceitos e questionários numerados.

### [`censo_etl/leitores/pdf/ceb/caderno_conceitos.py`](../../censo_etl/leitores/pdf/ceb/caderno_conceitos.py)

Caderno de Conceitos estruturado por CONCEITO — fonte do censo.html e de `var_concept`.

    [{"conceito", "secao", "definicao", "categorias": [{"nome", "descricao"}],
      "destaques": [{"tipo", "texto"}]}]

O texto corrido não preserva a estrutura, então a leitura é pela tipografia
do Caderno: Gotham-Black/Bold para títulos e cabeçalhos, Gotham-Medium para
nome de categoria, Gotham-Book para o corpo. Só os blocos CONCEITOS entram;
a leitura para antes dos quadros de referência do anexo.

Público:

- `extrair_conceitos(caminho_pdf: Path) -> list[dict]` — Conceitos do Caderno (lidos pela tipografia), das páginas de conceitos até o 1º quadro.

### [`censo_etl/leitores/pdf/ceb/caderno_quadros.py`](../../censo_etl/leitores/pdf/ceb/caderno_quadros.py)

Quadros de referência do anexo do Caderno de Conceitos (tabelas do PDF).

    [{"id", "titulo", "cols", "labels", "rows": [{col: valor}]}]

Cada quadro começa numa página cujo texto abre com o seu `cabecalho` e tem um
leitor de linhas próprio, porque o layout das tabelas difere entre eles.
Alguns quadros herdam a área/subárea da linha anterior (`estado`).

Público:

- classe `Quadro` — Um quadro de referência: cabeçalho que o localiza e leitor das linhas.
- `extrair_quadros(caminho_pdf: Path) -> list[dict]` — Os seis quadros de referência do anexo do Caderno.

### [`censo_etl/leitores/pdf/ceb/caderno_secoes.py`](../../censo_etl/leitores/pdf/ceb/caderno_secoes.py)

Caderno de Conceitos em blocos por seção — fonte de `var_txt` e `var_qstn_ivuinstr`.

    {"escola" | "turma" | "pessoa_fisica": {
        "conceitos":   [(titulo, definicao, destaque)],
        "orientacoes": [(titulo, texto)]}}

Lê o texto corrido: seções pelos cabeçalhos "QUESTIONÁRIO DE ...", blocos
pelos marcadores CONCEITOS/ORIENTAÇÕES e títulos pelas linhas em caixa alta.
Os destaques ("Importante!", "Você sabia?") ficam separados da definição.

Público:

- `extrair_secoes(caminho_pdf: Path) -> dict[str, dict[str, list]]` — Blocos CONCEITOS/ORIENTAÇÕES do Caderno, por seção (escola, turma, pessoa física).

### [`censo_etl/leitores/pdf/ceb/questionarios.py`](../../censo_etl/leitores/pdf/ceb/questionarios.py)

Questões dos questionários PDF: `[{"numero", "texto"}]`.

Dois formatos: o comum numera as perguntas ("1 - Nome completo"); o de Turma
é um formulário sem numeração, cujos rótulos de campo aparecem num corpo de
fonte maior que o das alternativas (`extrair_por_layout`).

Público:

- `extrair_questionario(pdf_path: Path) -> list[dict]` — Questões numeradas; se não houver nenhuma, rótulos de campo por layout.
- `extrair_por_layout(pdf_path: Path) -> list[dict]` — Rótulos de campo de um questionário NÃO numerado.

### [`censo_etl/leitores/pdf/ces/__init__.py`](../../censo_etl/leitores/pdf/ces/__init__.py)

Módulo do Censo da Educação Superior (CES).

O CES não publica Caderno de Conceitos (o pacote traz só o Leia-me e notas
informativas), então as leituras do Caderno devolvem vazio e `tem_caderno` é
falso: a falta dele não é lacuna. Os questionários são os formulários
"MÓDULO" do Anexo II, sem numeração e em duas colunas — ver `questionarios`.

`TRATADOR` cumpre o contrato comum (`leitores/pdf/contrato`). Nada do Censo
Escolar entra aqui.

Público:

- classe `TratadorCES` — Censo da Educação Superior: sem Caderno; formulários lidos pelo layout.

### [`censo_etl/leitores/pdf/ces/questionarios.py`](../../censo_etl/leitores/pdf/ces/questionarios.py)

Rótulos de campo dos formulários "MÓDULO" do Censo da Educação Superior.

    [{"numero": "", "texto": "Nome do Curso"}, ...]

Os formulários do Anexo II (MÓDULO IES, CURSO, DOCENTE, ALUNO) não numeram
as perguntas e põem até dois rótulos por linha. Rótulo e alternativa usam a
mesma fonte e o mesmo corpo; o que os separa é o desenho: **cada alternativa
tem um marcador (círculo ou caixa) logo à esquerda**, o rótulo não. Então:

1. palavras → linhas (mesmo topo) → trechos (cortados por vão horizontal);
2. descarta cabeçalho de página (corpo grande), título de seção (negrito ou
   caixa alta), texto sobreposto (duas camadas de texto no mesmo lugar) e
   alternativas (marcador à esquerda);
3. trecho que começa em minúscula, "(" ou "-" logo abaixo de um rótulo da
   mesma coluna é continuação dele; sem rótulo acima, é fragmento e cai fora.

O núcleo (`rotulos_de_palavras`) é função pura sobre as palavras e os
marcadores, testável sem PDF. `numero` fica vazio: o documento não numera.

O que este módulo NÃO faz: ler o Caderno (o CES não tem) nem casar rótulos com
variáveis (`enriquecimento/casamento`).

Público:

- `rotulos_de_palavras(palavras: list[dict], marcadores: Sequence[dict]=()) -> list[str]` — Rótulos de campo de uma página, na ordem de leitura.
- `extrair_questionario(pdf_path: Path) -> list[Questao]` — Rótulos de campo do formulário, sem repetição (a 1ª ocorrência vale).

### [`censo_etl/leitores/pdf/comum/__init__.py`](../../censo_etl/leitores/pdf/comum/__init__.py)

O que é igual no tratamento dos PDFs de todos os tipos de material.

### [`censo_etl/leitores/pdf/comum/leitor.py`](../../censo_etl/leitores/pdf/comum/leitor.py)

Memo da extração de questionários por caminho, para qualquer tipo de material.

O que este módulo NÃO faz: ler PDF (recebe a função do módulo do material).

Público:

- classe `LeitorQuestionarios` — Memoriza a extração por caminho: o PDF de Turma serve turma, curso_tecnico e o censo.html.

### [`censo_etl/leitores/pdf/comum/texto.py`](../../censo_etl/leitores/pdf/comum/texto.py)

Utilitários de texto extraído de PDF, iguais para todos os tipos de material.

O que este módulo NÃO faz: abrir PDF nem saber de que censo ele é.

Público:

- `texto_garbled(texto: str) -> bool` — Texto com letras duplicadas, típico de PDF mal renderizado.

### [`censo_etl/leitores/pdf/contrato.py`](../../censo_etl/leitores/pdf/contrato.py)

Contrato entre os módulos de PDF (um por tipo de material) e o resto do ETL.

Todo módulo — `leitores/pdf/ceb`, `leitores/pdf/ces`, … — entrega exatamente
estas estruturas; `pipeline`, `enriquecimento/`, `saidas/` e `interface/` só
conhecem o contrato, nunca o módulo que o cumpriu. As formas são as que o ETL
sempre gravou (dicts com estas chaves), para que os JSONs, os caches e o
censo.html não mudem um byte.

O que este módulo NÃO faz: ler PDF, escolher o módulo (`despacho`) nem casar
textos com variáveis (`enriquecimento/casamento`).

Público:

- classe `Questao` — Uma pergunta (ou rótulo de campo) de questionário. `numero` vazio quando o documento não numera: inventar seria enganoso.
- classe `FontesCaderno` — O que o Caderno de Conceitos rende, já casado por seção.
- classe `TratadorMaterial` — O que um módulo de tipo de material oferece ao pipeline.

### [`censo_etl/leitores/pdf/despacho.py`](../../censo_etl/leitores/pdf/despacho.py)

Despacho: qual módulo trata os PDFs de cada tipo de material.

    tratador = tratador_para(pesquisa)      # pesquisa: edicao.PESQUISAS
    tratador.extrair_questionario(pdf)

É o único lugar que conhece os módulos. Para um tipo de material novo: crie
`leitores/pdf/<tipo>/` com um `TRATADOR` que cumpra `contrato.TratadorMaterial`
e acrescente-o a `_TRATADORES` (receita em
docs/desenvolvimento/04_receitas_de_manutencao.md).

O que este módulo NÃO faz: identificar o material (`leitores/material`) nem ler PDF.

Público:

- `tratador_para(pesquisa: str) -> TratadorMaterial` — O módulo que trata os PDFs da `pesquisa`; `EntradaInvalida` se não houver.
- `pesquisas_registradas() -> tuple[str, ...]` — As pesquisas que têm módulo (para conferir que nenhuma ficou sem).

### [`censo_etl/logs.py`](../../censo_etl/logs.py)

Formato de log comum ao CLI e à interface: avisos e erros ganham etiqueta.

Público:

- classe `FormatoEtiquetado` — Formatter que prefixa avisos com `[aviso]` e erros com `[erro]`.
- `registrar_saida(handler: logging.Handler, nivel: int=logging.INFO) -> logging.Handler` — Liga `handler` ao logger do pacote com o formato padrão; devolve o handler.
- `remover_saida(handler: logging.Handler) -> None` — Desliga o handler do logger do pacote.

### [`censo_etl/pipeline.py`](../../censo_etl/pipeline.py)

Orquestração do serviço: insumos → JSONs + censo.html + relatório de casamento.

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

Público:

- classe `ResultadoTabela` — Resumo e dados em memória de uma tabela processada.
- classe `ResultadoExecucao` — O que `gerar_metadados` devolve: caminhos gravados, tabelas e avisos.
- `gerar_metadados(caminho_dicionario: Path, pasta_saida: Path, pasta_questionarios: Path | None=None, caminho_caderno: Path | None=None, *, ano: str | None=None, pesquisa: str | None=None, identificacao: Identificacao | None=None, tabelas_alvo: list[str] | None=None, gerar_html: bool=True, incluir_questionarios: bool=True, saida_completa: bool | None=None, configuracao: Configuracao | None=None, progresso: Progresso | None=None, cancelar: Cancelar | None=None) -> ResultadoExecucao` — Gera os metadados. `ano` já detectado pelo chamador (None = saída sem ano).
- `configuracao_ativa(cfg: Configuracao | None)` — Contexto que ativa `cfg` (ou não muda nada, se None).
- `enriquecer(tabela: TabelaDicionario, questoes: list[str], caderno: dict[str, dict], conceitos: dict[str, dict]) -> tuple[dict[str, EnriquecimentoVariavel], dict[str, float]]` — Enriquecimento de cada variável e a pontuação da questão casada.
- `linhas_do_relatorio(tabela: TabelaDicionario, enriquecimento: dict[str, EnriquecimentoVariavel], pontos_questao: dict[str, float], revisao: dict[str, str] | None=None) -> list[LinhaRelatorio]` — Uma linha por variável. `revisao` ({variável: resumo}) preenche a coluna de revisão manual, que só existe quando houve revisão.

### [`censo_etl/saidas/__init__.py`](../../censo_etl/saidas/__init__.py)

Artefatos gerados: JSON do Metadata Editor, relatório de casamento e censo.html.

### [`censo_etl/saidas/censo_html.py`](../../censo_etl/saidas/censo_html.py)

censo.html: o guia dos microdados, uma página autocontida e sem rede.

Os dados vão como JSON no marcador `__APP_DATA__` do template, dentro de
`<script id="app-data" type="application/json">`, com as chaves `conceitos`,
`quadros`, `questionarios` e `dicionario` (idênticas às do ETL_1.0 com a
configuração padrão) e, por último, `meta` (pesquisa, títulos, edição, data de
geração, versão do ETL e contagens; docs/decisoes.md D20). Na saída completa
(D18), as notas de cada variável trazem também o que a linha do dicionário tem
a mais, e cada tabela ganha a chave `notas` (rodapé, legenda, títulos extras).

Os títulos, o subtítulo, a fonte e os botões de modo vêm de
`[textos.censo_html]` da configuração ativa (o perfil de cada pesquisa os
sobrescreve) e entram no template por marcadores, já escapados. Os modos do
Caderno de Conceitos somem quando o material não o publica (`tem_caderno`).

O que este módulo NÃO faz: ler PDFs nem o dicionário, decidir casamentos ou
saber qual pesquisa é qual (nenhum `if pesquisa == …`).

Público:

- `montar_dicionario(tabelas: dict[str, TabelaDicionario]) -> list[dict]` — Bloco `dicionario`: uma entrada por aba, com as variáveis como estão na planilha.
- `montar_questionario(tabela: str, pdf: Path, perguntas: list[dict]) -> dict` — Título = nome do arquivo sem o ano final ("Turma 2025" → "Turma").
- `modos_da_pagina(textos: TextosCensoHtml, tem_caderno: bool) -> tuple[ModoCensoHtml, ...]` — Os botões de modo da configuração, sem os do Caderno quando o material não o tem.
- `montar_ligacoes(questionarios_por_tabela: dict[str, list[str]], conceitos: dict[str, dict[str, dict]]) -> dict` — `meta.ligacoes`: os questionários de cada tabela (ids do bloco `questionarios`) e o conceito casado a cada variável (`{tabela: {variável: título}}`, o mesmo de `var_concept`). Só o que existe entra.
- `contagens(conceitos: list[dict], quadros: list[dict], questionarios: list[dict], dicionario: list[dict]) -> dict[str, int]` — `meta.contagens`: o tamanho de cada bloco de dados.
- `valores_especiais(dicionario: list[dict]) -> list[dict]` — Códigos especiais (pelo rótulo, como nos metadados: D1) e "(.)" de aplicabilidade.
- `data_de_geracao() -> str` — Hoje, em ISO; `SOURCE_DATE_EPOCH` fixa a data para builds reprodutíveis.
- `montar_meta(textos: TextosCensoHtml, pesquisa: str, ano: str | None, conceitos: list[dict], quadros: list[dict], questionarios: list[dict], dicionario: list[dict], ligacoes: dict | None=None) -> dict` — Bloco `meta` (D20): o que a página mostra no cabeçalho e na página inicial.
- `retirar_conceitos(pagina: bytes, rejeitados: dict[str, set[str]]) -> bytes` — O censo.html sem o conceito casado das variáveis `{tabela: {variável}}` em `meta.ligacoes`.
- `gerar_censo_html(destino: Path, conceitos: list[dict], quadros: list[dict], questionarios: list[dict], dicionario: list[dict], *, pesquisa: str='escolar', ano: str | None=None, tem_caderno: bool=True, ligacoes: dict | None=None) -> Path` — Grava o censo.html: os quatro blocos de dados, o `meta` e os textos da configuração.

### [`censo_etl/saidas/metadata_editor.py`](../../censo_etl/saidas/metadata_editor.py)

JSON de importação do World Bank Metadata Editor (DDI-CodeBook 2.5).

Um arquivo por tabela: `{"datafile": {...}, "variables": [...]}`, com os 35
campos por variável na ordem abaixo. A procedência de cada campo está em
docs/especificacao.md; textos fixos em config/textos.toml e convenções de
estatística em config/formato.toml.

`montar_payload` / `serializar_json` não tocam em disco: a interface regera o
JSON em memória depois de uma revisão de casamentos (`analise.revisao`).

Saída completa (`TabelaDicionario.saida_completa`, docs/decisoes.md D18):
`var_notes` recebe também as notas da Categoria, as células fora das colunas,
os destaques da legenda, os anos exatos de coleta e as outras marcações da
matriz; `datafile.notes`, os títulos extras, a legenda e o rodapé da aba.
Desligada, a saída é a do ETL_1.0 (mais a coluna "Observação", que só o
dicionário da Educação Superior tem).

Público:

- classe `EnriquecimentoVariavel` — O que as fontes opcionais acrescentam a uma variável.
- `universo_publicacao(ano: str | int | None, pesquisa: str='escolar') -> str` — `var_universe`: a população, igual em todas as tabelas da edição (D5).
- `anos_coletados(var: Variavel, completa: bool=False) -> str` — "Coletado em 2025" ou "Coletado em: 2019–2025" (anos marcados "s").
- `marcas_de_coleta(var: Variavel) -> list[str]` — Marcações da matriz "Coleta por ano" que não são "s" nem "n" (ex.: "-"), com os anos.
- `nota_descontinuada(var: Variavel, ano_dicionario: str | None) -> str` — "n" na coluna do ano do dicionário = descontinuada naquele ano.
- `opcoes_estatisticas(var: Variavel) -> dict` — `sum_stats_options`. Sem pesos: o Censo é enumeração completa (D10).
- `formato_declarado(var: Variavel) -> dict` — `var_format` da variável: `A{n}` para texto e data, `F{w}.{d}` para número.
- `notas_da_variavel(var: Variavel, ano_dicionario: str | None, completa: bool=False, *, para_html: bool=False) -> list[str]` — As partes de `var_notes`, na ordem (D3): notas e observação do dicionário, o que só a saída completa grava, anos de coleta e descontinuidade.
- `notas_da_tabela(tabela: TabelaDicionario) -> str` — `datafile.notes` da saída completa: títulos além do primeiro, legenda de cores e as linhas soltas da aba (o rodapé "Notas: 1) …"), na ordem.
- `montar_variavel(var: Variavel, indice: int, fid: str, universo: str, ano_dicionario: str | None, extra: EnriquecimentoVariavel | None=None, completa: bool=False) -> dict` — Os 35 campos de uma variável, na ordem do Metadata Editor. `completa`: saída completa (D18).
- `fid_da_tabela(tabela: TabelaDicionario) -> str` — O que `ler_dicionario` atribuiu; numa tabela montada à mão, o do registro.
- `montar_datafile(tabela: TabelaDicionario, ano: str | None) -> dict` — Cabeçalho do JSON. `file_name` declara o `.sav` a que o metadado se refere (é por ele que o Metadata Editor os amarra); `case_count` sai 0 porque os microdados não são lidos (D8).
- `montar_payload(tabela: TabelaDicionario, ano: str | None, enriquecimento: dict[str, EnriquecimentoVariavel]) -> dict` — O JSON inteiro de uma tabela (`datafile` + `variables`), em memória.
- `serializar_json(payload: dict) -> bytes` — Os bytes exatos do arquivo: UTF-8, `ensure_ascii=False`, `indent=2`, sem quebra final.
- `nome_json(tabela: TabelaDicionario, ano: str | None) -> str` — Nome do arquivo JSON da tabela na convenção de saída.
- `gravar_json(tabela: TabelaDicionario, pasta_saida: Path, ano: str | None, enriquecimento: dict[str, EnriquecimentoVariavel]) -> Path` — Grava o JSON da tabela em `pasta_saida` e devolve o caminho.

### [`censo_etl/saidas/relatorio.py`](../../censo_etl/saidas/relatorio.py)

Relatório de casamento: uma linha por variável, para revisão antes de publicar.

Boa parte dos metadados semânticos vem de casamento por similaridade; o
relatório mostra o que foi atribuído a cada variável e com que pontuação, e
quais códigos saíram de categoria (`88888=imputacao`).

A coluna `revisao` só existe quando o usuário revisou casamentos na interface
(`analise.revisao`); sem revisão, o arquivo é o mesmo do ETL_1.0.

Público:

- classe `LinhaRelatorio` — Uma linha do relatório de casamento (uma variável).
- `relatorio_bytes(linhas: list[LinhaRelatorio]) -> bytes` — CSV `;` em utf-8-sig (abre direto no Excel pt-BR).
- `gravar_relatorio(linhas: list[LinhaRelatorio], pasta_saida: Path, ano: str | None) -> Path | None` — Grava o relatório; None se não houver linhas ou a gravação falhar.

### [`censo_etl/sav/__init__.py`](../../censo_etl/sav/__init__.py)

Ferramentas standalone de `.sav`, fora do serviço: partem dos JSONs gerados
e, para popular, dos CSVs de microdados.

Toda largura do formato SPSS é medida em BYTES; todo `tamanho` do dicionário
do INEP, em caracteres. Com acentos os dois divergem — ver docs/operacao.md.

### [`censo_etl/sav/criar_vazio.py`](../../censo_etl/sav/criar_vazio.py)

`.sav` vazios (0 linhas) com a estrutura e os metadados de cada JSON.

Público:

- `dataframe_vazio(variaveis: list[Variavel]) -> pd.DataFrame` — DataFrame de 0 linhas com o dtype de cada variável.
- `criar_tabela(tabela: str, caminho_json: Path, pasta_saida: Path) -> Path` — Grava o `.sav` vazio de uma tabela e devolve o caminho.
- `executar(tabelas: list[str], pasta_json: Path, pasta_saida: Path, progresso: Progresso | None=None) -> list[str]` — Cria um `.sav` vazio por tabela. Devolve as tabelas com erro.

### [`censo_etl/sav/gravacao.py`](../../censo_etl/sav/gravacao.py)

Gravação de `.sav` com os metadados do dicionário.

Público:

- `truncar(texto: str, limite: int) -> str` — Corta `texto` para caber em `limite` bytes UTF-8, com reticências, sem partir caractere. Assim o readstat nunca precisa truncar.
- `largura_bytes_colunas(df: pd.DataFrame) -> dict[str, int]` — Maior valor em bytes UTF-8 de cada coluna de texto.
- `construir_meta_sav(variaveis: list[Variavel], colunas: list[str], larguras_bytes: dict[str, int] | None=None) -> dict` — Argumentos de metadado para `pyreadstat.write_sav`.
- `gravar_sav(df: pd.DataFrame, caminho: Path, variaveis: list[Variavel]) -> float` — Grava o `.sav` e devolve o tamanho em MB.

### [`censo_etl/sav/metadados_json.py`](../../censo_etl/sav/metadados_json.py)

Leitura dos JSONs de importação gerados pelo serviço, e o que se grava de volta.

Público:

- `chave_do_json(caminho: Path) -> str | None` — Tabela de um JSON gerado, sem precisar do ano: a conhecida pelo nome ou, para uma tabela nova (F7…), as palavras úteis do nome ("avaliacao").
- `listar_jsons(pasta: Path) -> dict[str, Path]` — `{tabela: JSON}` de todos os `*_import_metadata_editor.json` de `pasta`.
- `encontrar_json(tabela: str, pasta: Path) -> Path | None` — O `*_import_metadata_editor.json` da tabela em `pasta`, sem precisar do ano.
- `carregar_variaveis(caminho_json: Path) -> list[Variavel]` — Variáveis do JSON, no formato do dicionário (tipo, tamanho, rótulos).
- `nome_sav_do_json(caminho_json: Path, tabela: str) -> str` — O `.sav` que o JSON declara em `datafile.file_name` — fonte única do nome, para o arquivo e o metadado não divergirem. Sem o campo, a convenção sem ano.
- `atualizar_case_count(caminho_json: Path, n_linhas: int) -> bool` — Grava no JSON o número real de linhas; True se mudou.

### [`censo_etl/sav/popular.py`](../../censo_etl/sav/popular.py)

`.sav` com os dados dos CSVs e os metadados dos JSONs; regrava `case_count`.

Modos de coluna:
  1 (TODAS)       — todas as variáveis do dicionário; ausentes no CSV ficam vazias.
  2 (DISPONIVEIS) — só as colunas do CSV, na ordem do dicionário; extras no fim.

Público:

- `ler_csv(caminho: Path) -> pd.DataFrame` — Tudo como texto: a tipagem vem do dicionário.
- `montar_dataframe(df_csv: pd.DataFrame, variaveis: list[Variavel], modo: int) -> pd.DataFrame` — DataFrame do `.sav` a partir do CSV, no modo 1 (TODAS) ou 2 (DISPONIVEIS).
- `popular_tabela(tabela: str, caminho_csv: Path, caminho_json: Path, caminho_sav: Path, modo: int) -> int` — Grava o `.sav` da tabela e devolve o número de linhas.
- `executar(tabelas: list[str], pasta_csv: Path, pasta_sav: Path, modo: int, progresso: Progresso | None=None) -> list[str]` — Popula um `.sav` por tabela a partir dos JSONs em `pasta_sav`. Devolve as tabelas com erro. Os CSVs são identificados por nome e, se preciso, pelo cabeçalho comparado às variáveis de cada JSON.

### [`censo_etl/servico.py`](../../censo_etl/servico.py)

Lógica da interface que não depende do Streamlit (e por isso é testável).

Empacotamento, mensagens, estimativa de tempo, resumo para copiar e a
tradução de erros em orientação. A interface (`interface/`) só desenha.

Público:

- classe `ResultadoApp` — O que sobrevive ao rerun depois de processar.
- `assinatura(uploads: list, opcoes: tuple) -> tuple` — Identidade de uma execução (arquivos enviados + opções).
- `avisos_de_lacunas(ano: str | None, tem_caderno: bool, tem_questionarios: bool, pesquisa: str=ESCOLAR) -> list[str]` — Lacunas que ficam na tela junto do download, para ninguém tomar o resultado por completo. A falta do Caderno só é lacuna no material que publica um (`pdf.despacho`: o Censo da Educação Superior não publica).
- `artefatos(resultado: ResultadoExecucao) -> dict[str, bytes]` — `{nome no zip: bytes}`: `json/*.json`, censo.html e relatório. Caches ficam de fora.
- `zip_de(arquivos: dict[str, bytes]) -> bytes` — Zip em memória dos `{nome no zip: bytes}`, na ordem dada.
- `empacotar(resultado: ResultadoExecucao) -> bytes` — Zip de download: `json/*.json`, censo.html e relatório. Caches ficam de fora.
- `aplicar_revisao(arquivos: dict[str, bytes], regerados: dict[str, bytes]) -> dict[str, bytes]` — Os artefatos com os JSONs, o relatório e o censo.html regerados pela revisão.
- `mensagem_sucesso(r: ResultadoApp) -> str` — Mensagem da tela de resultado: nº de JSONs, censo.html e duração.
- `estimar_segundos(tem_caderno: bool, tem_questionarios: bool) -> tuple[float, float]` — Faixa (mínimo, máximo) do tempo de processamento, para avisar antes de começar.
- `texto_estimativa(tem_caderno: bool, tem_questionarios: bool) -> str` — Frase da estimativa de tempo mostrada antes de processar.
- `resumo_para_copiar(r: ResultadoApp, ano: str | None, tabelas: list[str]) -> str` — Texto pronto para colar num e-mail ou chamado.
- `explicar_erro(exc: BaseException) -> str` — Falha conhecida → orientação acionável (o traceback vai para o log).

### [`censo_etl/texto.py`](../../censo_etl/texto.py)

Normalização de texto compartilhada pelos casamentos e pela identificação.

Público:

- `sem_acento(texto: str) -> str` — Texto sem os acentos (decomposição NFD sem as marcas).
- `normalizar(texto: str) -> str` — Sem acento, minúsculo, pontuação trocada por espaço, espaços colapsados.
- `espacos_normalizados(texto) -> str` — Texto com espaços, tabs e quebras de linha colapsados num espaço.
- `faixas_de_anos(anos) -> str` — "2009, 2010, 2011, 2015" → "2009–2011, 2015" (anos de 4 dígitos, ordenados).
- `title_case(texto: str) -> str` — CAIXA ALTA → Title Case, com conectivos em minúsculas (exceto a 1ª palavra).

## Interface — `interface/`

Streamlit: telas, sessão, componentes e tema.

### [`interface/__init__.py`](../../interface/__init__.py)

Interface Streamlit do ETL_2.0. Só desenha e coleta: a lógica está em
`censo_etl` (o núcleo nunca importa streamlit) e em `censo_etl.servico`.

    app.py            ponto de entrada (streamlit run app.py): navegação
    interface/tema.py aparência (CSS em estilo.css, cores em .streamlit/config.toml)
    interface/estado.py   sessão tipada (arquivos e escolhas fora dos widgets)
    interface/insumos.py  da sessão para o núcleo
    interface/componentes.py  peças reutilizadas
    interface/telas/  uma tela por arquivo; interface/paginas/ só as chama

### [`interface/componentes.py`](../../interface/componentes.py)

Peças de interface reutilizadas pelas telas.

Público:

- `mostrar_reconhecimento(rec: Reconhecimento, *, expandido: bool | None=None) -> None` — O que o pacote trouxe, o que cada coisa virou e o que ficou de fora.
- `painel_cobertura(tem_caderno: bool, tem_questionarios: bool, *, material_tem_caderno: bool=True, material: str='Censo Escolar') -> None` — Antes de processar: quais campos a seleção atual preenche. Sem Caderno no material (`material_tem_caderno` falso), os campos dele não se aplicam.
- classe `JanelaLog` — Mostra as últimas `LOG_MAX` linhas do log numa caixa de código.
- `baixar(rotulo: str, dados: bytes, nome: str, *, chave: str | None=None, primario: bool=False, icone: str | None=None) -> None` — Botão de download que não reexecuta o script (`on_click="ignore"`).

### [`interface/documentacao.py`](../../interface/documentacao.py)

Documentação para desenvolvedores dentro do app: leitura, busca e links.

Funções puras (sem Streamlit), testadas em `tests/test_documentacao_app.py`.
A tela (`interface/telas/ajuda.py`) só desenha o que estas funções devolvem.

O texto é um só: os arquivos de `docs/desenvolvimento/`, os mesmos que o
GitHub mostra, mais os documentos de `docs/` listados em `GUIAS_EXTRAS`
(as decisões de domínio), que entram no fim do seletor sem sair do lugar. Duas coisas não funcionam iguais no app e no GitHub, e são
tratadas aqui:

- **Links entre arquivos `.md`.** No app, um link que recarrega a página abre
  uma sessão nova e perde o que o usuário enviou. Por isso o link vira texto
  em destaque dizendo onde está o destino (o guia no seletor, a aba da Ajuda
  ou o arquivo do repositório); a troca de guia é feita pelo seletor e pelos
  botões da busca, que só mudam o estado da sessão.
- **Diagramas Mermaid.** O Streamlit não os renderiza e o app não busca nada
  na internet. O bloco vira uma parte "mermaid", que a tela mostra como
  código recolhível com a nota de que o GitHub o renderiza.

Os arquivos são lidos a cada chamada (são pequenos): um guia editado aparece
sem reiniciar o servidor.

Público:

- classe `Guia` — Um guia: arquivo de docs/desenvolvimento/ ou de GUIAS_EXTRAS (em docs/).
- classe `Resultado` — Um trecho que a busca encontrou.
- classe `Parte` — Pedaço de um guia pronto para desenhar: "markdown" ou "mermaid".
- `guias(pasta: Path=PASTA) -> list[Guia]` — Os guias: o índice primeiro, depois os demais pela ordem do nome (01_, 02_…) e, no fim, os de `GUIAS_EXTRAS` (que ficam na pasta acima).
- `secoes(texto: str) -> list[str]` — Títulos `##` do guia, fora de blocos de código.
- `sumario(texto: str) -> str` — Lista em Markdown das seções `##` (vazio se houver menos de 3).
- `buscar(lista: list[Guia], termo: str, limite: int=20) -> list[Resultado]` — Ocorrências de `termo` (sem acento, sem caixa), uma por seção de guia.
- `transformar_links(texto: str, titulos: dict[str, str], repositorio_url: str='', pasta: str='docs/desenvolvimento') -> str` — Reescreve os links relativos (fora de blocos de código) para o app.
- `separar_mermaid(texto: str) -> list[Parte]` — O texto em partes: Markdown e blocos ```mermaid (sem as cercas).
- `preparar(guia: Guia, lista: list[Guia], repositorio_url: str='') -> list[Parte]` — O guia pronto para desenhar: links reescritos e diagramas separados.

### [`interface/estado.py`](../../interface/estado.py)

Estado da sessão, tipado. Único módulo que toca `st.session_state`.

Por que existe: o Streamlit apaga o estado de um widget quando a página que o
desenha deixa de ser exibida. Sem isto, ir de "Gerar metadados" para
"Explorar resultado" e voltar esvaziaria os uploads e as opções. Aqui ficam
os ARQUIVOS (bytes) e as ESCOLHAS, fora dos widgets; os widgets são semeados
a partir deles a cada execução (`ligar`).

Público:

- classe `ArquivoEnviado` — Um arquivo enviado pelo usuário, guardado em bytes na sessão.
  - `arquivo(self) -> io.BytesIO` — File-like com `.name`, para o zipfile e o openpyxl.
  - `impressao(self) -> str` — SHA-256 (16 hex) do nome e do conteúdo, calculado uma vez (o zip tem dezenas de MB).
- classe `Sessao` — Tudo o que a sessão guarda: insumos, opções, resultado e revisão.
- `sessao() -> Sessao` — A `Sessao` desta sessão do navegador (criada na primeira chamada).
- `ligar(campo: str, widget, rotulo: str, **kwargs)` — Desenha `widget(rotulo, key=...)` com o valor guardado em `Sessao.campo` e guarda de volta o que o usuário escolher.

### [`interface/insumos.py`](../../interface/insumos.py)

Da sessão para o núcleo: entradas, ano, configuração, reconhecimento e disco.

Sem desenho: as telas chamam estas funções e decidem o que mostrar. Os
cálculos caros (ler o índice do zip, o dicionário, o diagnóstico) são
memorizados na sessão pela impressão digital dos arquivos e do perfil.

Público:

- `memo(chave: str, calcular)` — Valor memorizado por `chave` (que inclui a impressão digital dos insumos).
- classe `Entradas` — O que a sessão traz, já conferido, em qualquer dos dois modos.
- `preparar(s: Sessao) -> Entradas | None` — Entradas da sessão; None sem dicionário. Zip ilegível ou sem dicionário → EntradaInvalida.
- `ano_previsto(entradas: Entradas) -> str | None` — Ano pela cascata do 1.0, só pelos nomes (o processamento confirma).
- `identificacao_prevista(entradas: Entradas) -> Identificacao` — Qual censo publicou o material (`leitores.material`: conteúdo do dicionário, depois os nomes), memorizado. Só informa: nada pede ao usuário.
- `pesquisa_prevista(entradas: Entradas) -> str` — A pesquisa de `identificacao_prevista`.
- `configuracao_da_sessao(s: Sessao, ano: str | None, pesquisa: str=ESCOLAR) -> configuracao.Configuracao` — Padrão + perfil da `pesquisa` + `config/edicoes/<ano>.toml` + o perfil enviado (ou vindo do assistente).
- `abas(entradas: Entradas, cfg: configuracao.Configuracao) -> list[AbaDescoberta]` — Abas descobertas no dicionário, com a configuração `cfg` (memorizado).
- `reconhecimento(s: Sessao, entradas: Entradas, cfg: configuracao.Configuracao) -> Reconhecimento | None` — Relatório de reconhecimento das entradas, com a configuração `cfg` (memorizado).
- `diagnostico(s: Sessao, entradas: Entradas, cfg: configuracao.Configuracao) -> DiagnosticoEdicao` — Pendências para uma edição nova (lê o dicionário inteiro: memorizado).
- `materializar(s: Sessao, entradas: Entradas, pasta: Path) -> tuple[Path, Path | None, Path | None, list[Path]]` — (dicionário, caderno, pasta de questionários, nomes extras para o ano).

### [`interface/paginas/ajuda.py`](../../interface/paginas/ajuda.py)

Página do st.navigation; o conteúdo está em interface/telas/ajuda.py.

### [`interface/paginas/assistente.py`](../../interface/paginas/assistente.py)

Página do st.navigation; o conteúdo está em interface/telas/assistente.py.

### [`interface/paginas/comparar.py`](../../interface/paginas/comparar.py)

Página do st.navigation; o conteúdo está em interface/telas/comparar.py.

### [`interface/paginas/explorar.py`](../../interface/paginas/explorar.py)

Página do st.navigation; o conteúdo está em interface/telas/explorar.py.

### [`interface/paginas/gerar.py`](../../interface/paginas/gerar.py)

Página do st.navigation; o conteúdo está em interface/telas/gerar.py.

### [`interface/paginas/inicio.py`](../../interface/paginas/inicio.py)

Página do st.navigation; o conteúdo está em interface/telas/inicio.py.

### [`interface/telas/__init__.py`](../../interface/telas/__init__.py)

Uma tela por arquivo; cada uma expõe `tela()`, chamada pelo script de `interface/paginas/`.

### [`interface/telas/ajuda.py`](../../interface/telas/ajuda.py)

Tela "Ajuda": a mesma documentação de docs/, para não duplicar texto.

Três abas para quem usa o app (glossário, perguntas frequentes, roteiro de
edição nova) e uma para quem mantém o código, "Documentação para
desenvolvedores", com os guias de docs/desenvolvimento/ e as decisões de
domínio (docs/decisoes.md) no mesmo seletor (a lógica de leitura, busca e
links está em `interface/documentacao.py`).

Público:

- `tela() -> None` — Desenha a página Ajuda.

### [`interface/telas/assistente.py`](../../interface/telas/assistente.py)

Tela "Assistente de nova edição": pendências do pacote → perfil TOML.

O diagnóstico usa a configuração padrão + `config/edicoes/<ano>.toml`, SEM o
perfil que estiver em uso na sessão: o perfil gerado aqui substitui aquele.
O resultado pode ser usado direto no processamento ou baixado para virar
`config/edicoes/<ano>.toml` no repositório.

Público:

- `tela() -> None` — Desenha a página Assistente de nova edição.

### [`interface/telas/comparar.py`](../../interface/telas/comparar.py)

Tela "Comparar edições": o que mudou entre os dicionários de dois anos.

Público:

- `tela() -> None` — Desenha a página Comparar edições.

### [`interface/telas/explorar.py`](../../interface/telas/explorar.py)

Tela "Explorar resultado": qualidade por tabela, variáveis, revisão e prévia.

Depois de processar:
- cartões com quanto cada tabela recebeu de cada fonte;
- tabela de variáveis com busca e filtros ("sem conceito", "pontuação baixa"…);
- detalhe de uma variável: campo do JSON, de onde veio e com que pontuação,
  com a opção de REJEITAR o que um casamento atribuiu;
- aplicar a revisão regera os JSONs e o relatório em memória;
- prévia do censo.html.

Público:

- `tela() -> None` — Desenha a página Explorar resultado.

### [`interface/telas/gerar.py`](../../interface/telas/gerar.py)

Tela "Gerar metadados": o fluxo do ETL_1.0 em cinco etapas visíveis.

1. Enviar insumos (ZIP oficial ou arquivos separados; perfil de edição opcional)
2. Conferir o reconhecimento do pacote
3. Escolher tabelas e opções (com o painel de cobertura e a estimativa de tempo)
4. Processar (progresso, cancelar, log)
5. Baixar o resultado

Mudar qualquer arquivo ou opção depois de processar descarta o resultado.

Público:

- `mostrar_resultado(s: Sessao) -> None` — Etapa 5: mensagens, avisos, log, downloads e resumo do último processamento.
- `tela() -> None` — Desenha a página Gerar metadados (as cinco etapas).

### [`interface/telas/inicio.py`](../../interface/telas/inicio.py)

Tela inicial: o que o app faz, o fluxo e por onde começar.

Público:

- `tela() -> None` — Desenha a página Início.

### [`interface/tema.py`](../../interface/tema.py)

Aparência: estilo, cabeçalho, indicador de etapas e rodapé.

Todo o CSS está em `interface/estilo.css`; as cores-base vêm do tema do
Streamlit (`.streamlit/config.toml`). Textos de título e logo em
`config/interface.toml`.

Público:

- classe `Aparencia` — Textos e logo da interface, de config/interface.toml.
- `aparencia() -> Aparencia` — Lê config/interface.toml uma vez por processo.
- `aplicar_estilo() -> None` — Injeta o CSS de estilo.css e o logo, se configurado.
- `cabecalho(titulo: str, subtitulo: str='') -> None` — Faixa azul de título da página.
- `etapas(itens: list[tuple[str, str]]) -> None` — Indicador horizontal: [(rótulo, estado)], estado em FEITO/ATENCAO/ATUAL/PENDENTE.
- `secao(numero: int | str, titulo: str) -> None` — Título de seção numerado (etapas de Gerar metadados).
- `cartao_arquivo(nome: str, detalhe: str) -> None` — Cartão de um arquivo já enviado (nome e detalhe).
- `rodape() -> None` — Rodapé com o texto de config/interface.toml.
- `tamanho_legivel(n: int) -> str` — Bytes em B/KB/MB/GB, com vírgula decimal.
