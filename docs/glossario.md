# Glossário dos campos

O que cada campo do JSON de importação do **World Bank Metadata Editor**
significa, em linguagem simples, e de onde o ETL tira o valor. Os nomes vêm do
padrão DDI (Data Documentation Initiative), que o Metadata Editor usa. A regra
exata de cada campo está em [especificacao.md](especificacao.md) §7.1.

## O arquivo (`datafile`)

| Campo | Em linguagem simples | De onde vem |
|---|---|---|
| `file_id` / `fid` | código da tabela no Metadata Editor (F1 = Escola, F2 = Matrícula…) | registro de tabelas; tabela nova recebe F7, F8… |
| `file_name` | o nome do arquivo de dados (`.sav`) a que este metadado se refere | nome da aba do dicionário, na convenção `ceb<ano>_microdados_…` |
| `labl` | título da tabela | título da aba do dicionário |
| `var_count` | quantas variáveis | dicionário |
| `case_count` | quantas linhas (escolas) | **sempre 0**: os microdados não são lidos |

## A variável — identificação

| Campo | Em linguagem simples | De onde vem |
|---|---|---|
| `name` | nome técnico (`TP_DEPENDENCIA`) | dicionário |
| `labl` | rótulo curto ("Dependência administrativa") | descrição no dicionário |
| `uid`, `vid`, `sort_order` | posição da variável na tabela | ordem no dicionário |
| `var_format` | tipo e largura (`F8.0` número; `A100` texto) | tipo e tamanho no dicionário |
| `loc_width` | largura | tamanho no dicionário |

## A variável — o que significa

| Campo | Em linguagem simples | De onde vem |
|---|---|---|
| `var_concept` | o **conceito** a que a variável pertence ("Dependência Administrativa") | Caderno de Conceitos, por similaridade |
| `var_txt` | a **definição** do conceito | Caderno de Conceitos (sem Caderno: a descrição do dicionário) |
| `var_qstn_qstnlit` | a **pergunta literal** do formulário | questionário PDF, por similaridade |
| `var_qstn_ivuinstr` | **orientação de preenchimento** para quem responde, e os destaques "Importante!"/"Você sabia?" | Caderno de Conceitos |
| `var_universe` | a **população** a que a variável se refere | texto fixo: "Escola de Educação Básica declarada em {ano}"; no Censo da Educação Superior, "Instituição de Educação Superior (IES), pública ou privada, declarada em {ano}" |
| `var_notes` | notas para quem **analisa**: notas e observação do dicionário, anos de coleta, descontinuidade; na **saída completa**, também as notas "Não aplicável" da Categoria, os destaques da legenda de cores e os anos exatos | dicionário (colunas de notas e "Observação", matriz "Coleta por ano", cores) |

## A variável — valores

| Campo | Em linguagem simples | De onde vem |
|---|---|---|
| `var_catgry_labels` | os **códigos e rótulos** (1 = Federal, 2 = Estadual…), inclusive os especiais | coluna de categorias do dicionário |
| `var_invalrng` | códigos que **não são categoria** (88888 = valor extremo, 9 = não informado) | rótulos que casam com os marcadores |
| `var_imputation` | explicação de cada código especial | gerado a partir do rótulo |
| `sum_stats_options` | quais estatísticas o Metadata Editor deve calcular (frequência, média…) | convenção de nomes do INEP (`QT_` = contagem, `CO_` = código…) |
| `var_intrvl` / `interval_type` | contínua (`contin`) ou discreta (`discrete`) | segue `sum_stats_options` |

## Termos do ETL

| Termo | Significado |
|---|---|
| **Casamento** | ligar uma variável a um texto de PDF (pergunta, conceito) pela semelhança das palavras. Tem uma **pontuação** de 0 a 1; abaixo do limiar, não casa. |
| **Pontuação / confiança** | quão parecidos são os dois textos. 1,0 = iguais; perto do limiar (0,5–0,6) = vale conferir. |
| **Valor especial** | código no dicionário que marca ausência ou tratamento do dado, não uma categoria (88888, 9, 99999999999999). |
| **Tabela nova (F7…)** | aba do dicionário que não corresponde a nenhuma tabela conhecida. Gera JSON, mas sem questionário nem Caderno. |
| **Apelido** | outro nome de aba que vale como uma tabela conhecida (a tabela larga `microdados_unidade_coleta` = Escola). |
| **Perfil de edição** | arquivo `.toml` com os ajustes de uma edição (apelidos, marcadores, colunas renomeadas…), gerado pelo Assistente. |
| **Relatório de casamento** | o CSV com, para cada variável, o conceito, a pergunta e a pontuação atribuídos — para revisar antes de publicar. |
| **censo.html** | o guia dos microdados: página única, navegável e sem internet, com o dicionário, o Caderno de Conceitos (quando há) e os questionários da edição. Derivado dos documentos do INEP, não publicado por ele. |
| **Material identificado** | de qual censo é o pacote — Censo Escolar ou Censo da Educação Superior. O ETL descobre sozinho (pelas variáveis do dicionário e, se elas não disserem, pelos nomes dos arquivos) e usa o tratamento de PDF próprio de cada um. "Material não identificado" = tratado como Censo Escolar. |
