# ETL_2.0 — metadados do Censo Escolar e do Censo da Educação Superior para o World Bank Metadata Editor

Transforma os insumos oficiais do INEP nos metadados consumidos pelo
**World Bank Metadata Editor**. Segunda geração do ETL: **mesma saída do
ETL_1.0, byte a byte**, com interface nova, ajuste a edições futuras sem
mexer no código e revisão dos resultados antes de publicar.

```
dicionário .xlsx  (obrigatório) ─┐
Caderno de Conceitos .pdf (opc.) ├─► ETL ─► json/ceb2025_microdados_tabela_<t>_import_metadata_editor.json
questionários .pdf (opcionais)  ─┤          ceb2025_censo.html          (guia dos microdados)
perfil de edição .toml (opc.)   ─┘          ceb2025_relatorio_casamento.csv  (auditoria)
```

- **Só o dicionário de variáveis é obrigatório.** Caderno e questionários
  preenchem `var_concept`, `var_txt` e `var_qstn_qstnlit`; sem eles, esses
  campos ficam vazios.
- **Os microdados não são lidos.** Do ZIP oficial só saem o dicionário e os
  PDFs; por isso `case_count` sai 0.
- A saída segue a convenção do INEP (`ceb2025_…`), qualquer que seja o formato
  do insumo. O ano vem do nome do dicionário; sem ano, sai `ceb_…` com aviso.
- **Revise antes de publicar**: boa parte dos metadados semânticos vem de
  casamento por similaridade. A tela **Explorar resultado** foi feita para isso.
- **Censo da Educação Superior também.** O dicionário da Educação Superior é
  reconhecido pelo nome ou pelo conteúdo e sai com as próprias tabelas (F1–F7,
  prefixo `ces`) e **tudo** o que ele traz, inclusive a coluna "Observação".
  No Censo Escolar, a mesma **saída completa** é opcional (`--completo`), para
  a saída padrão continuar a do 1.0. Ver [docs/decisoes.md](docs/decisoes.md) D18.
- **Cada censo com o seu módulo de PDF, sem perguntar.** O ETL identifica o
  material (pelo conteúdo do dicionário e, se ele não disser, pelos nomes) e
  manda os PDFs para o módulo certo; a tela mostra "Material identificado: …".
  O Censo Escolar usa o Caderno de Conceitos e os questionários numerados, como
  sempre; a Educação Superior não tem Caderno, e os formulários "MÓDULO" do
  Anexo II são lidos pelo layout. Se a identificação falhar, há aviso e o
  material é tratado como Censo Escolar (`--pesquisa` força na CLI). Ver D19.

  ```
  identificação ─► despacho ─┬─► módulo do Censo Escolar ──────────┐
                             └─► módulo da Educação Superior ──────┴─► mesma saída: JSON, censo.html, relatório
  ```

## O que há de novo em relação ao 1.0

- **Interface em páginas**, com tema claro/escuro: Início, Gerar metadados (5
  etapas visíveis), Explorar resultado, Assistente de nova edição, Comparar
  edições e Ajuda. Trocar de página não perde arquivos nem resultado.
- **Edições futuras sem programar.** O que mudava em código a cada ano
  (tabelas, apelidos, palavras, marcadores, sinônimos de cabeçalho, limiares,
  textos) está em `config/*.toml`. Um **perfil de edição** muda só o que
  precisa; o **Assistente de nova edição** gera o perfil a partir das suas
  escolhas, e **Comparar edições** mostra o que mudou entre dois dicionários.
- **Exploração e revisão.** Qualidade por tabela, filtros por variável,
  origem e pontuação de cada campo, rejeição de casamentos duvidosos com o
  pacote regerado na hora, prévia do `censo.html`.
- Downloads avulsos, resumo para copiar, estimativa de tempo, confiança de
  cada reconhecimento, vários questionários por tabela, ferramentas `.sav`
  para qualquer tabela.

## Instalação

Python 3.13. As versões em `requirements.txt` são as do 1.0, fixadas,
inclusive algumas dependências indiretas. A Starlette fica na 1.7.0 porque a
1.8.0 quebra o download no Streamlit 1.58 (ver [docs/historico.md](docs/historico.md),
§8.14). Só suba a Starlette junto com um Streamlit que trate a mudança, e
rode `scripts/verificar_navegador.py` antes de publicar.

```bash
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt          # requirements-dev.txt para testes
```

## Uso

```bash
streamlit run app.py
```

Pela linha de comando (mesmos argumentos do 1.0, e comandos novos):

```bash
python -m censo_etl reconhecer pacote.zip   # o que o pacote traz e o que fica de fora
python -m censo_etl gerar dicionario.xlsx pasta_saida pasta_questionarios caderno.pdf [--perfil x.toml]
python -m censo_etl comparar dic_2025.xlsx dic_2026.xlsx --csv diferencas.csv
python -m censo_etl assistente pacote_2026.zip --saida perfil_2026.toml
python -m censo_etl configuracao --ano 2026  # configuração efetiva
python -m censo_etl criar-sav-vazio pasta_json            # .sav vazios (fora do serviço)
python -m censo_etl popular-sav pasta_csv pasta_json      # .sav com dados; regrava case_count
```

**Chegou uma edição nova?** Siga [docs/nova_edicao.md](docs/nova_edicao.md).

## Testes

```bash
pytest            # ~10 s: unitários, configuração, assistente, interface (AppTest)
ruff check .
```

A paridade com o ETL_1.0 (`pytest -m lento`) precisa dos pacotes reais do
INEP, que ficam fora do repositório; ver [docs/operacao.md](docs/operacao.md).

## Publicar num servidor

Roteiro completo (dimensionamento, systemd, nginx, atualização e Streamlit
Community Cloud) em [docs/instalacao_servidor.md](docs/instalacao_servidor.md).

## Para desenvolvedores

Vai mexer no código? Comece por
[docs/desenvolvimento/README.md](docs/desenvolvimento/README.md): visão geral,
ambiente, o percurso de um processamento, **receitas de manutenção** passo a
passo, testes, armadilhas, fluxo de Git e a referência dos módulos gerada do
código. Os mesmos guias estão no app, em **Ajuda → Documentação para
desenvolvedores**. Regras de contribuição: [CONTRIBUTING.md](CONTRIBUTING.md).

## Estrutura

```
app.py                     interface: navegação (streamlit run app.py)
interface/                 telas, sessão, componentes e tema (único lugar com streamlit)
censo_etl/                 núcleo
  configuracao/            config/*.toml: carga, validação, perfis, configuração ativa
  dominio/                 modelos, registro de tabelas, ano e nomes de saída
  insumos/                 identificação pelo nome, pacote zip/pasta, CSVs
  leitores/                dicionário .xlsx, identificação do material e PDFs
    pdf/                   contrato + despacho; ceb/ (Censo Escolar), ces/ (Educação Superior), comum/
  enriquecimento/          casamento, valores especiais, formato
  saidas/                  JSON do Metadata Editor, relatório, censo.html
  analise/                 reconhecimento, comparação de edições, assistente, revisão, qualidade
  sav/                     ferramentas standalone de .sav
  pipeline.py, servico.py, cli.py
config/                    conhecimento de domínio (TOML) e perfis em config/edicoes/
tests/                     pytest
scripts/                   paridade, medição e verificação no navegador
docs/                      documentação
```

## Documentação

- [docs/nova_edicao.md](docs/nova_edicao.md) — roteiro passo a passo para uma
  edição nova, para quem nunca viu o código.
- [docs/especificacao.md](docs/especificacao.md) — entradas, saídas e a regra
  de cada campo (o contrato).
- [docs/configuracao.md](docs/configuracao.md) — cada arquivo e chave de
  `config/`, perfis de edição.
- [docs/arquitetura.md](docs/arquitetura.md) — camadas, fluxo de dados,
  responsabilidade de cada módulo.
- [docs/identificacao.md](docs/identificacao.md) — como os insumos e as
  tabelas são reconhecidos e o que mexer quando o INEP mudar a convenção.
- [docs/decisoes.md](docs/decisoes.md) — decisões de domínio D1–D20 e as
  pendentes do dono do projeto; [docs/diferencas_dicionarios.md](docs/diferencas_dicionarios.md)
  compara os dicionários das duas pesquisas.
- [docs/operacao.md](docs/operacao.md) — comandos, testes, paridade, medições,
  bytes vs. caracteres no SPSS e pontos de atenção.
- [docs/instalacao_servidor.md](docs/instalacao_servidor.md) — publicar em
  servidor Linux ou no Streamlit Community Cloud.
- [docs/historico.md](docs/historico.md) — cada mudança, com diagnóstico e
  números medidos (§9: o ETL_2.0).
- [docs/migracao_1_para_2.md](docs/migracao_1_para_2.md) — onde cada coisa do
  1.0 está no 2.0.
- [docs/glossario.md](docs/glossario.md) e
  [docs/perguntas_frequentes.md](docs/perguntas_frequentes.md) — também na
  tela de Ajuda.
- [docs/desenvolvimento/](docs/desenvolvimento/README.md) — documentação para
  desenvolvedores (também na Ajuda do app).
- [CONTRIBUTING.md](CONTRIBUTING.md) — como contribuir.
- [CLAUDE.md](CLAUDE.md) — guia para agentes de IA que forem manter o projeto.

## Ideias futuras

Não implementadas de propósito (fora do escopo combinado ou com decisão de
conteúdo pendente):

- **Ler dicionário `.xls`** direto (exige a dependência `xlrd`).
- **Histórico de processamentos** por edição (exigiria persistência no
  servidor, que hoje não grava nada).
- **Comparar dois resultados** (JSON a JSON) de edições diferentes, além dos
  dicionários.
- **Sugestão de apelido pelo conteúdo**: o Assistente poderia sugerir "é a
  tabela X" quando o conjunto de variáveis de uma aba nova se parece com o da
  edição anterior (o comparador já calcula essa semelhança).
- **Leitor de PDF configurável** para quando o layout do Caderno mudar.
- **`censo.html`**: fontes IBM Plex e Source Serif embutidas (OFL; hoje a
  página usa as do sistema, para o arquivo não crescer) e busca em todas as
  tabelas de uma vez, além da contagem por aba.
