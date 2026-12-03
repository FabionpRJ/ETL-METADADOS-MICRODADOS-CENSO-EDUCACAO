# Configuração

O conhecimento de domínio que muda entre edições do Censo fica em `config/`,
em TOML. Este documento descreve cada arquivo, cada chave, o valor padrão e
como um **perfil de edição** muda só o que precisa.

> A configuração padrão reproduz o ETL_1.0 byte a byte. Mudar um valor em
> `config/*.toml` muda o metadado publicado de **todas** as edições; para mudar
> só uma edição, use um perfil (`config/edicoes/<ano>.toml`).

## Ordem de precedência

1. `config/<seção>.toml` — o padrão.
2. `config/edicoes/<ano>.toml` — se existir para o ano detectado da edição.
3. Perfis enviados: o `.toml` enviado na interface (ou gerado pelo Assistente)
   e cada `--perfil` da linha de comando, na ordem.

O de baixo vence. Para ver o resultado da mescla:
`python -m censo_etl configuracao --ano 2026 [--perfil x.toml]`.

## Formato de um perfil

Um perfil é um TOML cujas tabelas têm o nome da seção (o nome do arquivo de
`config/`):

```toml
# config/edicoes/2026.toml
[identificacao]
limiar_nome = 0.5                    # substitui

[tabelas.escola]
apelidos = [["cadastro", "completo"]]   # substitui a lista inteira

[tabelas.avaliacao]                  # tabela nova: todos os campos obrigatórios
fid = "F7"
rotulo = "Avaliação"
base_saida = "tabela_avaliacao"
assinatura = ["avaliacao"]

[acrescentar.valores_especiais]      # estende a lista, sem repetir
marcadores_imputacao = ["valor corrigido"]

[acrescentar.tabelas.escola]
questionarios = [["aluno"]]          # Escola passa a usar também o questionário de Aluno
```

- **Substituir**: uma chave fora de `[acrescentar…]` troca o valor anterior.
  Tabelas TOML são mescladas chave a chave (mudar `tabelas.escola.apelidos` não
  apaga `tabelas.escola.fid`).
- **Acrescentar**: sob `[acrescentar.<seção>…]`, listas recebem os itens novos
  (sem duplicar) e tabelas recebem as chaves novas. Valores simples não entram
  aqui.
- **Validação**: chave desconhecida, tipo errado, `fid` repetido, limiar fora
  de [0, 1], expressão regular inválida ou sem os dois grupos e seção do
  Caderno inexistente são recusados, com a seção, a chave e o perfil.

## `tabelas.toml`

Uma tabela TOML por tabela conhecida. **A ordem do arquivo é a ordem
canônica** (abas lidas, JSONs, desempate). Uma aba que não casa com nenhuma
vira tabela nova (F7, F8, … depois do maior `fid` conhecido).

| Chave | Tipo | Significado |
|---|---|---|
| `fid` | texto `F<n>` | `file_id` no Metadata Editor; único |
| `rotulo` | texto | nome sem dicionário (com dicionário vale o nome da aba, D11) |
| `base_saida` | texto | `ceb<ano>_microdados_<base_saida>` sem dicionário |
| `assinatura` | lista de palavras | todas precisam estar no nome da aba/CSV |
| `questionarios` | lista de listas | uma assinatura por questionário PDF; vários = as questões se somam |
| `secoes_caderno` | lista | seções do Caderno: `escola`, `turma`, `pessoa_fisica` |
| `apelidos` | lista de listas | nomes de aba de outras publicações que equivalem a esta tabela |

Padrão: as seis tabelas de 2025 (escola F1 … curso_tecnico F6), com o apelido
`["unidade", "coleta"]` para Escola (tabela larga de 2023–2024).

As palavras são as do nome **depois** da limpeza de
[identificacao.md](identificacao.md): sem acento, minúsculas, sem ano, plurais
reduzidos, sem as `tokens_ruido`. `"Tabela_Gestor_Escolar_2025"` vira
`{gestor}`; para saber as palavras de um nome, o Assistente as calcula.

## `identificacao.toml`

| Chave | Padrão | Significado |
|---|---|---|
| `limiar_nome` | 0,50 | pontuação mínima de um nome contra uma assinatura |
| `tokens_ruido` | `tabela`, `microdado`, `censo`, `quest`, `v2`, `retificado`… | palavras que não dizem qual tabela é |
| `caderno.limiar` | 0,55 | soma mínima dos pesos para um PDF ser o Caderno |
| `caderno.pesos` | `conceito` 0,6; `orientacao` 0,2; `caderno` 0,15; `cadastro` 0,05 | peso de cada palavra no nome |
| `caderno.tokens_nao_caderno` | `nota`, `parecer`, `leia`… | qualquer uma zera a pontuação |
| `dicionario.token`, `peso`, `bonus` | `dicionario`, 1,0, `{variavel = 0.2}` | pontuação de uma planilha como dicionário |
| `csv.limiar_colunas`, `margem_colunas` | 0,60; 0,15 | identificação de CSV pelo cabeçalho |
| `csv.delimitadores` | `;` `,` tab `|` | separadores candidatos |

## `dicionario.toml`

| Chave | Padrão | Significado |
|---|---|---|
| `titulo_padrao` | "Dicionário de Variáveis" | título da aba quando não há outro |
| `tipos_conhecidos` | Num, Char, Data | fora deles, alerta |
| `tipo_padrao` | Num | célula "Tipo" vazia |
| `sinonimos_tipo` | `{}` | ex. `{ Inteiro = "Num" }` |
| `linhas_procura_cabecalho` | 30 | onde procurar a linha de cabeçalho |
| `essenciais` | ordem, nome, descricao | sem elas, a linha não é cabeçalho |
| `padroes_categoria` | `'^\s*(-?\d+)\s*-\s*(\S.*)$'` (`1 - Federal`, Censo Escolar) e `'^\s*(-?\d+)\s*\.\s+(\S.*)$'` (`1. Sim`, Censo da Educação Superior) | linhas de categoria (código, rótulo); a 1ª que casar vale |
| `colunas.<coluna>` | `igual` / `comeca_com` / `posicao` | como reconhecer `ordem`, `nome`, `descricao`, `tipo`, `tamanho`, `categoria`, `anos` pelo texto normalizado do cabeçalho; `posicao` é o plano B |
| `notas.comeca_com` | `nota` | coluna de notas (opcional) |

O texto normalizado do cabeçalho não tem acento nem pontuação e está em
minúsculas: "Tam.(1)" vira `tam 1`; "Valores possíveis" vira
`valores possiveis`.

## `valores_especiais.toml`

| Chave | Significado |
|---|---|
| `marcadores_imputacao` | trechos que, no rótulo, marcam valor tratado pelo produtor |
| `marcadores_nao_resposta` | trechos que marcam ausência de declaração |
| `frases.imputacao`, `nao_resposta`, `outro` | natureza de cada tipo no texto de `var_imputation` |

Comparação sem acento, sem caixa e com espaço normalizado; basta o rótulo
**conter** o marcador. Seja específico (D1): `nao informad`, não `nao`.

## `casamento.toml`

| Chave | Padrão | Significado |
|---|---|---|
| `questao.limiar` | 0,50 | F1 mínimo descrição ↔ questão |
| `questao.razao_maxima_palavras` | 8 | a questão pode ter até 8× as palavras da descrição |
| `conceito.limiar` | 0,55 | F1 mínimo (estritamente acima) descrição ↔ Caderno |
| `conceito.caracteres_inicio_igual` | 30 | mesmo começo garante… |
| `conceito.pontuacao_inicio_igual` | 0,85 | …pelo menos esta pontuação |

Mudar um limiar por perfil invalida o cache do Caderno daquela execução (a
impressão da configuração entra na impressão digital).

## `formato.toml`

| Chave | Padrão | Significado |
|---|---|---|
| `formato.largura_numerica_padrao` | 8 | sem tamanho no dicionário |
| `formato.decimais` | LATITUDE 6, LONGITUDE 6 | casas decimais por variável |
| `estatisticas.prefixos_continuos` | QT | min/max/média/desvio |
| `estatisticas.nomes_continuos` | LATITUDE, LONGITUDE | idem |
| `estatisticas.prefixos_identificador` | CO, NU, ID | nenhuma estatística |
| `estatisticas.nomes_identificador` | NO_ENTIDADE | idem |

## `textos.toml`

| Chave | Padrão |
|---|---|
| `prefixo_edicao` | `ceb` |
| `universo` | `Escola de Educação Básica declarada em {ano}` |
| `universo_sem_ano` | `Escola de Educação Básica declarada no Censo Escolar` |
| `marcadores_educacao_superior` | `["educacao superior", "censup"]` — no nome do dicionário ou do zip, indicam o Censo da Educação Superior |
| `universo_educacao_superior` | `Instituição de Educação Superior (IES), pública ou privada, declarada em {ano}` |
| `universo_educacao_superior_sem_ano` | `Instituição de Educação Superior (IES), pública ou privada, declarada no Censo da Educação Superior` |
| `coletado_um_ano` | `Coletado em {ano}` |
| `coletado_intervalo` | `Coletado em: {inicio}–{fim}` |
| `descontinuada` | `Variável descontinuada no ano de {ano}.` |

## `interface.toml`

Só aparência (título, subtítulo, rodapé, o caminho de um logotipo e
`repositorio_url`, o endereço do repositório no GitHub, que transforma os
caminhos de código da aba "Documentação para desenvolvedores" em links). Não
afeta os metadados e não aceita perfil. Use só uma marca que você tenha
autorização para usar.

## O que continua em código

Expressões que dependem de lógica, não de redação: a nota de aplicabilidade
(`- Não se aplica…`), a auditoria de notação nova de categoria e de sentinelas,
a leitura tipográfica do Caderno e dos questionários (`leitores/pdf/`), as
stopwords dos casamentos e a regra de pontuação F1.
