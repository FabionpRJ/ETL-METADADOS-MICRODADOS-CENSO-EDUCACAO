## O que muda

<!-- Em uma ou duas frases: o quê e por quê. Cite a issue, se houver. -->

## Checklist

- [ ] `pytest` e `ruff check .` passaram
- [ ] Mexi em `censo_etl/` ou `config/`: `pytest -m lento` (paridade) passou — **ou** a mudança de contrato está documentada (decisão em `docs/decisoes.md`, `docs/especificacao.md`, referência regenerada)
- [ ] Mudaram dependências ou o download: rodei `python scripts/verificar_navegador.py`
- [ ] Há testes para o que mudou
- [ ] `CHANGELOG.md` atualizado; `docs/historico.md` e `docs/decisoes.md` quando cabia
- [ ] Referência dos módulos regenerada (`python scripts/gerar_referencia.py`), se mudei módulos ou docstrings
- [ ] Nenhum insumo do INEP, `.zip`, `.sav`, `.xlsx`, `.pdf` ou `.referencia/` no diff
- [ ] Nada em `censo_etl/` importa `streamlit`

## Como verificar

<!-- Comandos ou passos na interface para conferir a mudança. -->
