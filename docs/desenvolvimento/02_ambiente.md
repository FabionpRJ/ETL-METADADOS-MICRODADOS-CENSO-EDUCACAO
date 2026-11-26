# Ambiente de desenvolvimento

Do zero até rodar app, CLI e testes. Testado num venv novo em Linux.

## 1. Pré-requisitos

- **Python 3.13** (`python3.13 --version`). O projeto não foi testado em
  outras versões; o Streamlit Community Cloud também precisa ser configurado
  para 3.13.
- `git`.
- Opcional, para a verificação no navegador: Chromium e chromedriver.

## 2. Ambiente virtual e dependências

```bash
cd ETL_2.0
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt        # inclui requirements.txt + pytest + ruff
```

As versões são **fixas**, inclusive dependências indiretas. Duas têm motivo
registrado, não troque sem ler:

- `starlette==1.7.0` — a 1.8 quebra o download do ZIP no Streamlit 1.58
  ([historico.md](../historico.md) §8.14, [Armadilhas](06_armadilhas.md));
- `pyarrow==24.0.0` — a 26.0.0 tem segfault conhecido.

Não há `pyproject.toml`: pytest em `pytest.ini`, ruff em `ruff.toml`.

## 3. Rodar

```bash
streamlit run app.py                  # interface em http://localhost:8501
python -m censo_etl --help            # CLI
python -m censo_etl reconhecer pacote.zip
```

## 4. Testes e lint

```bash
pytest                 # rápido (~10 s): tem de ficar verde antes de qualquer commit
ruff check .           # tem de ficar limpo
```

`pytest.ini` deixa os testes marcados `lento` de fora por padrão.

## 5. Insumos reais e referência de paridade (opcional, mas necessário para mudar o núcleo)

Os pacotes do INEP não estão no repositório (centenas de MB). Os testes os
procuram em `../ETL_1.0/exemplo_input/`; outra pasta com:

```bash
export CENSO_ETL_INSUMOS=/caminho/para/os/zips
```

A referência de paridade é a saída do código do ETL_1.0, gravada uma vez em
`.referencia/saida/` (fora do Git):

```bash
PYTHONDONTWRITEBYTECODE=1 python scripts/rodar_cenarios.py ../ETL_1.0 .referencia/saida
pytest -m lento        # compara o 2.0 com ela (~10 min)
pytest -m insumos      # outros testes com os pacotes reais
```

`PYTHONDONTWRITEBYTECODE=1` evita criar `__pycache__` dentro do ETL_1.0, que é
somente leitura. Sem insumos ou sem referência, esses testes são **pulados**
com o motivo — não falham.

## 6. Verificação no navegador (antes de release)

```bash
pip install selenium                      # fora de requirements-dev.txt de propósito
python scripts/verificar_navegador.py     # sobe o app, envia o ZIP de 2025, baixa e compara
```

## 7. Configuração do editor

- Formatação: siga o estilo existente; `ruff check .` aponta imports fora de
  ordem (`ruff check . --fix` corrige só a ordem dos imports).
- `ruff.toml` lista os módulos próprios em `known-first-party`; um módulo novo
  em `scripts/` importado por teste precisa entrar lá.

## Problemas comuns

| Sintoma | Causa |
|---|---|
| `ModuleNotFoundError: censo_etl` | rodando fora de `ETL_2.0/`; o pacote não é instalado, entra pelo `pythonpath` do `pytest.ini` e pelo `sys.path` do `app.py` |
| testes `insumos`/`lento` pulados | insumos ou `.referencia/saida` ausentes (seção 5) |
| upload recusado acima de 200 MB | `streamlit run` fora de `ETL_2.0/` não lê `.streamlit/config.toml` |
| `I001 Import block is un-sorted` | rode `ruff check . --fix` |
