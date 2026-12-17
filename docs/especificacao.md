# Especificação

O que o ETL recebe, o que produz e as regras que definem cada campo. É o
contrato do serviço: mudar qualquer coisa aqui muda o metadado publicado. O
motivo de cada regra está em [decisoes.md](decisoes.md) e em
[historico.md](historico.md).

> **ETL_2.0.** O contrato é o mesmo do ETL_1.0, comprovado byte a byte pelo
> teste de paridade (`pytest -m lento`). O que mudou de lugar: os valores que
> eram constantes no código (tabelas, palavras, marcadores, limiares, textos)
> estão em `config/*.toml` ([configuracao.md](configuracao.md)); o que é novo:
> perfis de edição (§10), revisão manual de casamentos (§11) e os comandos
> `comparar`, `assistente` e `configuracao` (§12).

## 1. Visão geral

```
dicionário .xlsx  (obrigatório) ─┐
Caderno de Conceitos .pdf (opc.) ├─► ETL ─► json/ceb2025_microdados_tabela_<t>_import_metadata_editor.json
questionários .pdf (opcionais)  ─┘          ceb2025_censo.html
                                            ceb2025_relatorio_casamento.csv
```

O ETL produz os metadados consumidos pelo **World Bank Metadata Editor**. É um
produtor de arquivos independente: não conhece o endereço do Metadata Editor;
sua saída é um `.zip` importado depois por outro processo ou pessoa.

- **Só o dicionário é obrigatório.** Caderno e questionários enriquecem os
  metadados; sem eles o pipeline roda e os campos correspondentes ficam vazios.
- **Os microdados (CSVs) não são insumo.** Do ZIP oficial do INEP só saem
  `.xlsx`, `.xls` e `.pdf`. Por isso `case_count` sai **0** em todos os JSONs.
- As ferramentas standalone de `.sav` (§9) partem dos JSONs e, para popular, dos
  CSVs. Não fazem parte do serviço.

## 2. As seis tabelas

Descritas em [config/tabelas.toml](../config/tabelas.toml). A ordem abaixo é
a canônica (abas lidas, JSONs, desempate da identificação).

| Chave | Aba do dicionário (2025) | Questionário | FID | Nome (da aba) | Base do nome de saída |
|---|---|---|---|---|---|
| `escola` | Tabela_de_Escola | Escola | F1 | Tabela de Escola | `tabela_de_escola` |
| `matricula` | Tabela_de_Matrícula | Aluno | F2 | Tabela de Matrícula | `tabela_de_matricula` |
| `docente` | Tabela_de_Docente | Profissional Escolar | F3 | Tabela de Docente | `tabela_de_docente` |
| `turma` | Tabela_de_Turma | Turma | F4 | Tabela de Turma | `tabela_de_turma` |
| `gestor` | Tabela_de_Gestor | Gestor Escolar | F5 | Tabela de Gestor | `tabela_de_gestor` |
| `curso_tecnico` | Tabela_Curso_Técnico | Turma | F6 | Tabela Curso Técnico | `tabela_curso_tecnico` |

**O nome da tabela é o nome da aba** (`dicionario.nome_de_aba`,
`edicao.base_saida_de_aba`): em 2022 a aba `Cadastro_Escolas` é Escola (F1) e
sai como "Cadastro Escolas" / `ceb2022_microdados_cadastro_escolas_*`. Os nomes
de `config/tabelas.toml` só valem sem dicionário.

`curso_tecnico` compartilha o questionário de Turma, o único não numerado do
conjunto (§6.2). A identificação de arquivos e abas não depende dos nomes acima
— ver [identificacao.md](identificacao.md).

### 2.1 Tabelas do Censo da Educação Superior

O dicionário da Educação Superior tem outras abas. Quando a pesquisa é a
Educação Superior (pelo nome do dicionário ou do zip, pelo conteúdo do
dicionário — variável `CO_IES` — ou por `--pesquisa educacao_superior`), o
registro acima é **substituído** pelo de
[config/pesquisas/educacao_superior.toml](../config/pesquisas/educacao_superior.toml)
([decisoes.md](decisoes.md) D18). Nenhuma tem questionário PDF nem seção do
Caderno associados.

| Chave | Aba do dicionário | FID | Base do nome de saída |
|---|---|---|---|
| `ies` | Tabela_de_IES | F1 | `tabela_de_ies` |
| `local_oferta` | Tabela_de_Local_Oferta | F2 | `tabela_de_local_oferta` |
| `biblioteca` | Tabela_de_Biblioteca | F3 | `tabela_de_biblioteca` |
| `laboratorio` | Tabela_de_Laboratorio | F4 | `tabela_de_laboratorio` |
| `curso` | Tabela_de_Curso | F5 | `tabela_de_curso` |
| `docente` | Tabela_de_Docente | F6 | `tabela_de_docente` |
| `aluno` | Tabela_de_Aluno | F7 | `tabela_de_aluno` |

## 3. Interface (`app.py` e `interface/`)

`streamlit run app.py`. Seis páginas na barra lateral: **Início**, **Gerar
metadados**, **Explorar resultado**, **Assistente de nova edição**, **Comparar
edições** e **Ajuda** (glossário, perguntas frequentes, roteiro de edição nova,
decisões e a **Documentação para desenvolvedores**, lidos de `docs/`). Arquivos enviados e escolhas ficam na sessão
(`interface/estado.py`), fora dos widgets: trocar de página não os apaga.

### 3.1 Gerar metadados

Coleta os insumos, gera os metadados em diretório temporário e devolve
`censo_escolar_metadados.zip`. Um indicador no topo mostra as cinco etapas
(concluída ✓ / com pendências ! / em andamento / não iniciada), em texto e em
cor.

**1. Enviar insumos**

- **ZIP oficial do INEP** — um upload. A prévia lê só o índice central do zip
  (`insumos.inspecionar_zip`) com a mesma função da extração real
  (`classificar_nomes`), então não pode discordar dela. O dicionário é lido de
  dentro do zip (`ler_membro_zip`) para listar as tabelas. Na execução, só
  `.xlsx`/`.xls`/`.pdf` são extraídos; os CSVs aparecem na prévia como
  ignorados. Zip corrompido ou sem dicionário → erro explícito.
- **Arquivos separados** — dicionário obrigatório; Caderno e questionários,
  cada um atrás de um checkbox que mostra/esconde o uploader. Checkbox marcado
  sem arquivo **bloqueia** ("Aguardando: … Envie o(s) arquivo(s) ou desmarque a
  opção correspondente."). Uploads vão para disco com o **nome original**, que
  identifica questionário e ano.
- Arquivo enviado vira um cartão com nome e tamanho e o botão **Trocar**.
- **Perfil de edição (opcional)** — um `.toml` (§10), enviado ou vindo do
  Assistente. Perfil inválido → erro dizendo arquivo e chave.

Sem dicionário a tela para em "Aguardando o dicionário de variáveis (.xlsx)."

**2. Conferir reconhecimento.** O relatório de reconhecimento
([identificacao.md](identificacao.md)) com a **confiança** de cada decisão
(pontuação × mínimo exigido; "por pouco" quando a folga é menor que 0,10). Se
o assistente acha pendências de edição nova, a tela avisa e aponta para ele.

**3. Tabelas e opções.** As tabelas oferecidas vêm das **abas do dicionário**
(`tabelas_do_dicionario`, ordem canônica), com o `fid` no rótulo. Nenhuma aba
reconhecida → erro. Multiselect com "Selecionar todas"/"Limpar seleção"; a
seleção é filtrada quando outro dicionário traz outras abas. Nenhuma tabela →
aviso e parada. Opções: gerar o `censo.html` (padrão ligado) e incluir os
questionários nele — desabilitado e **travado em falso** sem questionário ou
sem HTML; **Saída completa do dicionário** (§7.1, D18) — desligada no Censo
Escolar e marcada e travada na Educação Superior. **Painel de cobertura**: ✅/❌ para dicionário, Caderno
(`var_concept`) e questionários (`var_qstn_qstnlit`), e a nota fixa de que
`case_count` sai 0. **Estimativa de tempo** (`servico.texto_estimativa`).

**4. Processar.** Barra de progresso alimentada pelo pipeline
(`progresso(fração, mensagem)`) com tempo decorrido; botão **Cancelar**
(interrompe no próximo ponto de verificação — exceções de controle do
Streamlit não são capturadas); janela de log com as últimas 50 linhas e
indicador das omitidas. Erro → mensagem acionável (`servico.explicar_erro`),
traceback no log da sessão e no log do servidor (logger `app`).

**5. Baixar resultado.** Mensagem com nº de JSONs, presença do HTML e duração;
avisos **persistentes** para ano não determinado, Caderno ausente e
questionários ausentes; perfis aplicados; avisos do processamento e log
inteiro; botão de download do ZIP (`on_click="ignore"`: não reexecuta o
script); downloads avulsos de cada arquivo; **resumo para copiar**
(`servico.resumo_para_copiar`); "Processar novo arquivo".

Mudar qualquer arquivo ou opção depois de processar **descarta o resultado**
(`servico.assinatura`). O pacote contém só `json/*_import_metadata_editor.json`,
o `censo.html` e o relatório — os caches ficam de fora.

### 3.2 Explorar resultado

Só com um resultado na sessão. Três abas:

- **Qualidade por tabela** — `analise.qualidade`: % de variáveis com conceito,
  pergunta literal, definição e orientação, e nº com valores especiais;
  questionário(s) usado(s).
- **Variáveis e revisão** — tabela com busca, filtro por tabela, filtros
  ("sem conceito", "sem pergunta", "sem definição", "com valor especial",
  "com casamento rejeitado") e limite de pontuação. Clicar numa linha mostra
  cada campo semântico com a fonte, a pontuação e o bloco do Caderno que
  venceu, o objeto completo da variável no JSON e a opção **Rejeitar** (§11).
- **censo.html** — a página do pacote, navegável.

### 3.3 Assistente de nova edição e Comparar edições

Ver §10 e [nova_edicao.md](nova_edicao.md). O Assistente diagnostica o
pacote com a configuração padrão + `config/edicoes/<ano>.toml` (sem o perfil
em uso), lista as pendências com opções e gera o perfil; **Usar este perfil
no processamento** o coloca na sessão. Comparar edições aceita `.xlsx` ou ZIP
dos dois anos e mostra pares de tabelas, contagens e diferenças por variável,
com download em CSV.

## 4. Ano da edição e nomes de saída

```
ceb2025_microdados_tabela_de_gestor_import_metadata_editor.json
└┬┘└─┬┘ └────┬───┘ └───────┬───────┘
 │   │       │             └─ nome da aba do dicionário, sem acento, em minúsculas
 │   │       └─ fixo
 │   └─ ano da edição (vazio se não determinado)
 └─ "ceb" (Censo da Educação Básica)
```

| Artefato | Nome | Gerado pelo serviço |
|---|---|---|
| metadados | `ceb2025_microdados_tabela_<base>_import_metadata_editor.json` | sim |
| guia dos microdados | `ceb2025_censo.html` | sim |
| auditoria | `ceb2025_relatorio_casamento.csv` | sim |
| dados | `ceb2025_microdados_tabela_<base>.sav` | não — só declarado em `datafile.file_name` |

Vale para qualquer insumo: um pacote no formato antigo (`Tabela_Escola_2025.csv`)
também sai nesta convenção. Sem ano: `ceb_microdados_tabela_*`, **nunca um ano
inventado**, com aviso pedindo que o dicionário seja renomeado.

No Censo da Educação Superior o prefixo é `ces` (`ces2024_microdados_tabela_de_ies_…`,
`ces2024_censo.html`), do perfil da pesquisa (D18).

**De onde vem o ano** (`edicao.detectar_ano_censo`): `NU_ANO_CENSO` nos dados
(qualquer coluna com `ANO_CENSO`, lendo só a 1ª linha) → ano no nome dos CSVs →
ano nos nomes extras; entre candidatos vence o mais frequente. O serviço não lê
CSV, então só o último passo se aplica.

**Cascata** (`detectar_ano_em_cascata`), usada pela interface e pelo CLI:
primeiro **só o dicionário**; se ele não tiver ano, Caderno, questionários e o
nome do zip. O ano é detectado uma vez e passado ao pipeline.

## 5. Leitura do dicionário

Em [censo_etl/leitores/dicionario.py](../censo_etl/leitores/dicionario.py); sinônimos
de cabeçalho, padrões de categoria e tipos em [config/dicionario.toml](../config/dicionario.toml).

- Cabeçalho: primeira linha cuja coluna 0 é `"N"`. Título: primeira célula
  acima contendo "Dicionário de Variáveis" (espaços normalizados), senão esse
  texto. As outras células com esse texto ficam em `titulos`.
- Colunas opcionais (`dicionario.colunas_opcionais`): "Observação", do
  dicionário da Educação Superior, é lida se o cabeçalho a nomeia (pode estar
  antes de "Coleta por ano"; a matriz começa onde está "Coleta"); a falta não
  gera alerta. O texto mantém as quebras de linha.
- Linha seguinte ao cabeçalho: anos de coleta a partir da coluna 6 até a
  primeira vazia, lidos como `"20" + valor`. A coluna seguinte é "Notas".
- Linha de variável: coluna 0 numérica e nome não vazio. Tipo padrão `"Num"`;
  tamanho só se numérico; descrição e notas com espaço normalizado; anos de
  coleta em minúsculas (`"s"`/`"n"`).
- Tipo: célula vazia → `tipo_padrao` (`Num`); grafia em `sinonimos_tipo` vira
  o tipo conhecido (padrão: `Date` → `Data`, do dicionário da Educação
  Superior); a comparação ignora a caixa (`num` é `Num`).
- Categorias (`parse_categoria`): linha que casa com um dos
  `padroes_categoria` (padrão: `1 - Federal`, do Censo Escolar, e `1. Sim`, do
  Censo da Educação Superior) vira código; `- Não se aplica…` e `(.) Não
  aplicável…` (o "." marca o valor ausente no Censo Superior) viram nota de
  aplicabilidade; linha sem padrão continua a anterior (ou vira
  nota, se for a primeira).
- `ano_dicionario` = última coluna de anos de coleta.
- **Nada da aba é descartado** (D18): a legenda de cores acima do cabeçalho
  (célula pintada seguida de texto) vira `legenda`, e cada linha guarda os
  rótulos das cores que a pintam em `destaques` — pintada no nome, a variável
  toda ("Variável nova"); senão, onde ("… (descrição)", "… (em 2025)"); o
  texto de células fora de todas as colunas conhecidas vai para
  `notas_fora_das_colunas`; linhas que não são variável (o rodapé "Notas:
  1) Tamanho do campo…") e textos soltos acima do cabeçalho, para
  `notas_tabela`. Quais desses vão para os metadados é decisão da saída
  (§7.1).
- Pesquisa pelo conteúdo (`pesquisa_do_dicionario`): uma variável de
  `textos.variaveis_educacao_superior` (`CO_IES`) em qualquer aba = Educação
  Superior.
- Abas não reconhecidas: aviso e ignoradas.
- O dicionário é **sempre lido inteiro**; o recorte vem depois (§8).

## 6. Fontes opcionais

### 6.1 Caderno de Conceitos

Duas leituras do mesmo PDF, cada uma com seu cache (§8):

| Leitura | Módulo | Estrutura | Alimenta |
|---|---|---|---|
| por seção | `leitores/pdf/ceb/caderno_secoes.py` | blocos CONCEITOS/ORIENTAÇÕES das seções escola, turma, pessoa física | `var_txt`, `var_qstn_ivuinstr` |
| por conceito | `leitores/pdf/ceb/caderno_conceitos.py` + `caderno_quadros.py` | conceitos com seção, definição, categorias e destaques (pela tipografia); 6 quadros de referência | `censo.html`, `var_concept` |

Cada tabela casa com as seções do Caderno que lhe correspondem (escola →
escola; matrícula, docente, gestor → pessoa física; turma, curso técnico →
turma). Falha na extração é graciosa: segue sem Caderno, com aviso.

### 6.2 Questionários

`leitores/pdf/ceb/questionarios.py` devolve `[{"numero", "texto"}]`:

- Questões numeradas (`1 - Nome completo`), descartando texto ilegível e linhas
  com várias questões mescladas.
- Sem nenhuma numerada: **extração por layout** — o corpo de fonte dos rótulos
  é o tamanho, entre os maiores que o mais frequente, que rende mais linhas
  substantivas. `numero` fica vazio. (Turma rende 16 rótulos.)
- Nada extraído → aviso.
- A leitura é memorizada por caminho (o PDF de Turma serve três usos).

**Censo da Educação Superior** (D19): `leitores/pdf/ces/questionarios.py`
devolve o mesmo `[{"numero", "texto"}]` para os formulários do Anexo II
("MÓDULO IES/CURSO/DOCENTE/ALUNO"), que não numeram e põem dois rótulos por
linha. Alternativa é o trecho com marcador (círculo) logo à esquerda; caem
fora cabeçalho de página, título de seção em negrito ou caixa alta, texto
sobreposto e fragmentos; rótulo em duas linhas é juntado. `numero` fica vazio.
O formulário de IES serve IES, Local de Oferta, Biblioteca e Laboratório. A
Educação Superior não tem Caderno: os campos dele não se aplicam e não há
aviso de ausência. Qual leitor roda é decidido por
`leitores/pdf/despacho.py` a partir do material identificado
(`leitores/material.py`).

### 6.3 Casamentos

Em [censo_etl/enriquecimento/casamento.py](../censo_etl/enriquecimento/casamento.py);
limiares em [config/casamento.toml](../config/casamento.toml). Todos por
similaridade; sem casamento acima do limiar, a variável fica sem o campo.

| Casamento | Pontuação | Limiar |
|---|---|---|
| descrição ↔ questão | F1 entre palavras específicas; exige todas (≤ 2 palavras) ou 2 (≥ 3); questão ≤ 8× a descrição | ≥ 0,50 |
| descrição ↔ bloco/conceito do Caderno | F1 de tokens; mesmo começo (30 caracteres normalizados) garante 0,85 | > 0,55 |

Para `var_concept`, título idêntico (normalizado) à descrição vence antes da
similaridade. O casamento com as questões é resolvido **uma vez** por variável e
reaproveitado no JSON, no log e no relatório.

## 7. Saídas

### 7.1 JSON de importação

`{"datafile": {...}, "variables": [...]}`, `ensure_ascii=False`, `indent=2`.

`datafile`: `file_id` e `fid` (F1–F6; F1–F7 na Educação Superior), `file_name`
(nome do `.sav` na convenção — é por ele que o Metadata Editor amarra o
metadado ao arquivo de dados), `labl` (título da aba), `var_count`,
`case_count: 0`. Na **saída completa** (D18), também `notes`: os títulos além
do primeiro ("Título também presente na aba: …"), a legenda de cores ("Legenda
de destaques do dicionário: …") e as linhas soltas da aba (o rodapé), por `\n`.

**Saída completa** (`dicionario.saida_completa`; sempre na Educação Superior,
opcional no Censo Escolar por perfil, `--completo` ou pela interface): grava
nos metadados tudo o que a leitura guarda (§5). Desligada, o JSON do Censo
Escolar é o do ETL_1.0.

Cada variável tem **35 campos**, nesta ordem: `uid`, `sid`, `fid`, `vid`,
`name`, `labl`, `sort_order`, `var_intrvl`, `loc_width`, `var_invalrng`,
`var_valrng`, `var_sumstat`, `var_catgry`, `var_catgry_labels`, `var_format`,
`var_format_original`, `file_id`, `interval_type`, `sum_stats_options`,
`var_concept`, `var_wgt_id`, `var_universe`, `var_txt`, `var_security`,
`var_notes`, `var_respunit`, `var_qstn_preqtxt`, `var_qstn_qstnlit`,
`var_qstn_postqtxt`, `var_forward`, `var_backward`, `var_qstn_ivuinstr`,
`var_codinstr`, `var_imputation`, `var_derivation`.

| Campo | Regra |
|---|---|
| `uid` / `vid` / `sort_order` | índice 1-based / `V{i}` / `i-1`, como texto |
| `sid` | `fid` sem o `F` |
| `name`, `labl` | nome e descrição do dicionário |
| `var_format` (= `var_format_original`) | `Char`/`Data` → `A{tamanho or 1}`, `is_date` só em `Data`; numérico → `F{largura}.{casas}` (`formato.formato_numerico`; LATITUDE/LONGITUDE com 6 casas, largura ≥ casas + 2) |
| `loc_width` | tamanho do dicionário (padrão 8, mínimo 1) |
| `var_catgry_labels` | **todos** os códigos, inclusive os especiais, ordenados |
| `var_invalrng.values` | códigos especiais (§7.2), como texto, ordenados |
| `var_imputation` | descrição dos códigos especiais (§7.2) |
| `sum_stats_options` | na ordem: `Data` → min/max; `NO_ENTIDADE` → nada; LATITUDE/LONGITUDE ou prefixo `QT_` → min/max/mean/stdev; alguma categoria **real** → freq; `Num` sem prefixo `CO_`/`NU_`/`ID_` → min/max/mean/stdev. `missing`/`vald` sempre; pesos nunca |
| `var_intrvl` / `interval_type` | `"contin"` se `mean`, senão `"discrete"` |
| `var_universe` | `"Escola de Educação Básica declarada em {ano do dicionário}"`; sem ano, `"Escola de Educação Básica declarada no Censo Escolar"`. No Censo da Educação Superior (D5): `"Instituição de Educação Superior (IES), pública ou privada, declarada em {ano do dicionário}"`; sem ano, `"Instituição de Educação Superior (IES), pública ou privada, declarada no Censo da Educação Superior"` |
| `var_notes` | por `\n`: notas do dicionário; a "Observação" (só no dicionário da Educação Superior); `"Coletado em 2025"` ou `"Coletado em: 2019–2025"`; `"Variável descontinuada no ano de {ano}."` se a coluna do ano do dicionário for `"n"`. Na saída completa, nesta ordem: notas, observação, textos fora das colunas, notas da Categoria (`Não aplicável para escolas públicas`, `(.) Não aplicável (…)`), destaques (`"Destaque no dicionário: Variável nova."`), anos exatos com as lacunas (`"Coletado em: 2009–2012, 2015–2025"`), outras marcações da matriz (`Marcação "-" na matriz "Coleta por ano" em: 2007`) e a descontinuidade |
| `var_txt` | definição do Caderno; na falta, a descrição do dicionário |
| `var_qstn_ivuinstr` | orientação do Caderno e destaque "Importante!"/"Você sabia?", nessa ordem, por `\n` |
| `var_concept` | `[[{"concept": <título em Title Case>, "vocab": "", "vocabURI": ""}]]`, ou `[[]]` |
| `var_qstn_qstnlit` | questão casada |
| demais | vazios fixos |

### 7.2 Valores especiais

O dicionário lista, na coluna de categorias, códigos que **não são
categoria**. Em 2025:

| Código | Rótulo no dicionário | Variáveis | Tipo |
|---|---|---:|---|
| `88888` | "registro com marcação de valor extremo (…)" | 26 `QT_*` | imputação |
| `9` | "Não informado" | 20 `TP_*` | não-resposta |
| `99999999999999` | "Sem declaração" | 2 de CNPJ | não-resposta |

- **O rótulo decide, nunca o número** (`classificar_codigo_especial`): sem
  acento, sem caixa, espaço normalizado, contra `MARCADORES_IMPUTACAO` e depois
  `MARCADORES_NAO_RESPOSTA`. Os marcadores são específicos (`"nao informad"`,
  não `"nao"` — "Não oferece" é categoria real).
- Os dois tipos vão para `var_invalrng` **e** `var_imputation`; o rótulo
  continua em `var_catgry_labels`.
- `var_imputation`: para cada código, `Código {c}: {natureza}; no dicionário de
  variáveis, “{rótulo}”.`, unidos por espaço, sem frase de abertura.
- Códigos especiais não contam como categoria em `sum_stats_options` (os CNPJ
  não pedem frequência).
- **Auditoria**: código com cara de sentinela (repetição de 8 ou 9 com 2+
  dígitos) cujo rótulo não casou com nenhum marcador gera aviso nomeando
  variável, código e rótulo.

Efeito: 88888 dentro da média de "quantidade de televisões" é a diferença
entre 3,4 e 4.317,0.

### 7.3 Relatório de casamento

`ceb<ano>_relatorio_casamento.csv`, `;`, `utf-8-sig` (abre direto no Excel
pt-BR), uma linha por variável das tabelas processadas:

```
tabela;variavel;descricao;conceito;tem_var_txt;questao;score_questao;valores_especiais
```

`tem_var_txt` é `sim` ou vazio; `score_questao` tem 3 casas (vazio sem
questão); `valores_especiais` é `88888=imputacao 9=nao_resposta`. **Revise
antes de publicar**: boa parte dos metadados semânticos vem de similaridade.

Só quando houve revisão manual (§11) o relatório ganha uma 9ª coluna,
`revisao`, com o que foi rejeitado em cada variável
(`rejeitado: conceito, questao`) e vazia nas demais. Sem revisão, o arquivo é
byte a byte o do ETL_1.0.

### 7.4 censo.html

Guia dos microdados: página autocontida e sem rede (template em
`censo_etl/saidas/templates/censo_template.html`, novo no 2.0 —
[decisoes.md](decisoes.md) D20, que substitui D14). Os dados vão em
`<script id="app-data" type="application/json">`, com `</` escapado:

| Chave | Item | Origem |
|---|---|---|
| `conceitos` | `conceito`, `secao`, `definicao`, `categorias`, `destaques` | Caderno |
| `quadros` | `id`, `titulo`, `cols`, `labels`, `rows` | Caderno (anexos) |
| `questionarios` | `id`, `titulo`, `perguntas` | PDFs, um por arquivo (Turma aparece uma vez) |
| `dicionario` | `id`, `titulo`, `fonte`, `variaveis` | dicionário (todas as abas) |
| `meta` | `pesquisa`, `nome_curto`, `ano`, `titulo`, `subtitulo`, `fonte`, `unidade`, `gerado_em`, `versao_etl`, `contagens`, `valores_especiais` | configuração e contagens (sempre a última chave) |

As quatro primeiras chaves são idênticas às do ETL_1.0 com a configuração
padrão (a paridade compara só elas: `tests/comparacao.py:comparar_app_data`).
`meta.contagens` tem `tabelas`, `variaveis`, `conceitos`, `quadros`,
`questionarios` e `perguntas`; `meta.valores_especiais`, os códigos especiais
achados nas categorias (pelo rótulo, como em D1), um por código, e o
"(.) Não aplicável", para a legenda da página inicial; `meta.ligacoes`, os
questionários de cada tabela e o conceito casado a cada variável (o mesmo de
`var_concept`). `gerado_em` respeita `SOURCE_DATE_EPOCH`.

Cada modo da página só aparece se sua fonte veio preenchida; a página abre em
"Sobre este guia" (fontes, um cartão por tabela, como ler uma variável e a
legenda dos valores especiais). O endereço guarda modo, aba, variável, busca e
filtros (`#dicionario/aluno/TP_COR_RACA`, `#dicionario/aluno?q=cor&tipo=Num`),
então um link leva direto ao mesmo ponto. O dicionário desenha só a tabela
ativa, em lotes de 150 cartões, e monta o corpo de cada cartão na primeira vez
que ele abre; a busca ignora acentos e espera 150 ms depois da última tecla.
A página não carrega nada da rede: fontes do sistema, sem `@import` nem link
externo.

Na saída completa, `notas` de cada variável traz também a observação, os
textos fora das colunas, os destaques e as outras marcações da matriz
(`universo` traz os anos exatos), e cada tabela ganha a chave `notas` (as
mesmas de `datafile.notes`). Título, subtítulo, fonte e botões de modo vêm de
`[textos.censo_html]` ([configuracao.md](configuracao.md)), por pesquisa.

### 7.5 Avisos por tabela

Além da linha de resumo, o log avisa quando uma tabela fica sem questão
disponível, tem questões mas nenhuma casou, fica sem nenhum conceito, e resume
os valores especiais. É por esses avisos que se percebe uma mudança do INEP.

## 8. Recorte e caches

**O recorte vale para os artefatos por tabela, não para o documento de
consulta.** `tabelas_alvo` restringe os JSONs e o relatório; o `censo.html`
recebe todas as abas, o Caderno inteiro e todos os questionários. Tabela pedida
sem aba → aviso; nenhuma → erro.

Os dois caches do Caderno ficam na pasta de saída:

| Arquivo | Conteúdo | Impressão digital |
|---|---|---|
| `caderno_conceitos_metadados.json` | blocos por seção alinhados por variável | PDF + nomes das variáveis |
| `censo_html_dados.json` | `conceitos` + `quadros` | PDF |

Formato `{"_fingerprint": "<16 hex>", "dados": ...}`. A impressão digital
(SHA-256 de `VERSAO_CACHE_CADERNO`, dos bytes do PDF e dos nomes) é conferida;
cache antigo, corrompido ou de outras entradas é refeito. Como o dicionário é
lido inteiro, o cache não depende do recorte.

No 2.0 (`VERSAO_CACHE_CADERNO = "3"`) cada entrada por variável guarda também
o título do bloco que venceu e a pontuação (`_titulo_definicao`,
`_pontos_definicao`, `_titulo_orientacao`, `_pontos_orientacao`), usados na
exploração e na revisão; o JSON não os lê. Se a configuração das seções
`tabelas` ou `casamento` não for a padrão (um perfil mudou um limiar ou as
seções do Caderno de uma tabela), a impressão dela entra na impressão digital
do cache por seção. Os caches nunca entram no pacote baixado.

## 9. Ferramentas standalone de `.sav`

Fora do serviço, em `censo_etl/sav/`:

- **`criar-sav-vazio`** — um `.sav` de 0 linhas por JSON, com os tipos e
  metadados.
- **`popular-sav`** — lê os CSVs (codificação validada no arquivo inteiro;
  delimitador `;`, `,`, tab ou `|` contado fora de aspas; tudo como texto) e
  grava o `.sav`. Modo 1: todas as variáveis do dicionário (ausentes ficam
  vazias). Modo 2: só as colunas do CSV, extras no fim com tipo inferido. Sem
  `--modo`, pergunta. **Regrava `case_count`** no JSON — o único caminho que o
  preenche.
- O nome do `.sav` vem de `datafile.file_name` do JSON, nunca recalculado. O
  JSON é achado pelo nome da tabela, sem saber o ano — para tabela nova (F7…),
  pelas palavras úteis do nome (`avaliacao`). Sem `--tabelas`, valem todas as
  que têm JSON na pasta. Os CSVs são identificados por nome e, se preciso,
  pelo cabeçalho ([identificacao.md](identificacao.md)).
- Callback opcional `progresso(indice, total, tabela)`.
- Larguras e rótulos medidos em bytes: ver [operacao.md](operacao.md).

## 10. Configuração e perfis de edição

Os valores que, no ETL_1.0, eram constantes no código estão em `config/`:

| Arquivo | O que define |
|---|---|
| `tabelas.toml` | as tabelas conhecidas (fid, assinaturas, questionários, seções do Caderno, apelidos) e a ordem canônica |
| `identificacao.toml` | palavras de ruído, limiar de nome, pesos do Caderno, pontuação do dicionário, limiares dos CSVs |
| `dicionario.toml` | sinônimos de cabeçalho, posições do plano B, padrões de categoria, tipos e sinônimos |
| `valores_especiais.toml` | marcadores de imputação e de não-resposta, frases de `var_imputation` |
| `casamento.toml` | limiares e regras de pontuação dos casamentos |
| `formato.toml` | largura padrão, casas decimais, convenções de `sum_stats_options` |
| `textos.toml` | prefixo de saída, `var_universe`, notas de coleta e descontinuidade, frases da saída completa |
| `pesquisas/educacao_superior.toml` | o perfil do Censo da Educação Superior: registro de tabelas próprio, prefixo `ces`, saída completa |

**A configuração padrão reproduz o ETL_1.0** (paridade). Por cima dela, nesta
ordem: o perfil da pesquisa, se não for o Censo Escolar
(`config/pesquisas/<pesquisa>.toml`, cuja seção `[tabelas]` substitui o
registro inteiro), `config/edicoes/<ano>.toml` (se existir para o ano
detectado) e os perfis enviados (interface) ou passados com `--perfil` (CLI). Num perfil, uma
chave **substitui** o valor anterior; sob `[acrescentar.<seção>]`, listas e
tabelas são **estendidas**. Chave desconhecida, `fid` repetido, limiar fora de
[0, 1] e expressão regular inválida são recusados com a seção e a chave.
Referência completa: [configuracao.md](configuracao.md).

Uma tabela pode ter **mais de um questionário** (`questionarios` é uma lista
de assinaturas): as questões dos PDFs se somam, na ordem da lista, e cada PDF
aparece uma vez no `censo.html`. Na configuração padrão, cada tabela tem um.

## 11. Revisão manual de casamentos

Em "Explorar resultado", quem revisa pode **rejeitar**, por variável, a
pergunta literal (`var_qstn_qstnlit`), o conceito (`var_concept`), a definição
e os destaques do Caderno (`var_txt` volta a ser a descrição do dicionário;
os destaques saem de `var_qstn_ivuinstr`) ou a orientação de preenchimento
(sai de `var_qstn_ivuinstr`). Rejeitar só remove; nada é posto no lugar.

**Aplicar revisão ao pacote** regera, em memória e sempre a partir do
resultado original, os JSONs e o relatório (com a coluna `revisao`, §7.3). O
`censo.html` só muda se houver conceito rejeitado: ele sai do cartão da
variável (`meta.ligacoes.conceitos`; `saidas/censo_html.py:retirar_conceitos`),
e os quatro blocos de dados continuam byte a byte os mesmos. As rejeições podem ser
baixadas e retomadas como `revisao_casamentos.json`:

```json
{"versao": 1, "ano": "2025", "rejeicoes": [{"tabela": "escola", "variavel": "TP_X", "campo": "conceito"}]}
```

## 12. Linha de comando

```
python -m censo_etl reconhecer pacote.zip|pasta [--perfil perfil.toml]
python -m censo_etl gerar [dicionario.xlsx] [pasta_saida] [pasta_questionarios] [caderno.pdf]
                          [--ano 2026] [--pesquisa {escolar,educacao_superior}] [--completo]
                          [--tabelas ...] [--sem-html] [--sem-questionarios-no-html]
                          [--perfil perfil.toml]
python -m censo_etl comparar dicionario_antigo.xlsx dicionario_novo.xlsx [--csv saida.csv]
python -m censo_etl assistente pacote.zip|pasta [--saida perfil.toml]
python -m censo_etl configuracao [--ano 2026] [--pesquisa educacao_superior] [--perfil perfil.toml]
python -m censo_etl criar-sav-vazio [pasta_json] [pasta_saida] [--tabelas ...]
python -m censo_etl popular-sav [pasta_csv] [pasta_sav] [--modo {1,2}] [--tabelas ...]
```

`gerar`, `criar-sav-vazio` e `popular-sav` têm os mesmos argumentos do
ETL_1.0, e os atalhos da raiz (`gerar_json_metadata_editor.py`,
`criar_sav_vazio.py`, `popular_sav.py`) continuam. `assistente` sem
`--saida` imprime as pendências e o perfil com as sugestões; `configuracao`
imprime a configuração efetiva em TOML. `--pesquisa` (padrão: pelo nome e
pelo conteúdo do dicionário) escolhe o registro de tabelas e os textos;
`--completo` liga a saída completa (§7.1) no Censo Escolar.
