# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). O
histórico detalhado, com diagnósticos e números, está em
[docs/historico.md](docs/historico.md).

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
