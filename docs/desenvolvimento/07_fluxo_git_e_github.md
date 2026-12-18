# Fluxo de Git e GitHub

## Branches

- `main` é sempre publicável: testes verdes, paridade comprovada.
- Trabalhe numa branch por assunto: `edicao-2026`, `corrige-leitura-caderno`,
  `doc-receitas`.
- Uma edição nova do Censo é uma branch com o perfil
  `config/edicoes/<ano>.toml`, os testes do pacote e a seção do histórico.

## Commits

Pequenos, um passo lógico cada, mensagem em português descrevendo o que muda
(veja `git log`):

```text
Registra a edição 2026: aba de Estabelecimento como apelido de Escola

Perfil config/edicoes/2026.toml gerado pelo Assistente e revisado.
Pacote de 2026 em _PACOTES (tests/test_dicionario.py).
```

## O que atualizar junto com o código

| Mudou… | Atualize |
|---|---|
| comportamento visível ou saída | `CHANGELOG.md` (seção "Não publicado" → versão) |
| uma regra de conteúdo | `docs/decisoes.md` (nova decisão) e `docs/especificacao.md` |
| algo com diagnóstico ou número medido | `docs/historico.md` (nova seção) |
| uma chave de `config/` | `docs/configuracao.md` |
| um módulo, função pública ou docstring | `python scripts/gerar_referencia.py` |
| o jeito de manter | o guia certo em `docs/desenvolvimento/` |

## Pull request

O modelo em `.github/pull_request_template.md` já traz o checklist. Em
resumo, quem revisa confere:

1. `pytest` e `ruff check .` verdes (o CI roda os dois, se configurado).
2. `pytest -m lento` passou, ou a mudança de contrato está documentada
   (decisão + especificação + referência regenerada).
3. `scripts/verificar_navegador.py` rodou, se mudaram dependências ou o
   download.
4. Testes novos para o que mudou; nenhum teste apagado sem motivo.
5. Documentação atualizada (tabela acima); referência dos módulos em dia.
6. Nenhum insumo do INEP, `.zip`, `.sav`, `.xlsx`, `.pdf` ou `.referencia/`
   no diff.
7. Nada no núcleo importa `streamlit`.

## Publicar uma versão

1. Em `main`, com tudo verde e a paridade rodada.
2. `CHANGELOG.md`: mova "Não publicado" para `[X.Y.Z] — data`.
3. `git tag vX.Y.Z` e, no servidor, siga "Atualização" em
   [instalacao_servidor.md](../instalacao_servidor.md)
   (`git pull`, `pip install -r requirements.txt`, reiniciar o serviço).

## Nunca versionar

Insumos do INEP, ZIPs, `.sav`, `.xlsx`, `.pdf`, `.csv`, saídas geradas e
`.referencia/` — o `.gitignore` cobre, mas confira o `git status` antes do
commit. O app também não grava nada no servidor.

## Issues

`.github/ISSUE_TEMPLATE/` tem três modelos: problema no processamento,
edição nova do Censo e melhoria. Peça sempre o **relatório de reconhecimento**
(`python -m censo_etl reconhecer pacote.zip`) e os avisos do processamento —
quase todo problema aparece neles.
