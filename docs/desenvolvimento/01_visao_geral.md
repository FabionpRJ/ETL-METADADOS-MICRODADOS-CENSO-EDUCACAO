# Visão geral

## O que o sistema faz

Recebe os insumos oficiais do Censo Escolar (o **dicionário de variáveis**
`.xlsx`, obrigatório; o **Caderno de Conceitos** e os **questionários** em PDF,
opcionais) e produz os metadados que o World Bank Metadata Editor importa: um
JSON por tabela, um `censo.html` navegável e um relatório de casamento em CSV.
Os microdados (CSVs) **não são lidos** — por isso `case_count` sai 0
([decisoes.md](../decisoes.md) D8).

A parte "inteligente" é ligar cada variável do dicionário aos textos dos PDFs
(pergunta literal, conceito, definição) por **semelhança de palavras**, e
reconhecer os insumos de um pacote cuja estrutura muda a cada ano.

Há duas formas de usar: a interface Streamlit (`streamlit run app.py`) e a
linha de comando (`python -m censo_etl …`). As duas chamam o mesmo núcleo.

## Mapa do código

```mermaid
flowchart TB
    subgraph UI["interface/ (Streamlit)"]
        APP[app.py<br/>navegação] --> TELAS[interface/telas/*<br/>uma tela por arquivo]
        TELAS --> EST[interface/estado.py<br/>sessão tipada]
        TELAS --> INS[interface/insumos.py<br/>sessão → núcleo]
    end
    CLI[censo_etl/cli.py] --> PIPE
    INS --> PIPE[censo_etl/pipeline.py<br/>gerar_metadados]
    INS --> AN[censo_etl/analise/*<br/>reconhecimento, assistente,<br/>comparação, revisão, qualidade]
    PIPE --> LEIT[leitores/<br/>dicionário e PDFs]
    PIPE --> ENR[enriquecimento/<br/>casamento, valores especiais]
    PIPE --> SAI[saidas/<br/>JSON, relatório, censo.html]
    LEIT --> DOM[dominio/<br/>modelos, tabelas, edição]
    CFG[(config/*.toml)] --> CONF[censo_etl/configuracao/<br/>configuração ativa]
    CONF -.lida por.-> LEIT
    CONF -.lida por.-> ENR
    CONF -.lida por.-> SAI
```

| Pasta | Responsabilidade | Não faz |
|---|---|---|
| `app.py` | monta a navegação entre as páginas | nenhuma regra |
| `interface/` | desenha, coleta uploads e escolhas, guarda a sessão | decidir regra de negócio |
| `censo_etl/configuracao/` | lê, mescla e valida `config/*.toml`; mantém a configuração **ativa** | ler insumos |
| `censo_etl/dominio/` | modelos (`Variavel`, `TabelaDicionario`), registro de tabelas, ano e nomes de saída | ler arquivos |
| `censo_etl/insumos/` | reconhecer arquivos pelo nome, abrir o zip, ler cabeçalho de CSV | ler o conteúdo do dicionário |
| `censo_etl/leitores/` | ler o `.xlsx` e os PDFs | casar textos |
| `censo_etl/enriquecimento/` | casar variáveis com textos, classificar valores especiais, formato numérico | gravar arquivos |
| `censo_etl/saidas/` | montar e gravar JSON, relatório e `censo.html` | decidir o que casou |
| `censo_etl/analise/` | relatórios e ferramentas sobre insumos e resultados | gerar os artefatos |
| `censo_etl/sav/` | ferramentas `.sav` fora do serviço | fazer parte do fluxo da interface |
| `config/` | o conhecimento de domínio que muda entre edições | — |

## Três regras de fronteira

1. **`censo_etl/` nunca importa `streamlit`.** Tudo o que for decisão vai para
   o núcleo ou para `censo_etl/servico.py`, onde é testável sem interface.
2. **A interface não decide.** `interface/telas/gerar.py` chama
   `censo_etl/pipeline.py:gerar_metadados` e desenha o que volta.
3. **Valores de domínio vêm da configuração ativa**
   (`censo_etl/configuracao/__init__.py:ativa`), nunca de constantes de módulo —
   senão um perfil de edição não os alcançaria ([decisoes.md](../decisoes.md) D12).

## Onde estão os testes, os scripts e os documentos

- `tests/` — pytest. Rápidos por padrão; `-m lento` roda a paridade com o
  ETL_1.0. Ver [Testes](05_testes.md).
- `scripts/` — `rodar_cenarios.py` (referência de paridade), `medir.py`
  (tempo e memória), `verificar_navegador.py` (download real no Chromium),
  `gerar_referencia.py` (a referência dos módulos).
- `docs/` — documentação de uso e de arquitetura; `docs/desenvolvimento/` —
  estes guias.

## A garantia central: paridade

Com a configuração padrão, o ETL_2.0 produz **exatamente** os mesmos bytes que
o ETL_1.0 (pasta vizinha `../ETL_1.0`, só leitura) em 5 pacotes reais e 8
cenários. Qualquer mudança que altere a saída tem de ser deliberada,
documentada e aprovada — ver a receita "Mudar um campo do JSON" em
[Receitas de manutenção](04_receitas_de_manutencao.md).
