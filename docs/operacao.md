# Operação

Como rodar, testar e o que vigiar. Para mudar o código, veja também
[desenvolvimento/README.md](desenvolvimento/README.md) (receitas de
manutenção, testes e armadilhas).

## Comandos

```bash
# interface (uso normal) — só metadados
streamlit run app.py

# o mesmo pela linha de comando
python -m censo_etl gerar dicionario.xlsx pasta_saida pasta_questionarios caderno.pdf
python -m censo_etl gerar dicionario.xlsx saida --tabelas escola turma --ano 2025
python -m censo_etl gerar dicionario_2026.xlsx saida --perfil perfil_2026.toml

# edição nova
python -m censo_etl reconhecer pacote.zip            # o que o pacote traz
python -m censo_etl comparar dic_2025.xlsx dic_2026.xlsx --csv diferencas.csv
python -m censo_etl assistente pacote.zip --saida perfil_2026.toml
python -m censo_etl configuracao --ano 2026          # configuração efetiva, em TOML

# .sav, fora do serviço — partem dos JSONs acima
python -m censo_etl criar-sav-vazio pasta_json [pasta_saida] --tabelas escola turma
python -m censo_etl popular-sav pasta_csv pasta_json --modo 1 --tabelas escola turma
```

Os scripts `gerar_json_metadata_editor.py`, `criar_sav_vazio.py` e
`popular_sav.py` da raiz continuam funcionando, com os mesmos argumentos: são
atalhos para os subcomandos acima.

## Testes

```bash
pip install -r requirements-dev.txt
pytest                      # unitários, configuração, assistente e interface (~10 s)
pytest -m lento             # paridade com o ETL_1.0: 5 pacotes × 8 cenários (~10 min)
pytest -m insumos           # testes que leem os pacotes reais
ruff check .
```

Os pacotes reais do INEP ficam **fora do repositório**. Por padrão, os testes
usam os de `../ETL_1.0/exemplo_input/`; aponte outra pasta com
`CENSO_ETL_INSUMOS=/caminho`. Sem eles, os testes de insumos e de paridade são
pulados com o motivo.

### Paridade com o ETL_1.0

A referência é a saída do código do 1.0, gravada uma vez:

```bash
PYTHONDONTWRITEBYTECODE=1 python scripts/rodar_cenarios.py ../ETL_1.0 .referencia/saida
```

São os 8 cenários do 1.0 (completo, só dicionário, sem Caderno, sem
questionários, recorte de 2 tabelas, sem HTML, HTML sem questionários, cache
reaproveitado) em cada pacote: `ceb2025_CSV.zip`, `microdados_censo_escolar_2022.zip`,
`…2023.zip`, `…2024.zip` e a pasta `ETL_1.0/OUTROS/microdados_censo_escolar_2025`
(convenção "Anexos"). `pytest -m lento` roda os mesmos cenários com o 2.0 e
compara: JSONs e o `app-data` do censo.html (sem a chave `meta`; o HTML em
volta é livre desde a D20) como objeto **e em bytes**, relatório em bytes,
caches pelo conteúdo e todos os avisos da referência. As diferenças
intencionais (avisos que agora apontam para `config/`, as chaves de bastidor
do cache e o template novo do censo.html) estão listadas em
`tests/comparacao.py`. Para
comparar duas pastas à mão: `python tests/comparacao.py <referência> <nova>`.

### Verificação no navegador (antes de cada release)

```bash
pip install selenium            # fora de requirements-dev.txt
python scripts/verificar_navegador.py [pacote.zip]
```

Sobe o app, abre o Chromium headless, envia o pacote, processa, **baixa o ZIP
pelo botão** e compara cada arquivo baixado, byte a byte, com a referência do
1.0. É o único teste que passa pela rota de download do servidor, onde a
Starlette 1.8 quebrou o 1.0 (§8.14 do histórico). Obrigatório ao subir o
Streamlit ou a Starlette.

## Medições

`python scripts/medir.py` roda o pacote completo de 2025 (seis tabelas, com
Caderno, questionários e censo.html) em subprocessos novos, no 1.0 e no 2.0,
e mostra a mediana do tempo e do pico de RSS. Medido em 2026-11-26 (Intel
Core i5-1135G7), três execuções por versão:

| Versão | Tempo do pipeline (mediana [mín–máx]) | Pico de RSS do pipeline |
|---|---:|---:|
| ETL_1.0 | 30,9 s [29,8–36,5] | 97 MB |
| ETL_2.0 | 28,2 s [28,1–28,4] | 100 MB |

O pico de memória do servidor Streamlit inteiro — upload pelo navegador,
processamento e download — é medido por `scripts/verificar_navegador.py`
(`VmHWM` do processo). Mesmo método, mesma máquina, 2026-11-26:

| Pacote | ETL_1.0 | ETL_2.0 |
|---|---:|---:|
| `ceb2025_CSV.zip` (85 MB, seis tabelas, com Caderno) | 380 MB | 391 MB |
| `microdados_censo_escolar_2024.zip` | — | 278 MB |
| `microdados_censo_escolar_2023.zip` | — | 273 MB |
| `microdados_censo_escolar_2022.zip` | — | 252 MB |

O 2.0 fica ~3 % acima do 1.0 no caso mais pesado. Nenhuma das duas versões
fica nos ~290 MB que o README do 1.0 registrava (§8.14, medidos de outra
forma); dentro do limite de ~1 GB do Community Cloud, mas processamentos
simultâneos somam. A leitura dos PDFs continua sendo a maior parte do tempo.

## Bytes vs. caracteres no SPSS (crítico)

**Toda largura do formato SPSS é medida em bytes; todo `tamanho` do dicionário
do INEP, em caracteres.** Com acentos os dois divergem, e isso já derrubou duas
importações ([historico.md](historico.md) §8.3 e §8.4). Vale também para o
serviço: `loc_width`, `var_format` e os rótulos vão no JSON que o Metadata
Editor importa.

**Rótulos** (`sav/gravacao.py`): variável até 256 bytes, valor até 120 bytes.
Acima disso o readstat trunca por conta própria no byte exato, partindo
caractere multibyte (o `…` tem 3 bytes) e deixando UTF-8 inválido no arquivo.
`truncar` corta por bytes, com reserva para as reticências, para o readstat
nunca precisar truncar. Um rótulo de 254 caracteres com acentos ocupa 258
bytes.

**Dados de texto**: o formato `A<n>` também conta bytes. "2115 ET 4ª" tem 10
caracteres e 11 bytes; declarar `A10` faz um leitor que fatia pela largura
cortar o `ª` ao meio. `construir_meta_sav` declara `A{max(tamanho do
dicionário, bytes reais)}`.

Coluna de texto é detectada por `not is_numeric_dtype(...)`, não por
`dtype == object`: conforme a versão do pandas o texto vem como `object` ou
como `str`.

## Pontos de atenção

- **`pd.set_option("future.infer_string", False)`** em `censo_etl/sav/__init__.py`
  não é cosmético: as strings apoiadas em pyarrow (padrão do pandas 3) já
  causaram segfault em `libarrow.so` ao gravar com pyreadstat. Não remova.
- **Limite de upload do Streamlit** (200 MB por padrão). No modo por arquivos
  só entram o `.xlsx` e PDFs. Um pacote completo do INEP passa disso no modo
  ZIP: ajuste `server.maxUploadSize` em `.streamlit/config.toml` ou use o modo
  por arquivos.
- **`case_count` sai 0** nos JSONs do serviço. É esperado
  ([decisoes.md](decisoes.md) D8); `popular-sav` o preenche.
- **Revise o `relatorio_casamento.csv` antes de publicar.** Boa parte dos
  metadados semânticos vem de similaridade; a coluna `valores_especiais` mostra
  o que saiu de categoria.
- **Questionário de Turma não é numerado** e passa pela extração por layout
  (16 rótulos, contra 59 questões da Escola). Turma e curso técnico recuperam
  28 e 3 variáveis com `var_qstn_qstnlit`; as demais são contagens `QT_*` sem
  campo no formulário.
- **Códigos especiais pelo rótulo** e **88888 como imputação pendente de
  validação**: ver [decisoes.md](decisoes.md) D1 e D2.
- **Botão Cancelar** depende do Streamlit abortar o script quando há interação:
  para no próximo ponto de verificação, não instantaneamente. Não foi testado
  sob carga real.
- **Em aberto — HTTP 500 na importação do `.sav` da escola** (só afeta quem
  gera `.sav` pelas ferramentas standalone). Diagnóstico e kit de bisecção em
  [historico.md](historico.md) §8.5.
- **A configuração ativa vive numa `ContextVar`.** Código novo que rode fora
  de `gerar_metadados` (um script, um teste) enxerga a configuração padrão, a
  menos que use `with configuracao.usar(cfg):`. Nunca guarde valores da
  configuração em constantes de módulo: um perfil não os alcançaria.
- **Arquivos enviados ficam na sessão** (`interface/estado.py`), em memória,
  até a sessão acabar ou o usuário clicar em "Trocar"/"Processar novo
  arquivo". Um ZIP de 85 MB ocupa 85 MB por sessão ativa.
- **`model.json` do Metadata Editor não está no repositório.** Sem ele, a
  conformidade de `var_universe`, `var_concept`, `var_catgry` e `var_sumstat` é
  leitura do padrão DDI, não verificação.
- **Não versionar** `.zip`, `.sav`, `.xlsx`, `.pdf`, insumos do INEP, saídas
  nem `.referencia/` — ver `.gitignore`.
