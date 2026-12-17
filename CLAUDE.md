# CLAUDE.md — guia para agentes de IA que mantêm o ETL_2.0

Gerador de metadados do Censo Escolar e do Censo da Educação Superior (INEP)
para o World Bank Metadata Editor (a Educação Superior entra por
`config/pesquisas/educacao_superior.toml`; ver docs/decisoes.md D18).
Python 3.13, Streamlit 1.58. Código, nomes, mensagens e documentação
**em português**. Leia o README e `docs/arquitetura.md` antes de mudar algo.

## Comandos

```bash
source venv/bin/activate              # ou: python3.13 -m venv venv && pip install -r requirements-dev.txt
pytest                                # rápido (~10 s); tem de ficar verde
pytest -m lento                       # paridade com o ETL_1.0 (~10 min, precisa dos insumos)
ruff check .                          # tem de ficar limpo (regras E, F, W, I, B, UP)
streamlit run app.py                  # interface
python -m censo_etl --help            # CLI
python scripts/medir.py               # tempo e memória, 1.0 × 2.0
python scripts/verificar_navegador.py # upload → processar → download real (pip install selenium)
```

Insumos reais: `../ETL_1.0/exemplo_input/` (ou `CENSO_ETL_INSUMOS`). Referência
de paridade: `.referencia/saida/` (gerar com
`PYTHONDONTWRITEBYTECODE=1 python scripts/rodar_cenarios.py ../ETL_1.0 .referencia/saida`).

## Onde as coisas estão

- `censo_etl/` — núcleo. `pipeline.gerar_metadados` orquestra; camadas em
  `dominio/`, `insumos/`, `leitores/`, `enriquecimento/`, `saidas/`, `analise/`.
- `censo_etl/leitores/pdf/` — **um módulo por tipo de material** (D19). O
  material é identificado sozinho (`leitores/material.py`: `--pesquisa` >
  conteúdo do dicionário > nomes > Censo Escolar com aviso) e o despacho
  escolhe o módulo:

  ```
  identificar_material ─► despacho.tratador_para ─┬─► ceb/  Caderno + questionários numerados
                                                  └─► ces/  formulários "MÓDULO", sem Caderno
                                contrato.py (Questao, FontesCaderno) ─► casamento ─► saídas
  ```

  `comum/` só tem o que é igual nos dois. Material novo = pasta nova com um
  `TRATADOR` + uma linha em `despacho.py` (receita 12 do guia de manutenção).
- `config/*.toml` — conhecimento de domínio (tabelas, palavras, marcadores,
  limiares, textos). `config/edicoes/<ano>.toml` = perfil de uma edição.
- `interface/` — Streamlit. `telas/` desenha; `estado.py` é o único que toca
  `st.session_state`; `insumos.py` liga a sessão ao núcleo.
- `docs/` — a tela de Ajuda lê `glossario.md`, `perguntas_frequentes.md` e
  `nova_edicao.md` daqui (uma aba cada); `decisoes.md` aparece como guia no
  seletor da "Documentação para desenvolvedores" (`GUIAS_EXTRAS`).
- `docs/desenvolvimento/` — **guias para quem mantém o código** (receitas de
  manutenção, testes, armadilhas); também na aba "Documentação para
  desenvolvedores" da Ajuda, via `interface/documentacao.py`. Todo caminho e
  toda função citados neles são conferidos por `tests/test_documentacao.py`;
  ao renomear algo, corrija o guia. `08_referencia_dos_modulos.md` é gerado:
  rode `python scripts/gerar_referencia.py` ao mudar módulos ou docstrings.

## Armadilhas críticas (já custaram caro — ver docs/historico.md)

1. **Paridade.** A saída (JSONs, relatório e o bloco app-data do censo.html,
   sem a chave `meta`) tem de ser idêntica, byte a byte, à do ETL_1.0 com a
   configuração padrão; o HTML em volta do app-data é livre (D20). Qualquer diferença em
   `pytest -m lento` é bug até prova em contrário — pergunte antes de aceitar.
   Diferença intencional nova: registre em `tests/comparacao.py` e em
   `docs/historico.md`.
2. **Bytes, não caracteres, no SPSS.** Larguras `A<n>` e rótulos de `.sav` são
   medidos em bytes UTF-8 (`sav/gravacao.py`, §8.3/§8.4). Nunca troque por `len()`.
3. **Starlette 1.7.0 fixa.** A 1.8 quebra o download no Streamlit 1.58 (§8.14).
   Não suba Streamlit/Starlette sem rodar `scripts/verificar_navegador.py`.
4. **`pd.set_option("future.infer_string", False)`** em `censo_etl/sav/__init__.py`
   evita segfault do pyarrow ao gravar `.sav`. Não remova. `pyarrow==24.0.0` fixo.
5. **Configuração ativa.** Os módulos leem `configuracao.ativa()` a cada chamada.
   Nunca congele um valor de domínio em constante de módulo nem em
   `functools.cache` que dependa da configuração: um perfil não o alcançaria.
6. **Nada de `import streamlit` em `censo_etl/`.** Lógica testável vai para o
   núcleo ou `censo_etl/servico.py`.
7. **Widgets perdem estado ao trocar de página.** Guarde arquivos e escolhas em
   `interface/estado.Sessao` e semeie o widget com `ligar(...)`.
8. **Módulos de PDF separados.** Nada do Censo da Educação Superior em
   `leitores/pdf/ceb/`, nada do Censo Escolar em `ces/`; `if pesquisa == …`
   no pipeline ou na interface é sinal de que falta um campo no contrato
   (`tem_caderno`, `nome`). Mexeu em `ceb/`? A paridade (`pytest -m lento`) é
   a prova. Testes com o pacote real da Educação Superior pedem
   `CENSO_ETL_INSUMOS_CES` (pasta extraída).
9. **Decisões de domínio (docs/decisoes.md D1–D20) não se mudam** sem o dono do
   projeto. As pendentes estão listadas no fim desse arquivo.

## Convenções

- Funções curtas, dataclasses entre etapas (nunca `dict` solto), type hints,
  `from __future__ import annotations`.
- `logging` (logger `censo_etl`) no núcleo, nunca `print`; avisos com
  `log.warning` chegam à tela de resultado. Exceção de domínio:
  `EntradaInvalida` (e `ConfiguracaoInvalida`); `sys.exit` só na CLI.
- Docstring de módulo diz o que ele faz e o que **não** faz; comentários só
  para o porquê.
- Mudança de convenção do INEP: primeiro tente resolver por configuração
  (`docs/configuracao.md`); fixe o caso num teste (`test_identificacao`,
  `test_dicionario`, `test_valores_especiais`, `test_edicao_sintetica`).
- Commits pequenos, mensagem em português, no imperativo descritivo.

## O que nunca fazer

- Versionar insumos do INEP, `.zip`, `.sav`, `.xlsx`, `.pdf`, saídas ou `.referencia/`.
- Alterar arquivos em `../ETL_1.0/` (é a referência; só leitura).
- Fazer chamadas de rede em operação, gravar estado permanente no servidor ou
  adicionar telemetria.
- Usar logotipos ou marcas oficiais sem arquivo e autorização do dono do projeto.
- Declarar paridade, desempenho ou "funciona" sem o teste ou a medição que prove.
