# Documentação para desenvolvedores

Para quem vai **manter o código** do ETL_2.0: entender como ele funciona e
mudar com segurança. Quem só **usa** o app começa pelo
[README do projeto](../../README.md) e por [nova_edicao.md](../nova_edicao.md).

Estes guias aparecem também dentro do app, em **Ajuda → Documentação para
desenvolvedores**, junto com as [decisões de domínio](../decisoes.md) (último
item do seletor). O texto é um só: os arquivos desta pasta e `docs/decisoes.md`.

## Por onde começar

| Se você… | Leia |
|---|---|
| acabou de chegar ao projeto | [Visão geral](01_visao_geral.md), depois [Ambiente](02_ambiente.md) |
| quer entender o que acontece ao clicar em Processar | [Percurso de um processamento](03_percurso_de_um_processamento.md) |
| precisa mudar alguma coisa | [Receitas de manutenção](04_receitas_de_manutencao.md) |
| vai escrever ou consertar testes | [Testes](05_testes.md) |
| quer evitar os erros que já custaram caro | [Armadilhas](06_armadilhas.md) |
| vai abrir um pull request ou publicar uma versão | [Fluxo de Git e GitHub](07_fluxo_git_e_github.md) |
| procura o que um módulo expõe | [Referência dos módulos](08_referencia_dos_modulos.md) (gerada do código) |

## O que estes guias não repetem

Eles complementam, sem copiar, a documentação que já existe em `docs/`:

- [arquitetura.md](../arquitetura.md) — camadas e diagramas;
- [especificacao.md](../especificacao.md) — o contrato: a regra de cada campo;
- [configuracao.md](../configuracao.md) — cada chave de `config/`;
- [operacao.md](../operacao.md) — comandos, paridade, medições;
- [decisoes.md](../decisoes.md) — por que as regras são como são (D1–D17);
- [historico.md](../historico.md) — cada mudança, com diagnóstico e números.

## Regras desta pasta

- Todo caminho e toda referência no formato arquivo-dois-pontos-função
  citados aqui existem: o teste
  `tests/test_documentacao.py` confere. Se você renomear uma função, ele
  aponta o guia que ficou errado.
- `08_referencia_dos_modulos.md` é gerado por `scripts/gerar_referencia.py`;
  não edite à mão.
- Escreva em português, direto, com exemplos reais; diga o porquê e remeta
  às decisões e ao histórico.
