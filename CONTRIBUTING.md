# Como contribuir

Obrigado por ajudar a manter o ETL_2.0. Este arquivo é o resumo; o guia
completo está em [docs/desenvolvimento/README.md](docs/desenvolvimento/README.md)
(também no app, em **Ajuda → Documentação para desenvolvedores**).

## Ambiente

```bash
python3.13 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
pytest && ruff check .
```

Detalhes, insumos reais e referência de paridade:
[docs/desenvolvimento/02_ambiente.md](docs/desenvolvimento/02_ambiente.md).

## Antes de abrir um pull request

- `pytest` e `ruff check .` verdes.
- Mexeu em `censo_etl/` ou `config/`? Rode `pytest -m lento` (paridade com o
  ETL_1.0). Se a saída mudou de propósito, siga a receita 5 de
  [docs/desenvolvimento/04_receitas_de_manutencao.md](docs/desenvolvimento/04_receitas_de_manutencao.md).
- Mudou dependências ou o download? Rode `python scripts/verificar_navegador.py`.
- Mudou um módulo ou uma docstring? Rode `python scripts/gerar_referencia.py`.
- Atualize `CHANGELOG.md` e, quando couber, `docs/decisoes.md` e
  `docs/historico.md`.

## Regras

- Código, mensagens, commits e documentação em português.
- `censo_etl/` nunca importa `streamlit`.
- Decisões de domínio (D1–D17 em [docs/decisoes.md](docs/decisoes.md)) não
  mudam sem o dono do projeto.
- Nunca versione insumos do INEP (`.zip`, `.xlsx`, `.pdf`, `.csv`, `.sav`)
  nem `.referencia/`.
- Commits pequenos, mensagem descrevendo o que muda; o fluxo completo está em
  [docs/desenvolvimento/07_fluxo_git_e_github.md](docs/desenvolvimento/07_fluxo_git_e_github.md).
