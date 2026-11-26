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
