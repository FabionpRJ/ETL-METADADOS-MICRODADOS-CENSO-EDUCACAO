# Chegou uma edição nova do Censo: o roteiro

Para quem vai processar o pacote de um ano novo (por exemplo,
`microdados_censo_escolar_2026.zip`) e **nunca viu o código**. Leva de 15
minutos a uma hora, conforme o quanto o INEP mudou.

## Antes de começar

- Baixe o pacote do site do INEP (o ZIP inteiro; não precisa extrair).
- Tenha à mão o pacote ou o dicionário do ano anterior, para comparar.
- Abra a interface (`streamlit run app.py`, ou o endereço do servidor).

## 1. Compare com o ano anterior

Página **Comparar edições**: envie o dicionário (ou o ZIP) do ano anterior e o
do ano novo.

Olhe primeiro a tabela **Tabelas**:

- "mesma aba" ou "renomeada" com muitas variáveis em comum: é a mesma tabela.
- "tabela nova" ou "tabela removida": o modelo mudou. Anote para o passo 2.

Depois, as **Variáveis**: novas, removidas, alteradas (tipo, tamanho,
categorias) e descontinuadas. Baixe o CSV e guarde com a documentação da
edição: é o registro do que mudou.

## 2. Resolva as pendências no Assistente

Página **Assistente de nova edição**: envie o ZIP novo (ou use o que já foi
enviado em Gerar metadados).

O assistente lista o que o ETL estranhou. Para cada pendência, a opção já
marcada é a sugestão. Como decidir:

| Pendência | Pergunta a fazer | Na dúvida |
|---|---|---|
| Aba não corresponde a tabela conhecida | Ela tem a mesma unidade e o mesmo assunto de uma tabela do ano anterior? (Use o passo 1.) Então é "a tabela X com outro nome". É de fato nova? "Registrar" fixa o `fid` dela para os próximos anos. | manter como nova |
| PDF sem uso | É o questionário de alguma tabela desta edição? Ligar um questionário a uma tabela de **outro** assunto é decisão de conteúdo. | ignorar |
| Caderno não encontrado | Algum dos PDFs listados é o Caderno de Conceitos e Orientações? | nenhum |
| Coluna lida pela posição | O texto mostrado é mesmo a coluna indicada (ex.: "Valores possíveis" = categoria)? | aceitar |
| Categorias em notação nova | As linhas "1 = Sim" são código e rótulo? | aceitar |
| Tipo desconhecido | "Inteiro" é número? "Texto" é caractere? | o sugerido |
| Código especial sem marcador | O rótulo diz que o valor foi **tratado** (imputação) ou que **não foi declarado** (não-resposta)? Ou é uma categoria de verdade? | é categoria real |

Ao terminar, clique em **Usar este perfil no processamento** e também em
**Baixar o perfil (.toml)** — o arquivo é o registro das suas decisões.

> Nenhuma pendência? Ótimo: a configuração atual já reconhece o pacote. Siga
> para o passo 3.

## 3. Processe e confira

Página **Gerar metadados**:

1. O ZIP e o perfil já estão lá (cartões no topo; o expansor "Perfil de
   edição" mostra "em uso").
2. Em **Confira o reconhecimento**, confirme: o ano detectado é o do pacote?
   Cada aba virou a tabela esperada? Algum item "⚠ por pouco" na coluna
   Confiança merece um olhar.
3. Escolha as tabelas e clique em **Processar**.
4. No resultado, leia os **Avisos do processamento**. Os que importam:
   "nenhuma questão disponível" (faltou questionário), "nenhum conceito do
   Caderno casou" (o Caderno não foi achado, ou mudou de formato), "código(s)
   com forma de sentinela" (volte ao Assistente).

## 4. Revise antes de publicar

Página **Explorar resultado**:

- **Qualidade por tabela**: compare com o ano anterior. Uma tabela que caiu de
  40 % para 0 % de conceitos é sinal de problema, não de mudança real.
- **Variáveis e revisão**: filtre "pontuação até 0,6" e confira os casamentos
  de menor confiança. Rejeite o que estiver errado e clique em **Aplicar
  revisão ao pacote**. Baixe o arquivo de revisão para retomar depois.
- **censo.html**: dê uma volta pela página.

Baixe o **ZIP** (em Gerar metadados ou, se revisou, em Explorar) e importe no
Metadata Editor.

## 5. Deixe a edição registrada no repositório

Para que a próxima pessoa (ou você, no ano que vem) não refaça as decisões:

1. Copie o perfil baixado para `config/edicoes/<ano>.toml` (ex.
   `config/edicoes/2026.toml`). Daí em diante, ele vale sozinho para aquela
   edição — inclusive na linha de comando.
2. Rode `pytest` para garantir que nada quebrou.
3. Se tiver o pacote, acrescente-o aos testes de insumos (`_PACOTES` em
   `tests/test_dicionario.py`) com as tabelas e contagens esperadas.
4. Registre o que mudou na edição em `docs/historico.md` (uma seção curta:
   o que o INEP mudou, o que foi decidido no Assistente, números da qualidade).
5. Commit.

## Quando o Assistente não resolve

Precisa de alguém que programe quando:

- o **layout de um PDF** mudou (o Caderno não rende conceitos mesmo sendo
  achado; um questionário rende zero questões) — no módulo do censo:
  `censo_etl/leitores/pdf/ceb/` (Censo Escolar) ou `censo_etl/leitores/pdf/ces/`
  (Educação Superior);
- a tela diz **"Material não identificado"** (o dicionário não tem `CO_ENTIDADE`
  nem `CO_IES` e os nomes não dizem de que censo é): o material foi tratado
  como Censo Escolar. Se for da Educação Superior, processe pela linha de
  comando com `--pesquisa educacao_superior`, ou acrescente a variável típica
  em `variaveis_educacao_superior` de `config/textos.toml`;
- o dicionário veio em **`.xls`** (salve como `.xlsx` no Excel e envie de novo —
  isso resolve sem código);
- uma **regra de conteúdo** precisa mudar (o que vai em `var_universe`, o
  destino dos valores especiais) — ver as decisões pendentes em
  [decisoes.md](decisoes.md).

Para quem programa: [arquitetura.md](arquitetura.md),
[configuracao.md](configuracao.md) e o `CLAUDE.md` na raiz.

## Pela linha de comando

O mesmo roteiro, sem interface:

```bash
python -m censo_etl comparar dic_2025.xlsx dic_2026.xlsx --csv diferencas_2026.csv
python -m censo_etl assistente microdados_censo_escolar_2026.zip --saida perfil_2026.toml
# edite as decisões no .toml se quiser (o cabeçalho lista cada uma), e então:
cp perfil_2026.toml config/edicoes/2026.toml
python -m censo_etl reconhecer microdados_censo_escolar_2026.zip
```

Na CLI, o `assistente` grava as **sugestões**; para escolher outra opção, use
a interface ou edite o arquivo (os pedaços de cada opção estão em
[configuracao.md](configuracao.md)).
