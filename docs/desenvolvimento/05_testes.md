# Testes

## Os tipos de teste e quando usar cada um

| Tipo | Onde | Quando escrever | Roda com |
|---|---|---|---|
| Unitário do núcleo | `tests/test_dicionario.py`, `test_identificacao.py`, `test_metadata_editor.py`, `test_valores_especiais.py`, `test_casamento.py`… | toda regra nova ou mudada | `pytest` |
| Configuração e perfis | `tests/test_configuracao.py` | chave nova em `config/`, validação nova | `pytest` |
| Edição nova ponta a ponta | `tests/test_edicao_sintetica.py` | pendência nova no Assistente, mudança que deve se resolver por perfil | `pytest` |
| Análise e serviço | `tests/test_analise.py`, `tests/test_servico.py` | comparador, revisão, qualidade, empacotamento | `pytest` |
| Interface | `tests/test_app.py` (AppTest) | tela nova, fluxo novo, mensagem que o usuário vê | `pytest` |
| Documentação | `tests/test_documentacao.py` | (já existe) — confere estes guias | `pytest` |
| Pacotes reais | marcados `insumos` | comportamento sobre um pacote do INEP | `pytest -m insumos` |
| Paridade | `tests/test_paridade.py` (marcado `lento`) | (já existe) — rode ao mexer no núcleo | `pytest -m lento` |

Regra prática: **corrigiu um bug? escreva primeiro o teste que falha.** Uma
mudança de convenção do INEP que o sistema não absorve tem de quebrar num teste
pequeno, não no meio de um processamento de 500 MB.

## Fixtures e dados de teste

- `tests/conftest.py:dicionario_minimo` — uma planilha no layout do INEP com
  uma aba de Escola (4 variáveis, categorias, nota de aplicabilidade) e uma
  aba de legenda. Serve para quase tudo.
- `tests/conftest.py:PASTA_INSUMOS` — onde estão os ZIPs reais
  (`CENSO_ETL_INSUMOS` ou `../ETL_1.0/exemplo_input`).
- Para um dicionário específico, monte com `openpyxl` em memória; há
  ajudantes prontos em `tests/test_dicionario.py` (`_planilha`, `_tabela`) e em
  `tests/test_edicao_sintetica.py` (`_aba`).
- Para testar com outra configuração, sem tocar em `config/`:

  ```python
  from censo_etl import configuracao
  cfg = configuracao.carregar(perfis=[("perfil.toml", '[acrescentar.identificacao]\ntokens_ruido = ["x"]')])
  with configuracao.usar(cfg):
      ...   # tudo aqui enxerga o perfil
  ```

## Testar a interface com AppTest

```python
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("app.py", default_timeout=120)
at.run()
at.switch_page("interface/paginas/gerar.py").run()
_widget(at.file_uploader, "Dicionário").set_value((nome, conteudo, "application/octet-stream")).run()
assert not at.exception
```

- `tests/test_app.py:_app` abre o app já numa página;
  `tests/test_app.py:_widget` acha um widget pelo trecho do rótulo.
- Estado da sessão: `at.session_state["etl"]` é a `interface/estado.py:Sessao`
  — dá para ler o resultado ou preparar uma situação (ex.: acrescentar uma
  rejeição antes de clicar em "Aplicar revisão").
- `at.switch_page(...)` mantém a sessão: é assim que se testa que trocar de
  página não perde nada.
- O AppTest **não** passa pelo servidor HTTP: o download real só é testado por
  `scripts/verificar_navegador.py`.
- A variável `STREAMLIT_BROWSER_GATHER_USAGE_STATS=false` é posta por uma
  fixture automática em `tests/test_app.py`.

## Paridade com o ETL_1.0

Como gerar a referência e rodar: [operacao.md](../operacao.md#paridade-com-o-etl_10).
Aqui, o que o código faz:

- `scripts/rodar_cenarios.py:CENARIOS` são os 8 cenários; para cada pacote,
  `scripts/rodar_cenarios.py:cenarios_do_pacote` monta os argumentos de
  `gerar_metadados`.
- `tests/comparacao.py:comparar_pacote` compara JSONs e o `app-data` do
  `censo.html` (sem a chave `meta`, e só ele: o HTML em volta é livre, D20)
  como objeto **e** em bytes, o relatório em bytes, os caches pelo conteúdo, e
  exige que todo aviso da referência apareça na saída nova.
- Saída de falha: o caminho exato da primeira diferença, ex.
  `…/ceb2022_microdados_cadastro_escolas_import_metadata_editor.json: $.variables[0].var_respunit: '' × 'Escola'`.

### Quando a diferença é intencional

Há dois tipos:

1. **Mudança de contrato** (o metadado muda): receita 5 de
   [Receitas de manutenção](04_receitas_de_manutencao.md) — decisão registrada
   e referência regenerada.
2. **Mudança que não é do metadado** (texto de aviso, cache interno): registre
   a exceção em `tests/comparacao.py` — `tests/comparacao.py:AVISOS_REESCRITOS`
   (aviso antigo → novo) ou `tests/comparacao.py:CHAVES_DE_BASTIDOR` (chaves
   do cache que o JSON não lê) — e explique em `docs/historico.md`.

Nunca "conserte" a paridade mudando a referência sem entender cada diferença.

## Verificação no navegador e medição

```bash
python scripts/verificar_navegador.py [pacote.zip]   # upload → processar → download, compara com a referência
python scripts/medir.py --vezes 3                    # tempo e pico de memória, 1.0 × 2.0
```

`verificar_navegador.py --raiz ../ETL_1.0 --pagina ""` mede o 1.0 do mesmo
jeito, para comparar memória.

## Antes de cada commit

```bash
pytest && ruff check .
python scripts/gerar_referencia.py --verificar   # o teste também confere
```

E `pytest -m lento` se mexeu em `censo_etl/` ou `config/`.
