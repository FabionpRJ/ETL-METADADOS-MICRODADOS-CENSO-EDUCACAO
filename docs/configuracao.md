# Configuração

O conhecimento de domínio que muda entre edições do Censo fica em `config/`,
em TOML. Este documento descreve cada arquivo, cada chave, o valor padrão e
como um **perfil de edição** muda só o que precisa.

> A configuração padrão reproduz o ETL_1.0 byte a byte. Mudar um valor em
> `config/*.toml` muda o metadado publicado de **todas** as edições; para mudar
> só uma edição, use um perfil (`config/edicoes/<ano>.toml`).

## Ordem de precedência

1. `config/<seção>.toml` — o padrão (Censo Escolar).
2. `config/pesquisas/<pesquisa>.toml` — o perfil da pesquisa, quando não é o
   Censo Escolar (hoje, `educacao_superior.toml`; ver abaixo).
3. `config/edicoes/<ano>.toml` — se existir para o ano detectado da edição.
4. Perfis enviados: o `.toml` enviado na interface (ou gerado pelo Assistente)
   e cada `--perfil` da linha de comando, na ordem.

O de baixo vence. Para ver o resultado da mescla:
`python -m censo_etl configuracao --ano 2026 [--pesquisa educacao_superior] [--perfil x.toml]`.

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
| `sinonimos_tipo` | `{ Date = "Data" }` | ex. `{ Inteiro = "Num" }`; a comparação com `tipos_conhecidos` também ignora a caixa (`num` é `Num`) |
| `saida_completa` | `false` | grava nos metadados tudo o que o dicionário traz (D18; especificacao.md §7.1). `false` mantém a saída idêntica ao 1.0; o perfil da Educação Superior liga |
| `linhas_procura_cabecalho` | 30 | onde procurar a linha de cabeçalho |
| `essenciais` | ordem, nome, descricao | sem elas, a linha não é cabeçalho |
| `padroes_categoria` | `'^\s*(-?\d+)\s*-\s*(\S.*)$'` (`1 - Federal`, Censo Escolar) e `'^\s*(-?\d+)\s*\.\s+(\S.*)$'` (`1. Sim`, Censo da Educação Superior) | linhas de categoria (código, rótulo); a 1ª que casar vale |
| `colunas.<coluna>` | `igual` / `comeca_com` / `posicao` | como reconhecer `ordem`, `nome`, `descricao`, `tipo`, `tamanho`, `categoria`, `anos` pelo texto normalizado do cabeçalho; `posicao` é o plano B |
| `notas.comeca_com` | `nota` | coluna de notas (opcional) |
| `colunas_opcionais.observacao` | `comeca_com = ["observacao"]` | colunas que só alguns dicionários têm, só pelo texto (sem `posicao`, sem alerta quando faltam). Hoje, "Observação" (Educação Superior), gravada em `var_notes` |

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
| `variaveis_educacao_superior` | `["CO_IES"]` — se o nome não diz, um dicionário com uma destas variáveis é do Censo da Educação Superior |
| `universo_educacao_superior` | `Instituição de Educação Superior (IES), pública ou privada, declarada em {ano}` |
| `universo_educacao_superior_sem_ano` | `Instituição de Educação Superior (IES), pública ou privada, declarada no Censo da Educação Superior` |
| `coletado_um_ano` | `Coletado em {ano}` |
| `coletado_intervalo` | `Coletado em: {inicio}–{fim}` |
| `descontinuada` | `Variável descontinuada no ano de {ano}.` |
| `coletado_anos` | `Coletado em: {anos}` — saída completa: os anos exatos, com as lacunas |
| `marca_coleta` | `Marcação "{valor}" na matriz "Coleta por ano" em: {anos}` — saída completa |
| `destaque` | `Destaque no dicionário: {destaque}.` — saída completa |
| `nota_fora_das_colunas` | `{texto}` — saída completa |
| `legenda` | `Legenda de destaques do dicionário: {itens}.` — saída completa, em `datafile.notes` |
| `outro_titulo` | `Título também presente na aba: {titulo}` — saída completa, em `datafile.notes` |

### `[textos.censo_html]`: o guia dos microdados

Títulos e textos do `censo.html` ([decisoes.md](decisoes.md) D20). Entram na
página já escapados e no bloco `meta` do app-data; o perfil da pesquisa os
sobrescreve em `[textos.censo_html]`.

| Chave | Censo Escolar (padrão) | Educação Superior (perfil) |
|---|---|---|
| `titulo` | `Guia dos Microdados do Censo Escolar {ano}` | `Guia dos Microdados do Censo da Educação Superior {ano}` |
| `subtitulo` | `Dicionário de variáveis, conceitos, quadros de referência e questionários da coleta` | `Dicionário de variáveis e formulários de coleta (Anexo II, módulos IES, Curso, Docente e Aluno)` |
| `fonte` | `Dicionário de Dados da Educação Básica, Caderno de Conceitos e questionários do INEP` | `Dicionário de Dados do Censo da Educação Superior e formulários do Anexo II do INEP` |
| `unidade` | `escola / matrícula / turma / docente / gestor` | `IES / curso / docente / aluno` |
| `nome_curto` | `Censo Escolar` | `Censo da Educação Superior` |
| `modos` | Glossário, Dicionário, Quadros, Questionários | Dicionário, Questionários |

`{ano}` é a edição (a mesma do prefixo `ceb2025_…`); sem ano conhecido, ele
some do título. `modos` é a lista dos botões, na ordem, como
`{ chave = "dicionario", rotulo = "Dicionário de Variáveis" }`; as chaves são
`conceitos`, `dicionario`, `quadros` e `questionarios`. Os modos do Caderno
(`conceitos`, `quadros`) somem quando o material não tem Caderno
(`tem_caderno` do módulo de PDF), e todo modo some se a sua fonte vier vazia.

## `pesquisas/educacao_superior.toml`

O perfil do Censo da Educação Superior ([decisoes.md](decisoes.md) D18),
aplicado logo depois do padrão quando a pesquisa é a Educação Superior —
pelo nome do dicionário ou do zip, pelo conteúdo do dicionário ou por
`--pesquisa educacao_superior`. Tem o formato de um perfil, com uma
diferença: a seção `[tabelas]` **substitui o registro inteiro** (num perfil de
edição, ela se mescla), porque as tabelas da Educação Superior não são as do
Censo Escolar.

| Seção | Valor |
|---|---|
| `[tabelas.*]` | `ies` F1, `local_oferta` F2, `biblioteca` F3, `laboratorio` F4, `curso` F5, `docente` F6, `aluno` F7; sem questionário e sem seção do Caderno |
| `[textos] prefixo_edicao` | `ces` |
| `[textos.censo_html]` | títulos e modos do guia da Educação Superior (tabela acima) |
| `[dicionario] saida_completa` | `true` |
| `[acrescentar.identificacao] tokens_ruido` | `superior`, `sup`, `ed`, `censup`, `cadastro` |

Os perfis de edição e os enviados vêm por cima dele, como no Censo Escolar.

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
