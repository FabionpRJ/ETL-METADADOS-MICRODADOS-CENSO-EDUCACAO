# Perguntas frequentes

### Por que `case_count` sai 0?

O ETL não lê os microdados (os CSVs de centenas de MB): os metadados não
dependem deles, e exigi-los tornava o serviço lento e pesado (decisão D8). O
número de linhas só é conhecido quando se gera o `.sav` com
`python -m censo_etl popular-sav`, que regrava o `case_count` no JSON.

### Por que uma aba do dicionário virou "tabela nova (F7)"?

O nome da aba não corresponde a nenhuma tabela conhecida (Escola, Matrícula,
Docente, Turma, Gestor, Curso Técnico) nem a um apelido de edição anterior.
Ela gera um JSON normalmente, mas sem questionário nem seções do Caderno. Se
ela é uma tabela conhecida com outro nome, diga isso no **Assistente de nova
edição** ("É a tabela X com outro nome").

### O ETL processa o dicionário do Censo da Educação Superior?

Sim. A pesquisa é reconhecida pelo nome do dicionário ou do zip ("educação
superior", "censup") ou, se o nome não diz, pelo conteúdo (a variável
`CO_IES`); `--pesquisa educacao_superior` força na linha de comando. As sete
abas (IES, Local de Oferta, Biblioteca, Laboratório, Curso, Docente, Aluno)
saem como F1–F7, com prefixo `ces`, e tudo o que o dicionário traz vai para
os metadados — a coluna "Observação" inclusive (decisão D18). Não há
questionário nem Caderno da Educação Superior associados: `var_qstn_qstnlit`
e `var_concept` ficam vazios.

### O que é a "Saída completa do dicionário"?

Grava nos metadados o que a saída padrão descarta: as notas "Não aplicável"
da Categoria, os destaques da legenda de cores (variável nova, alteração,
descontinuidade), os anos exatos de coleta (com as lacunas), as marcações da
matriz que não são "s"/"n", o rodapé da aba e textos fora das colunas. Na
Educação Superior está sempre ligada. No Censo Escolar é opcional (caixa na
etapa 3, `--completo` na CLI ou `saida_completa = true` num perfil) porque,
ligada, a saída deixa de ser idêntica à do ETL_1.0.

### Por que `var_concept` (ou `var_qstn_qstnlit`) veio vazio?

Três causas possíveis, nesta ordem:

1. O Caderno de Conceitos (ou o questionário) não foi enviado — o painel de
   cobertura, antes de processar, mostra ❌.
2. Foi enviado, mas não foi reconhecido — veja o **Reconhecimento do pacote**
   e os **Avisos do processamento** ("nenhuma questão disponível", "nenhum
   conceito do Caderno casou").
3. Foi lido, mas nenhum texto passou do limiar de semelhança para aquela
   variável — normal para contagens (`QT_…`), que não têm pergunta própria.

### Matrícula não tem nenhum conceito. É erro?

Não (decisão D9). As variáveis de Matrícula desta publicação são contagens por
escola, sem conceito correspondente no Caderno.

### O que são 88888 e 9 no dicionário? Por que saem de "categoria"?

São marcas do INEP, não categorias: 88888 = valor extremo tratado na crítica
de consistência; 9 = não informado; 99999999999999 = sem declaração (CNPJ).
Tratá-los como categoria poria 88888 dentro da média de "quantidade de
televisões" (3,4 vira 4.317,0). O ETL decide **pelo rótulo**, nunca pelo número
(D1); eles vão para `var_invalrng` e `var_imputation`, e o rótulo continua em
`var_catgry_labels`.

### Apareceu "código(s) com forma de sentinela seguem valendo como CATEGORIA REAL"

Um código parece marca especial (88, 999, 88888…), mas o rótulo dele não tem
nenhuma das expressões conhecidas. Pode ser uma redação nova do INEP. Decida
no **Assistente de nova edição** se é imputação, não-resposta ou categoria
real.

### O ano saiu errado (ou `ceb_…` sem ano)

O ano vem do nome do **dicionário** (D7). Se o nome do arquivo não tem o ano,
renomeie-o (ex. `dicionario_dados_2026.xlsx`) e envie de novo. Nunca se
inventa um ano.

### Posso usar o dicionário novo com o Caderno do ano passado?

Pode, no modo **Arquivos separados**. A saída leva o ano do dicionário.

### Rejeitei um casamento e me arrependi

Desmarque "Rejeitar" e clique de novo em **Aplicar revisão ao pacote**: a
revisão sempre parte do resultado original. Para continuar outro dia, baixe o
arquivo de revisão e envie-o depois em "Retomar uma revisão salva".

### Troquei de página e perdi o que tinha enviado?

Não deveria: os arquivos e as escolhas ficam guardados na sessão. Eles só se
perdem se a página do navegador for **recarregada** (F5), o que abre uma
sessão nova.

### O processamento demora. É normal?

A leitura do Caderno de Conceitos (mais de 100 páginas) é a parte lenta: no
pacote completo de 2025, uns 30 segundos numa máquina comum. Sem o Caderno,
leva poucos segundos. A estimativa aparece antes do botão Processar.

### O arquivo enviado passa de 200 MB

O limite está em `.streamlit/config.toml` (`maxUploadSize = 1024`). Num
servidor com proxy, o `client_max_body_size` do nginx também precisa
comportar o arquivo (ver README).

### Onde fica o que eu enviei?

Em memória, só na sua sessão, enquanto ela durar. Cada processamento usa uma
pasta temporária apagada ao final. Nada é gravado no servidor nem enviado para
fora.
