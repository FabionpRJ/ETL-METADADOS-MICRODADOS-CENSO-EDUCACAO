# Armadilhas

Cada uma já custou caro. Sintoma, causa, onde está a história e como evitar.

## 1. Bytes não são caracteres no SPSS

- **Sintoma:** o Metadata Editor recusa o `.sav` com "Unable to convert string
  to the requested encoding (invalid byte sequence)".
- **Causa:** o formato SPSS mede larguras e rótulos em **bytes UTF-8**; o
  dicionário do INEP mede em **caracteres**. "2115 ET 4ª" tem 10 caracteres e
  11 bytes; rótulo truncado pelo readstat no byte exato parte um caractere.
- **História:** [historico.md](../historico.md) §8.3 e §8.4.
- **Evite:** use `censo_etl/sav/gravacao.py:truncar` e
  `censo_etl/sav/gravacao.py:construir_meta_sav` (que declara
  `A{max(tamanho, bytes reais)}`). Nunca troque por `len(texto)`.

## 2. Starlette 1.8 quebra o download

- **Sintoma:** "site not available" ao baixar o ZIP; no log do servidor,
  `Expected ASGI message 'http.response.start'`.
- **Causa:** o Streamlit 1.58 aceita qualquer Starlette ≥ 0.40, e a 1.8 mudou
  o `GZipMiddleware`.
- **História:** §8.14.
- **Evite:** `starlette==1.7.0` fixa em `requirements.txt`; ao subir
  Streamlit/Starlette, rode `scripts/verificar_navegador.py` (o AppTest não
  pega).

## 3. pyarrow e o pandas 3

- **Sintoma:** segfault em `libarrow.so` ao gravar `.sav`.
- **Causa:** strings apoiadas em pyarrow, padrão do pandas 3.
- **Evite:** não remova `pd.set_option("future.infer_string", False)` de
  `censo_etl/sav/__init__.py`; mantenha `pyarrow==24.0.0`.

## 4. Configuração congelada em constante

- **Sintoma:** um perfil de edição não faz efeito numa parte do código.
- **Causa:** um valor de domínio guardado em constante de módulo ou em
  `functools.cache` que dependa da configuração. O ETL_1.0 era assim; o 2.0 lê
  `censo_etl/configuracao/__init__.py:ativa` a cada uso.
- **Evite:** leia `ativa()` dentro da função. Cache só do que não depende da
  configuração (`censo_etl/texto.py:normalizar` é cacheada e pode ser, porque
  não lê `config/`).

## 5. Código fora de `gerar_metadados` vê a configuração padrão

- **Sintoma:** num script ou teste, um perfil carregado "não vale".
- **Causa:** a configuração ativa vive numa `ContextVar`; fora de
  `with configuracao.usar(cfg)` vale a padrão — e cada thread começa sem nada.
- **Evite:** envolva o código em `usar(cfg)`; para o pipeline, passe
  `configuracao=cfg`.

## 6. Widget perde o estado ao trocar de página

- **Sintoma:** voltar a "Gerar metadados" e encontrar o upload vazio ou a opção
  desmarcada.
- **Causa:** o Streamlit apaga o estado de widgets não desenhados.
- **Evite:** guarde em `interface/estado.py:Sessao` e use
  `interface/estado.py:ligar`; arquivos em `ArquivoEnviado`.

## 7. Recarregar a página abre outra sessão

- **Sintoma:** depois de clicar num link, tudo o que foi enviado sumiu.
- **Causa:** um link que recarrega o app (F5, `href` para o próprio app,
  `?parametro=`) cria uma sessão nova.
- **Evite:** dentro do app, navegue com `st.page_link`/`st.switch_page` ou
  mude o estado da sessão. Os links entre guias na aba "Documentação para
  desenvolvedores" foram feitos assim (`interface/documentacao.py`).

## 8. Links e diagramas dos documentos dentro do app

- **Sintoma:** links quebrados ou código Mermaid cru na aba Ajuda.
- **Causa:** o Streamlit não resolve links relativos entre arquivos `.md` nem
  renderiza Mermaid, e o app não pode buscar `mermaid.js` na internet.
- **Evite:** use `interface/documentacao.py`, que transforma os links e põe
  os diagramas num bloco recolhível; no GitHub tudo renderiza normalmente.

## 9. Mudar a saída sem perceber

- **Sintoma:** a paridade falha numa mudança "só de refatoração".
- **Causa:** ordem de chaves no JSON, ordem de iteração, soma de pontos
  flutuantes em outra ordem, texto de aviso.
- **Evite:** `pytest -m lento` ao mexer no núcleo; leia o caminho da diferença
  que o comparador mostra.

## 10. Exemplo de teste que vira caso real

- **Sintoma:** um teste de configuração falha depois de mudar o padrão.
- **Causa:** testes de perfil usam textos "desconhecidos pelo padrão" como
  exemplo (ex.: "valor corrigido pela crítica"). Se o padrão passa a
  conhecê-los, o exemplo deixa de ilustrar o que devia.
- **Evite:** troque o exemplo do teste por outro texto desconhecido.
