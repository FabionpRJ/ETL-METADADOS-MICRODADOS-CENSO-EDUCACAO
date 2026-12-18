# Diferenças entre os dicionários de dados: Educação Básica × Educação Superior

Análise feita para a decisão D18 ([decisoes.md](decisoes.md)). Planilhas
comparadas (dicionários oficiais do INEP, que não são versionados):

- **Básica**: `dicionário_dados_educação_básica.xlsx` (Censo Escolar)
- **Superior**: `dicionario_dados_educacao_superior.xlsx` (Censo da Educação Superior)

Os números abaixo vêm da leitura das planilhas com `openpyxl`.

---

## 1. Abas (tabelas)

| | Básica | Superior |
|---|---|---|
| Quantidade de abas | 6 | 7 |
| Abas | `Tabela_de_Escola`, `Tabela_de_Matrícula`, `Tabela_de_Docente`, `Tabela_de_Turma`, `Tabela_de_Gestor`, `Tabela_Curso_Técnico ` | `Tabela_de_IES`, `Tabela_de_Local_Oferta`, `Tabela_de_Biblioteca`, `Tabela_de_Laboratorio`, `Tabela_de_Curso`, `Tabela_de_Docente`, `Tabela_de_Aluno` |
| Nome de aba em comum | `Tabela_de_Docente` | `Tabela_de_Docente` (o título interno é "Tabela de Docente **Curso**") |
| Curiosidades nos nomes | `Tabela_Curso_Técnico ` termina com **espaço**; nomes com acento (`Matrícula`, `Técnico`) | Sem acento (`Laboratorio`); sem espaços sobrando |
| Nome do arquivo | Com acentos | Sem acentos |

Variáveis por aba:

| Básica | Variáveis | Superior | Variáveis |
|---|---:|---|---:|
| Escola | 370 | IES | 65 |
| Matrícula | 267 | Local de Oferta | 79 |
| Docente | 186 | Biblioteca | 54 |
| Turma | 220 | Laboratório | 61 |
| Gestor | 88 | Curso | 160 |
| Curso Técnico | 49 | Docente | 85 |
| | | Aluno | 302 |
| **Total (linhas)** | **1.180** | **Total (linhas)** | **806** |
| **Nomes distintos** | **1.055** | **Nomes distintos** | **628** |

---

## 2. Layout do cabeçalho e colunas

### 2.1 Colunas

| Coluna | Básica | Superior |
|---|---|---|
| A | N | N |
| B | Nome da Variável | Nome da Variável |
| C | Descrição da Variável | Descrição da Variável |
| D | Tipo | Tipo |
| E | Tam.(1) | Tam.(1) |
| F | Categoria | Categoria |
| G | **Coleta por ano** (início da matriz) | **Observação** (coluna nova, só existe na Superior) |
| H | (anos) | **Coleta por ano** (início da matriz) |
| Notas | `Z` (Gestor: `N`) | `Y` (Laboratório: `I`) |

**A diferença estrutural principal:** a Superior tem a coluna **"Observação"** entre "Categoria" e "Coleta por ano". Por isso a matriz de anos e a coluna de notas ficam uma coluna à direita em relação à Básica, para o mesmo número de anos.

### 2.2 Matriz "Coleta por ano"

| | Básica | Superior |
|---|---|---|
| Período | **2007–2025** (19 anos, colunas `G:Y`) | **2009–2025** (17 anos, colunas `H:X`) |
| Exceção | `Tabela_de_Gestor`: só **2019–2025** (7 anos, `G:M`) | `Tabela_de_Laboratorio`: só **2025** (1 ano, coluna `H`); a aba é nova |
| Valores encontrados | `s`, `n` e **`-`** (36 células em `Tabela_de_Escola`, ano 2007, em `IN_COMUM_MEDIO_FIC` e `IN_ESP_EXCLUSIVA_MEDIO_FIC`) | Só `s` e `n` |
| Rótulo dos anos | Dois dígitos (`07`, `08`…) | Dois dígitos (`09`, `10`…) |

### 2.3 Linha do cabeçalho, início dos dados e painel congelado

| | Básica | Superior |
|---|---|---|
| Linha do cabeçalho | 7 (Curso Técnico: **8**) | 7 (Aluno: **8**) |
| Linha dos anos | 8 (Curso Técnico: 9) | 8 (Aluno: 9) |
| 1ª variável | linha 10 (Curso Técnico: 11) | linha 10 (Aluno: 11) |
| Painel congelado | `A10` (Curso Técnico: `A11`) | `A10` (Aluno: **`A17`**, que congela também as primeiras variáveis) |

O motivo da linha a mais é o mesmo nas duas: uma **4ª linha de legenda** (ver seção 3).

### 2.4 Título da aba

| | Básica | Superior |
|---|---|---|
| Posição | `A4` mesclado até a coluna de notas (`A4:Z5`), com muitos espaços à esquerda | `A4` na maioria das abas, mas mesclado só até `C` em algumas (`A4:C5`, Curso; `A5:C6`, Aluno) |
| Título duplicado | Não | `Tabela_de_IES` tem **dois** títulos: `C3` (mesclado `C3:E5`, "…Tabela de Instituição de Educação Superior (IES)") e `A4` ("…Tabela de IES") |
| Título só em `C3` | — | `Tabela_de_Local_Oferta`: o único título está em `C3:E5`; não há título em `A4` |
| Erros de texto | Curso Técnico: "…Tabela de Cursos Técnicos**2-7**" (a referência às notas ficou colada ao texto) | Laboratório: "Laboratorio" sem acento |

---

## 3. Legenda de cores (linhas 1–4)

| Cor | Básica | Superior |
|---|---|---|
| Amarelo (`FFFFFFCC`) | Alteração de nomenclatura ou metodologia de cálculo | Igual |
| Tema 9 | **Variável nova** | **Variável nova no Censo ou nos Microdados** |
| Tema 5 | Descontinuidade | Descontinuidade. Na aba Docente: **"Descontinuidade ou não disponível nos Microdados"** |
| Tema 8 (4ª linha) | Só em Curso Técnico: **"Variável disponível somente na tabela de Escola"** | Só em Aluno: **"Tratamento de Privacidade"** |

Observações:

- Na Superior, a cor "Tratamento de Privacidade" aparece na legenda, mas **nenhuma célula da aba Aluno usa essa cor**. A regra de privacidade só está escrita na Observação de `TP_NIVEL_AGREGACAO`: registros com três ou menos ocorrências no nível de local de oferta são suprimidos e aparecem como traço (`-`).
- Na Superior, as linhas das variáveis CINE (`NO_/CO_CINE_ROTULO`, `…_AREA_GERAL`, `…_ESPECIFICA`, `…_DETALHADA`) e, em Curso/Aluno, `TP_GRAU_ACADEMICO`, `TP_MODALIDADE_ENSINO` e `TP_NIVEL_ACADEMICO` usam um preenchimento **indexado** (`indexed 65`, a cor de fundo do sistema). Isso não está na legenda. Na Básica não há preenchimento indexado.

---

## 4. Conteúdo das células

### 4.1 Tipo

| | Básica | Superior |
|---|---|---|
| Valores | `Num` (1.111), `Char` (67), **`Data`** (2) | `Num` (658), `Char` (120), **`Date`** (2), **`num`** minúsculo (24, todos em Aluno) |
| Tamanho | Sempre inteiro | Sempre inteiro |

### 4.2 Categoria: formato dos códigos

| | Básica | Superior |
|---|---|---|
| Código + rótulo | **`1 - Federal`** (hífen) | **`1. Universidade`** (ponto) |
| "Não aplicável" | Linha **sem código**, começando por hífen: `   - Não aplicável para escolas públicas` (há variações: "…sem parceria/convênio", "…escolas privadas" etc.) | Linha com marcador **`(.)`**: `(.) Não aplicável (Local de oferta no exterior)` |
| "Não aplicável" sozinho na célula | Raro | Comum: 227 linhas `(.)`. Em variáveis geográficas `_LO` e outras sem categoria, a célula traz **só** o `(.)` |
| Texto livre na Categoria | Frases como "Educação Profissional Não-Técnica" (34), "Aplicável apenas para turmas de ensino médio regular…" (22) | Fórmulas de cálculo em Curso ("Cálculo de ingressante (soma do número de alunos…)") |

### 4.3 Coluna Observação (só na Superior)

Preenchida em 44 variáveis: Laboratório 7, Curso 10, Docente 2, Aluno 25. Nas outras abas ela existe, mas está vazia. Tipos de conteúdo:

- **Nome anterior da variável**: "Nome anterior: QT_VG_TOTAL", "Antigo nome da variável: FINANC_REEMB_OUTROS". Na Básica, esse tipo de informação fica em "Notas Importantes".
- **Mudança de metodologia**: "A partir de 2024, inclui somente docentes em exercício".
- **Categorias extras ou "não aplicável"**: "0. Não\n1. Sim\n(.) Não aplicável (Curso a distância…)".
- **Regra de privacidade**: `TP_NIVEL_AGREGACAO`, em Aluno.

### 4.4 Notas Importantes

| | Básica | Superior |
|---|---|---|
| Volume | Grande: Escola 57, Matrícula 87, Turma 74, Docente 14, Gestor 10, Curso Técnico 6 células | Pequeno: 4 a 11 células por aba |
| Conteúdo | Específico de cada tabela (categorias históricas por período, limites de QT_PROF etc.) | Em boa parte **repetido em todas as abas** ("A Fundação IBGE…", "Em 2009 não há a categoria 5…", "A Rede pública é composta pelas categorias 1,2,3…"), inclusive em Laboratório, que só tem 2025 |
| Fora da coluna de notas | `Tabela_de_Gestor` tem 2 notas soltas na coluna **`O`**, à direita da coluna de notas (`N`): IN_CONVENIADA_PP e TP_CONVENIO_PODER_PUBLICO | Não há |

### 4.5 Rodapé

| | Básica | Superior |
|---|---|---|
| Escola / IES | "Notas:" + 3 notas numeradas (tamanho do campo; limites de QT_PROF de 2020–2024; limites de 2019) | "Nota:" + "Tamanho do campo em termos de caracteres ocupados." (em 2 linhas) |
| Curso Técnico | "Notas:" + 7 notas numeradas (contagem de matrículas e cursos, CNCT, Normal/Magistério…) | — |
| Demais abas | "Nota: Tamanho do campo em termos de caracteres ocupados." (1 linha) | Igual ao IES (2 linhas) |

---

## 5. Nomes das variáveis

| | Básica | Superior |
|---|---|---|
| Geografia | **Sem sufixo**: `NO_REGIAO`, `CO_UF`, `CO_MUNICIPIO`, mais `…_GEOG_INTERM`, `…_GEOG_IMED`, distrito e subdistrito | **Com sufixo** para o referente: `_IES` (sede da instituição) e `_LO` (local de oferta) |
| Chave da entidade | `CO_ENTIDADE` / `NO_ENTIDADE` | `CO_IES` / `NO_IES` / `SG_IES` |
| Variáveis comuns a todas as abas | 25 (ano, geografia, entidade, rede, dependência, localização, parceria com o poder público) | 7 (`NU_ANO_CENSO`, `NO_IES`, `SG_IES`, `CO_IES`, `TP_ORGANIZACAO_ACADEMICA`, `TP_REDE`, `TP_CATEGORIA_ADMINISTRATIVA`) |
| Prefixos exclusivos | `LATITUDE`, `LONGITUDE`, `ID_` | **`VL_`** (valores financeiros, em IES), **`TX_`** (Laboratório) |
| Classificação de área | — | CINE (rótulo, área geral, específica e detalhada) |
| Sufixos frequentes | Turno ou etapa: `_INT`, `_D`, `_DM`, `_DV`, `_N`, `_FUND`, `_EAD` | Turno e sexo: `_INTEGRAL`, `_MATUTINO`, `_VESPERTINO`, `_NOTURNO`, `_EAD`, `_MASC`, `_FEM` |

**Variáveis com o mesmo nome nos dois arquivos:** só 4.

| Variável | Básica | Superior | Observação |
|---|---|---|---|
| `NU_ANO_CENSO` | Num 4 | Num 4 | Idênticas |
| `NU_CNPJ_MANTENEDORA` | **Char 14** | **Num 8** | Tipo e tamanho diferentes (a Superior parece guardar só a raiz do CNPJ) |
| `IN_PISCINA` | Num 1: dependência da escola | Num 1: "local de oferta possui piscina olímpica" | Mesmo nome, significados diferentes |
| `IN_LABORATORIO_INFORMATICA` | Num 1: dependência da escola | Num 1: "o laboratório é de informática" | Mesmo nome, significados diferentes |

---

## 6. Irregularidades de formatação (só na Superior)

- `Tabela_de_Curso`: a coluna **N** da última variável (`QT_INGRESSO_PROCESSO_SELETIVO`, linha 169) é a fórmula `=A168+1`, e essa linha está **oculta**.
- Algumas abas têm até 29 ou 30 colunas formatadas, embora a última coluna usada seja `Y`.

---

## 7. Impacto no ETL (`censo_etl`) — resolvido

O ETL foi adaptado para os dois dicionários (ver [decisoes.md](decisoes.md) D18):

1. **Coluna "Observação"**: lida como coluna opcional (`dicionario.colunas_opcionais`) e gravada em `var_notes`.
2. **Tipos**: `Date` é sinônimo de `Data` (`sinonimos_tipo`) e a comparação ignora a caixa (`num` → `Num`).
3. **Marcador `(.)`**: continua como nota da Categoria e, na saída completa, vai para `var_notes`.
4. **Registro de tabelas**: a Educação Superior tem perfil próprio (`config/pesquisas/educacao_superior.toml`), com as sete tabelas em F1–F7. `Tabela_de_Docente` não herda mais o Docente F3 do Censo Escolar. O prefixo de saída é `ces`.
5. **Matriz com `-`**: na saída completa, vira `Marcação "-" na matriz "Coleta por ano" em: …`.
6. **Fórmula na coluna N**: já era tratada (`data_only=True`).
7. **Cores, rodapé, títulos extras e notas fora das colunas**: guardados na leitura e gravados pela saída completa. Ela é sempre ligada na Educação Superior e opcional no Censo Escolar (`--completo`), para não quebrar a paridade com o ETL_1.0.
