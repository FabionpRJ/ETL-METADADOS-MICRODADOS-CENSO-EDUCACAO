# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). O
histórico detalhado, com diagnósticos e números, está em
[docs/historico.md](docs/historico.md).

## [Não publicado]

## [2.1.0] — 2026-12-18

### Adicionado

- **`censo.html` novo: o guia dos microdados** das duas pesquisas (D20, que
  substitui D14). Título com a edição de verdade ("Guia dos Microdados do
  Censo Escolar 2025", "… do Censo da Educação Superior 2024"), página
  inicial "Sobre este guia" (fontes, cartão por tabela, como ler uma
  variável, legenda dos valores especiais), links diretos
  (`#dicionario/aluno/TP_COR_RACA`) com botão de copiar o nome, busca sem
  acento com filtros por tipo, categorias e ano de coleta e contagem por aba
  (`/` foca, `Esc` limpa), cartão com selos, linha do tempo dos anos,
  categorias recolhidas acima de 10, conceito casado e questionário da
  tabela, notas da tabela e selo de nome repetido (Educação Superior),
  "Baixar CSV" das variáveis filtradas, impressão com uma tabela por página,
  tema escuro, teclado e celular. Funciona sem rede (sem Google Fonts) e
  desenha só a tabela ativa, em lotes.
- `[textos.censo_html]` na configuração (e no perfil da Educação Superior):
  título, subtítulo, fonte, unidade, nome curto e a ordem e o nome dos modos.
- Chave `meta` no app-data do `censo.html` (pesquisa, títulos, edição, data
  de geração, versão do ETL, contagens, valores especiais e ligações).
- Revisão manual: um conceito rejeitado sai também do `censo.html` (do cartão
  da variável); os quatro blocos de dados não mudam.

- **Censo da Educação Superior e saída completa** (D18).
  - `config/pesquisas/educacao_superior.toml`: registro próprio das sete
    tabelas (IES, Local de Oferta, Biblioteca, Laboratório, Curso, Docente,
    Aluno) em F1–F7, prefixo `ces` e saída completa ligada.
  - Dicionário: coluna opcional "Observação" (sempre em `var_notes`), tipo
    `Date` e tipos sem diferença de caixa; legenda de cores, destaques por
    variável, títulos extras, rodapé e células fora das colunas passam a ser
    guardados.
  - Saída completa (`dicionario.saida_completa`, `--completo`, caixa
    "Saída completa do dicionário"): `var_notes` recebe as notas "Não
    aplicável", os destaques, os anos exatos de coleta e outras marcações da
    matriz; `datafile.notes`, o rodapé, a legenda e os títulos extras; cada
    tabela do `censo.html` ganha `notas`. Desligada por padrão no Censo
    Escolar, para manter a paridade com o 1.0.
  - A configuração guarda a pesquisa, o ano e os perfis
    (`configuracao.para_pesquisa`); `comparar` usa o registro da pesquisa e
    aponta mudança na Observação.
  - Comparação dos dois dicionários em `docs/diferencas_dicionarios.md`.
- **Um módulo de PDF por tipo de material** (D19). O ETL identifica sozinho
  se o material é do Censo Escolar ou do Censo da Educação Superior e
  encaminha os PDFs ao módulo de cada um:

  ```
  dicionário + nomes ─► identificação ─► despacho ─┬─► módulo CEB (Caderno + questionários numerados)
  (leitores/material)   (pdf/despacho)              └─► módulo CES (formulários "MÓDULO", sem Caderno)
                                                                │ contrato comum (pdf/contrato)
                                                                ▼
                                       casamento → JSON, censo.html, relatório → interface
  ```

  - `censo_etl/leitores/material.py`: identificação pela pesquisa forçada
    (`--pesquisa`), pelo conteúdo do dicionário (`CO_ENTIDADE` / `CO_IES`),
    pelos nomes e, sem sinal, Censo Escolar com aviso. A interface e a CLI
    mostram "Material identificado: …" e não pedem escolha.
  - `censo_etl/leitores/pdf/`: `contrato.py`, `despacho.py`, `comum/`,
    `ceb/` (os leitores de sempre) e `ces/` (novo).
  - Educação Superior: os formulários do Anexo II viram `var_qstn_qstnlit`
    (272 de 806 variáveis no pacote de 2025) e o bloco de questionários do
    `censo.html`; o pacote é localizado com o perfil do material.
  - Testes: `test_material.py`, `test_despacho.py`, `test_ces_questionarios.py`
    (os de PDF real usam `CENSO_ETL_INSUMOS_CES`).
- Documentação para desenvolvedores em `docs/desenvolvimento/` (visão geral,
  ambiente, percurso de um processamento, 13 receitas de manutenção, testes,
  armadilhas, fluxo de Git/GitHub) e a aba **Ajuda → Documentação para
  desenvolvedores** no app, com seletor de guias e busca.
- Referência dos módulos gerada do código (`scripts/gerar_referencia.py`).
- `tests/test_documentacao.py`: links, caminhos, funções e subcomandos citados
  nos documentos existem.
- `CONTRIBUTING.md`, modelos de pull request e de issue, workflow de CI
  (`.github/workflows/testes.yml`).
- `repositorio_url` em `config/interface.toml`: links para o código no GitHub.

### Mudado

- Paridade do `censo.html`: só o bloco app-data, sem `meta`, é comparado com
  o ETL_1.0 (`tests/comparacao.py:comparar_app_data`); o HTML em volta é
  novo. Os quatro blocos de dados não mudaram.
- Sai `censo_html._TEXTOS_EDUCACAO_SUPERIOR` (troca de frases por `replace`)
  e o "2025" fixo no título do `censo.html`.
- Leitores de PDF do Censo Escolar movidos para `censo_etl/leitores/pdf/ceb/`
  e `texto_garbled` para `leitores/pdf/comum/texto.py`, sem mudar a lógica:
  a saída dos 5 pacotes do Censo Escolar é idêntica, byte a byte.
- Identificação da pesquisa: o conteúdo do dicionário passa a valer mais que
  o nome dos arquivos (antes, um nome com "educação superior" vencia), e a
  falta de sinal gera aviso em vez de cair em silêncio no Censo Escolar.
- Educação Superior: sem os avisos de "Caderno de Conceitos ausente", que não
  se aplicam (o CES não publica Caderno).
- Dicionário do Censo da Educação Superior: categorias no formato `0. Não` /
  `1. Sim` agora viram rótulos de valor (`var_catgry_labels`) — antes eram lidas
  como nota e as variáveis chegavam sem categorias ao Metadata Editor. Linhas
  `(.) Não aplicável…` viram nota de aplicabilidade.
- `var_universe` no Censo da Educação Superior: "Instituição de Educação
  Superior (IES), pública ou privada, declarada em {ano}". A pesquisa é
  detectada pelo nome do dicionário ou do zip; na CLI, `--pesquisa` (D5).
- Ajuda: as decisões de domínio (`docs/decisoes.md`) saíram da aba própria e
  viraram um guia no seletor da **Documentação para desenvolvedores**.
- Docstrings em todos os módulos, classes e funções públicas (sem mudança de
  comportamento).

### Corrigido

- Ordenação das abas do dicionário guarda a posição canônica: some o
  `ValueError: tuple.index` da interface com tabelas fora do registro.

## [2.0.0] — 2026-11-26

Segunda geração do ETL. A saída é idêntica, byte a byte, à do ETL_1.0 com a
configuração padrão (5 pacotes × 8 cenários, `pytest -m lento`).

### Adicionado

- Configuração externa em `config/*.toml` (tabelas, identificação, dicionário,
  valores especiais, casamento, formato, textos), validada na carga.
- Perfis de edição: `config/edicoes/<ano>.toml` e perfil enviado na interface
  (`--perfil` na CLI), com `[acrescentar…]` para estender listas.
- Assistente de nova edição (interface e `python -m censo_etl assistente`):
  pendências do pacote → perfil TOML.
- Comparação de edições (interface e `python -m censo_etl comparar`).
- Explorar resultado: qualidade por tabela, filtros, origem e pontuação de cada
  campo, revisão de casamentos aplicada ao pacote, arquivo de revisão,
  prévia do censo.html.
- Coluna `revisao` no relatório de casamento, só quando há revisão.
- Vários questionários por tabela (`questionarios` é lista).
- Confiança (pontuação × limiar) no relatório de reconhecimento.
- Downloads avulsos, resumo para copiar, estimativa de tempo.
- `python -m censo_etl configuracao` (configuração efetiva em TOML).
- `pipeline.gerar_metadados`: `configuracao=`, `progresso=`, `cancelar=`.
- Scripts: `rodar_cenarios.py` (paridade), `medir.py` (tempo e memória),
  `verificar_navegador.py` (download real no Chromium).
- Documentação: arquitetura, configuração, roteiro de edição nova, migração,
  glossário, perguntas frequentes, CLAUDE.md.

### Mudado

- Interface reescrita em páginas (`app.py` + `interface/`), tema claro/escuro,
  sessão que sobrevive à troca de página.
- Núcleo reorganizado em camadas (`dominio/`, `insumos/`, `leitores/`,
  `enriquecimento/`, `saidas/`, `analise/`, `configuracao/`).
- Constantes de domínio viraram funções que leem a configuração ativa.
- Ferramentas `.sav` aceitam qualquer tabela; sem `--tabelas`, todas as que
  têm JSON na pasta.
- Dois avisos do log apontam para `config/` em vez de arquivos `.py`.
- Cache do Caderno por seção na versão 3 (guarda título e pontuação dos
  casamentos).

### Mantido de propósito

- Template do `censo.html`, versões das dependências (Streamlit 1.58,
  Starlette 1.7.0), decisões D1–D11, argumentos da CLI e atalhos da raiz,
  `streamlit run app.py`.

## [1.0] — 2026-11

ETL_1.0, em `../ETL_1.0` (referência de paridade).
