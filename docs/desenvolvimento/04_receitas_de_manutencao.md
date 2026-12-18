# Receitas de manutenção

Passo a passo para as mudanças que de fato acontecem. Cada receita foi
**executada de verdade** numa cópia descartável do repositório antes de ser
escrita; as "lições" são o que deu errado na primeira tentativa.

Formato: **quando usar · arquivos · passos · como testar · documentação ·
armadilhas**.

Regra geral: antes de mudar código, veja se a mudança cabe na configuração
([configuracao.md](../configuracao.md)). Se a mudança vale só para uma edição,
use um perfil (`config/edicoes/<ano>.toml`), não o padrão.

---

## 1. Acrescentar um marcador de valor especial

**Quando:** o INEP escreveu de um jeito novo o rótulo de um código que não é
categoria (o processamento avisa "código(s) com forma de sentinela seguem
valendo como CATEGORIA REAL").

**Arquivos:** `config/valores_especiais.toml` (padrão, todas as edições) ou um
perfil; `tests/test_valores_especiais.py`.

**Passos:**

1. Normalize o rótulo como o código faz: sem acento, minúsculas
   (`censo_etl/enriquecimento/valores_especiais.py:normalizar_rotulo`).
2. Escolha um trecho **específico** (D1): `valor corrigido pela critica`, não
   `corrigido`.
3. Acrescente em `marcadores_imputacao` ou `marcadores_nao_resposta`. Para uma
   edição só, num perfil:

   ```toml
   [acrescentar.valores_especiais]
   marcadores_imputacao = ["valor corrigido pela critica"]
   ```

4. Fixe o caso em `REAIS_2025` ou `OUTRAS_REDACOES` de
   `tests/test_valores_especiais.py`.

**Testar:** `pytest` inteiro, e `pytest -m lento` se mudou o **padrão** — um
marcador novo pode tirar de categoria um código que hoje é categoria, e a saída
muda.

**Lição:** ao executar esta receita, `tests/test_configuracao.py` falhou — ele
usa justamente "valor corrigido pela crítica" como exemplo de rótulo
*desconhecido* no padrão. Um marcador novo pode colidir com exemplos de teste;
ajuste o exemplo, não o marcador.

---

## 2. Registrar uma tabela conhecida ou um apelido

**Quando:** uma aba virou "tabela nova (F7)" mas é uma tabela que já existe com
outro nome; ou uma tabela nova de verdade deve ter `fid` fixo.

**Arquivos:** `config/tabelas.toml` ou perfil.

**Passos:**

1. Descubra as palavras que sobram do nome da aba:

   ```bash
   python -c "from censo_etl.insumos.nomes import tokens_arquivo; print(sorted(tokens_arquivo('Tabela_Estabelecimento_Ensino')))"
   # ['ensino', 'estabelecimento']
   ```

2. Apelido: acrescente essa lista em `apelidos` da tabela. Tabela nova: uma
   seção `[nova_chave]` com `fid`, `rotulo`, `base_saida`, `assinatura` (e, se
   houver, `questionarios` e `secoes_caderno`).
3. Prefira o **Assistente de nova edição**: ele calcula as palavras e gera o
   perfil (`censo_etl/analise/assistente.py:_tabelas_novas`).

**Testar:** `python -m censo_etl configuracao` mostra a mescla;
`identificar_tabela('Tabela_Estabelecimento_Ensino')` passa de `None` para
`escola`. Fixe em `CSVS` de `tests/test_identificacao.py`.

**Armadilha:** a **ordem** de `config/tabelas.toml` é a ordem canônica dos
JSONs; tabela nova vai no fim. Um `fid` repetido é recusado na carga.

---

## 3. Coluna do dicionário renomeada ou notação de categoria nova

**Quando:** o log avisa "coluna(s) sem cabeçalho reconhecível, lidas pela
posição" ou "categoria em formato não reconhecido".

**Arquivos:** `config/dicionario.toml` ou perfil.

**Passos:**

1. Normalize o texto do cabeçalho:
   `python -c "from censo_etl.texto import normalizar; print(normalizar('Valores possíveis'))"`
   → `valores possiveis`.
2. No perfil:

   ```toml
   [acrescentar.dicionario.colunas.categoria]
   igual = ["valores possiveis"]

   [acrescentar.dicionario]
   padroes_categoria = ['^\s*(-?\d+)\s*=\s*(\S.*)$']
   ```

**Testar:** com uma aba montada em memória (`openpyxl.Workbook`), chame
`censo_etl/leitores/dicionario.py:ler_aba` dentro de
`with configuracao.usar(configuracao.carregar(perfis=[...]))` e confira que os
alertas somem e `rotulos_valor` aparece (`{1: 'Sim', 0: 'Não'}`).

**Lição:** a expressão regular precisa estar em **string literal TOML (aspas
simples)**. Na primeira tentativa, montei o perfil numa string Python com
escapes duplicados e a expressão ficou procurando uma barra literal — nenhum
código foi lido. Em arquivo `.toml`, `'^\s*…'` funciona como está.

---

## 4. Mudar um limiar de casamento

**Quando:** casamentos demais (falsos positivos) ou de menos.

**Arquivos:** `config/casamento.toml` ou perfil.

**Passos:** mude `questao.limiar` ou `conceito.limiar`. Teste o efeito num
pacote real e compare o relatório de casamento antes/depois.

**Efeito no cache:** o mapa por seção do Caderno fica em cache
(`censo_etl/cache.py`). Quando as seções `tabelas` ou `casamento` não são as
padrão, a impressão delas entra na impressão digital do cache
(`censo_etl/pipeline.py:_impressao_casamento` devolve `''` no padrão e um hash
com o perfil), então um limiar novo nunca reaproveita um cache velho.

**Armadilha:** mudar o padrão muda a saída de todas as edições —
`pytest -m lento` vai falhar, e é uma decisão de conteúdo (registre em
`docs/decisoes.md`).

---

## 5. Mudar um campo do JSON do Metadata Editor

**Quando:** decidiu-se preencher, mudar ou esvaziar um dos 35 campos. **É
mudança de contrato.**

**Arquivos:** `docs/especificacao.md` (§7.1), `docs/decisoes.md`,
`censo_etl/saidas/metadata_editor.py`, `tests/test_metadata_editor.py`,
`docs/historico.md`, `CHANGELOG.md`.

**Passos:**

1. Escreva a regra nova na especificação e a decisão (Contexto / Decisão /
   Consequência) em `docs/decisoes.md`. Sem decisão registrada, não mude.
2. Mude `censo_etl/saidas/metadata_editor.py:montar_variavel` (texto fixo novo?
   vá para `config/textos.toml`).
3. **Escreva o teste** em `tests/test_metadata_editor.py`.
4. Rode a paridade. Ela **vai falhar**, e deve:

   ```text
   microdados_censo_escolar_2022/completo/ceb2022_microdados_cadastro_escolas_import_metadata_editor.json: $.variables[0].var_respunit: '' × 'Escola'
   ```

5. Confira que **só** o campo pretendido mudou (o comparador mostra o caminho
   exato de cada diferença).
6. Gere a referência nova a partir do código novo e troque, guardando a antiga:

   ```bash
   python scripts/rodar_cenarios.py . .referencia/saida_nova
   python tests/comparacao.py .referencia/saida .referencia/saida_nova   # só o esperado
   mv .referencia/saida .referencia/saida_antes_de_<mudanca> && mv .referencia/saida_nova .referencia/saida
   ```

7. Registre no histórico e no CHANGELOG ("Mudado: …").

**Lição:** ao executar com `var_respunit = "Escola"`, os 9 testes de
`test_metadata_editor.py` **passaram** — nenhum teste unitário fixa campos
vazios. Só a paridade pegou. Por isso o passo 3 é obrigatório.

---

## 6. O layout de um PDF mudou

**Quando:** o Caderno é achado mas rende zero conceitos, ou um questionário
rende zero questões ("nenhuma questão extraída").

**Arquivos:** o módulo do material. Censo Escolar em `censo_etl/leitores/pdf/ceb/` —
`questionarios.py`, `caderno_secoes.py`, `caderno_conceitos.py`,
`caderno_quadros.py`; Educação Superior em `censo_etl/leitores/pdf/ces/` —
`questionarios.py` (formulários "MÓDULO"). Mude só o módulo do material afetado:
nada de um censo entra no módulo do outro, e `comum/` só recebe o que for igual
nos dois.

**Passos:**

1. Extraia o pacote e rode o leitor isolado:

   ```bash
   python -c "
   from pathlib import Path
   from censo_etl.insumos import extrair_insumos_zip, localizar_insumos
   extrair_insumos_zip(Path('pacote.zip'), Path('/tmp/pacote'))
   print(localizar_insumos(Path('/tmp/pacote')))"
   python -c "
   from pathlib import Path
   from censo_etl.leitores.pdf.ceb.questionarios import extrair_questionario
   q = extrair_questionario(Path('/tmp/pacote/questionarios/ceb2025_quest_turma.pdf')); print(len(q), q[:3])"
   ```

   No pacote de 2025: Escola rende 59 questões numeradas; Turma, 16 rótulos
   pelo layout (`questionarios.py:extrair_por_layout`). Na Educação Superior,
   `censo_etl.leitores.pdf.ces.questionarios.extrair_questionario` rende 87
   (IES), 32 (Curso), 35 (Docente) e 42 (Aluno) rótulos.
2. Compare com o PDF: o leitor de questões espera `1 - Texto`; o do Caderno usa
   a **tipografia** (Gotham-Black/Bold/Medium/Book) e os cabeçalhos
   "QUESTIONÁRIO DE …".
3. Mude o leitor, mantendo o formato de saída do contrato
   (`censo_etl/leitores/pdf/contrato.py`). No Censo Escolar, `pytest -m lento`
   prova que nada mudou; na Educação Superior, o núcleo do leitor
   (`ces/questionarios.py:rotulos_de_palavras`) é testado com palavras
   sintéticas em `tests/test_ces_questionarios.py`.

**Testar:** crie um teste com o caso mínimo que falhava; rode
`pytest -m lento` — os PDFs de 2025 não podem mudar de resultado.

**Armadilha:** feche cada página do pdfplumber (`page.close()`): sem isso, o
pico de memória volta a ~800 MB ([historico.md](../historico.md) §8.14).

---

## 7. Acrescentar um subcomando à CLI

**Arquivos:** `censo_etl/cli.py`, um teste.

**Passos:**

1. Escreva a função `_meu_comando(args) -> int` (0 = sucesso). Se ela depende
   da edição, use `cli.py:_configuracao` para carregar padrão + perfis.
2. Registre em `censo_etl/cli.py:criar_parser` (`sub.add_parser`, argumentos,
   `set_defaults(executar=...)`); use `_argumento_perfil` se fizer sentido.
3. Documente em `docs/especificacao.md` §12 e no README.

**Testar:** chame `censo_etl.cli.main(["meu-comando", ...])` com
`contextlib.redirect_stdout` e confira a saída e o código de retorno.

**Exemplo executado:** um subcomando que lista as tabelas conhecidas
(`F1   escola          Escola` …) levou 15 linhas e um teste de 4.

**Armadilha:** erro de entrada é `EntradaInvalida`; só `cli.py:main` converte
em código de saída. Não use `sys.exit` no núcleo.

---

## 8. Acrescentar uma tela (ou uma aba) na interface

**Arquivos:** `interface/telas/<nome>.py`, `interface/paginas/<nome>.py`,
`app.py`, `tests/test_app.py`.

**Passos:**

1. `interface/telas/<nome>.py` com uma função `tela()` que começa com
   `tema.cabecalho(...)`.
2. `interface/paginas/<nome>.py` com três linhas: docstring, import da tela,
   `tela()` (copie de `interface/paginas/ajuda.py`).
3. Registre em `PAGINAS` de `app.py` (`st.Page(...)` no grupo certo).
4. Estado que precisa sobreviver à troca de página vai num campo novo de
   `interface/estado.py:Sessao`, ligado ao widget com `ligar`.
5. Lógica testável vai para um módulo sem Streamlit
   (ex.: `interface/documentacao.py`) ou para `censo_etl/servico.py`.
6. Rode `python scripts/gerar_referencia.py`.

**Testar:** `AppTest.from_file("app.py")`, `at.switch_page("interface/paginas/<nome>.py")`,
`not at.exception` (ver [Testes](05_testes.md)).

**Lição:** o teste da referência dos módulos falhou ao criar a tela — todo
módulo novo exige rodar o gerador.

---

## 9. Acrescentar uma pendência ao Assistente de nova edição

**Quando:** um tipo novo de estranhamento do pacote pode ser resolvido por
perfil, e você quer que o Assistente o ofereça.

**Arquivos:** `censo_etl/analise/assistente.py`, `tests/test_edicao_sintetica.py`.

**Passos:**

1. Uma função `_minha_deteccao(diag, ...)` que acrescenta
   `assistente.py:Pendencia` a `diag.pendencias`, com `id` estável
   (`"tipo:chave"`), as `assistente.py:Opcao` (cada uma com o **pedaço de
   perfil** que gera) e a sugestão — conservadora se for decisão de conteúdo
   (D13).
2. Chame-a em `censo_etl/analise/assistente.py:diagnosticar`.
3. Ícone e texto na tela: `_ICONE` em `interface/telas/assistente.py`.

**Testar:** monte um pacote em memória em `tests/test_edicao_sintetica.py`,
diagnostique, gere o perfil com a opção escolhida
(`assistente.py:gerar_perfil` já valida que ele carrega) e confira o efeito
com `configuracao.usar(...)`.

**Lição:** o primeiro exemplo que escolhi (aba `Tabela_Escola_Consolidada2`)
não gerava pendência nenhuma: "consolidada" já é ruído e "2" é número, então a
aba já era Escola. Antes de escrever a detecção, confira as palavras com
`insumos/nomes.py:tokens_arquivo`. Com `Tabela_Escola_Sintese_Anual`
(`['anual', 'escola', 'sintese']`, não identificada) a receita funcionou.

---

## 10. Atualizar dependências

**Quando:** correção de segurança, versão nova necessária, ou o Cloud mudou.

**Arquivos:** `requirements.txt`, `requirements-dev.txt`, `docs/decisoes.md`
(D16), `docs/historico.md`.

**Passos:**

1. Veja as versões: `pip index versions streamlit` (em 2026-11-26: Streamlit
   1.67.0, Starlette 1.10.0 disponíveis; o projeto fixa 1.58.0 e 1.7.0).
2. Num venv novo, suba **uma** coisa por vez. A Starlette só sobe junto com um
   Streamlit que trate o `GZipMiddleware` (≥ 1.66).
3. Rode `pytest`, `pytest -m lento` e **obrigatoriamente**
   `python scripts/verificar_navegador.py` — é o único teste que passa pela
   rota de download onde a Starlette 1.8 quebrou o 1.0.
4. Meça (`python scripts/medir.py`) e registre.
5. Pandas/pyarrow: confira os testes de `.sav` (`tests/test_sav.py`) e mantenha
   `future.infer_string = False` em `censo_etl/sav/__init__.py`.

**Execução desta receita:** feita até o passo 1 e a verificação com as versões
atuais (verde). A troca de versões não foi feita: é decisão de release.

---

## 11. Uma edição nova do Censo, do ponto de vista de quem programa

O roteiro de uso está em [nova_edicao.md](../nova_edicao.md). Do lado do código:

1. `python -m censo_etl comparar` entre os dicionários e
   `python -m censo_etl assistente pacote.zip --saida perfil.toml`. No pacote
   de 2024, o assistente lista 4 pendências (os questionários sem tabela).
2. Salve o perfil revisado como `config/edicoes/<ano>.toml`.
3. Se algo **não** se resolve por perfil (layout de PDF, regra de conteúdo),
   é código: receitas 5 e 6.
4. Acrescente o pacote a `_PACOTES` em `tests/test_dicionario.py` e, se quiser
   paridade dele, a `PACOTES_PADRAO` em `scripts/rodar_cenarios.py`.
5. Registre a edição em `docs/historico.md`.

---

## 12. Outro tipo de material (outra pesquisa do INEP), ou uma coluna nova que não pode se perder

**Quando:** chega o dicionário de outra pesquisa (como o do Censo da Educação
Superior, D18), ou o INEP acrescenta uma coluna que só alguns dicionários têm.

**Arquivos:** `config/pesquisas/<pesquisa>.toml`, `censo_etl/configuracao/modelo.py`
(`PESQUISAS`, `COLUNAS_OPCIONAIS`), `config/dicionario.toml`, `config/textos.toml`,
`censo_etl/leitores/pdf/despacho.py` e uma pasta nova em `censo_etl/leitores/pdf/`.

**Passos (pesquisa nova):**

1. Acrescente a constante e a tupla `PESQUISAS` em
   `censo_etl/configuracao/modelo.py`.
2. Crie `config/pesquisas/<pesquisa>.toml` com o registro de tabelas (a seção
   `[tabelas]` dele substitui a do padrão inteira; ver
   `censo_etl/configuracao/carga.py:aplicar_perfil_da_pesquisa`), o prefixo de
   saída, `saida_completa = true` se não houver saída antiga a reproduzir e
   `[textos.censo_html]` (título, subtítulo, fonte, unidade, nome curto e
   modos do guia; receita 13).
3. Dê um jeito de reconhecê-la: uma variável típica no conteúdo e um marcador
   no nome, em `config/textos.toml` (`variaveis_<pesquisa>` e
   `marcadores_<pesquisa>`, como `variaveis_educacao_superior` e
   `marcadores_educacao_superior`, com os dois campos na classe `Textos` de
   `censo_etl/configuracao/modelo.py`), lidos por
   `censo_etl/leitores/material.py:identificar_material` para cada pesquisa de
   `PESQUISAS`.
4. **O módulo de PDF.** Crie `censo_etl/leitores/pdf/<material>/__init__.py`
   com um `TRATADOR` que cumpra `censo_etl/leitores/pdf/contrato.py:TratadorMaterial`
   (`pesquisa`, `nome`, `tem_caderno` e as quatro extrações; sem Caderno,
   devolva vazio como `ces/`) e acrescente-o à tupla de `_TRATADORES` em
   `censo_etl/leitores/pdf/despacho.py`. É só isso: o pipeline, as saídas e a
   interface não mudam. `tests/test_despacho.py` falha enquanto alguma
   pesquisa de `PESQUISAS` estiver sem módulo.

**Passos (coluna opcional nova):** acrescente o nome a `COLUNAS_OPCIONAIS`,
a regra em `[dicionario.colunas_opcionais.<coluna>]`, o campo em
`censo_etl/dominio/modelos.py:Variavel` e o destino em
`censo_etl/saidas/metadata_editor.py:notas_da_variavel`. Uma coluna que nenhuma
regra conhece não se perde de qualquer forma: vai para
`notas_fora_das_colunas` e, na saída completa, para `var_notes`.

**Testar:** `tests/test_educacao_superior.py` monta uma aba no layout da
Educação Superior em memória e passa pelo pipeline; copie o padrão. Rode
`pytest -m lento`: a saída do Censo Escolar não pode mudar.

---

## 13. Mudar o texto ou o visual do `censo.html`

**Quando:** um título, a fonte citada ou a ordem dos botões do guia muda, ou
a página precisa de algo novo (D20).

**Arquivos:** `config/textos.toml` (`[censo_html]`) e o perfil da pesquisa em
`config/pesquisas/`, `censo_etl/saidas/censo_html.py`,
`censo_etl/saidas/templates/censo_template.html`, `tests/test_censo_html.py`.

**Passos (texto):** mude `[textos.censo_html]` em `config/textos.toml` (Censo
Escolar) ou no perfil da pesquisa. `{ano}` no título é a edição. Os botões
são `modos`, na ordem; os do Caderno (`conceitos`, `quadros`) somem sozinhos
quando o módulo de PDF não tem Caderno (`tem_caderno`). Nada de `if pesquisa
== …` nem de `replace` de frases no código.

**Passos (visual ou comportamento):**

1. O template recebe os textos pelos marcadores de
   `censo_etl/saidas/censo_html.py:MARCADORES_TEXTO`, já escapados, e os dados
   pelo `__APP_DATA__`. O que for por pesquisa ou por edição vem do bloco
   `meta` (`censo_etl/saidas/censo_html.py:montar_meta`), nunca de texto fixo
   no template.
2. **Não mude** as chaves `conceitos`, `quadros`, `questionarios` e
   `dicionario` do app-data nem o que vai dentro: é o que a paridade compara.
   Dado novo para a página vai em `meta`.
3. Nada de rede: sem fontes, scripts ou imagens externas
   (`tests/test_censo_html.py::test_pagina_nao_carrega_nada_da_rede`).
4. Gere as duas páginas e abra no navegador, em largura de desktop e de
   celular (abaixo de 820 px), nos temas claro e escuro.

**Testar:** `pytest tests/test_censo_html.py tests/test_educacao_superior.py`
e `pytest -m lento` (`tests/comparacao.py:comparar_app_data` só olha o
app-data sem `meta`; se ele acusar diferença, um dos quatro blocos mudou).

**Armadilha:** o `meta` tem a data de geração e muda a cada execução; para
comparar dois arquivos byte a byte, fixe `SOURCE_DATE_EPOCH`.

