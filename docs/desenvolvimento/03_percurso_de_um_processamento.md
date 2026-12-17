# Percurso de um processamento

O caminho de um ZIP do INEP, do upload ao pacote baixado, com o arquivo e a
função de cada etapa. Abra os arquivos ao lado enquanto lê.

```mermaid
sequenceDiagram
    actor U as Usuário
    participant T as interface/telas/gerar.py
    participant S as interface/estado.py
    participant I as interface/insumos.py
    participant P as censo_etl/pipeline.py
    participant V as censo_etl/servico.py
    U->>T: envia o ZIP
    T->>S: ArquivoEnviado (bytes na sessão)
    T->>I: preparar → reconhecimento → diagnostico
    U->>T: Processar
    T->>I: materializar (pasta temporária)
    T->>P: gerar_metadados(configuracao=cfg, progresso=…)
    P-->>T: ResultadoExecucao
    T->>V: artefatos → zip_de
    T->>S: ResultadoApp (em memória)
    U->>T: Baixar metadados (ZIP)
```

## 1. Upload e sessão

`interface/telas/gerar.py:_arquivo_ou_upload` desenha o `st.file_uploader`. Ao
receber o arquivo, guarda os bytes em
`interface/estado.py:ArquivoEnviado` dentro da
`interface/estado.py:Sessao` e chama `st.rerun()`. Na execução seguinte o
uploader some e aparece o cartão do arquivo com "Trocar".

**Por que guardar os bytes?** O Streamlit apaga o estado de um widget quando a
página que o desenha não é exibida. Guardando os bytes na sessão, ir para
"Explorar resultado" e voltar não perde nada. As escolhas (checkboxes, tabelas)
seguem a mesma ideia com `interface/estado.py:ligar`, que semeia o widget a
partir da `Sessao` e guarda a resposta de volta.

## 2. Entradas, ano e configuração

- `interface/insumos.py:preparar` monta as `Entradas`: no modo ZIP, lê só o
  índice do zip (`censo_etl/insumos/pacote.py:inspecionar_zip`) e o dicionário
  de dentro dele (`ler_membro_zip`); zip ilegível vira `EntradaInvalida` com a
  mensagem que a tela mostra.
- `interface/insumos.py:identificacao_prevista` identifica o material (Censo
  Escolar ou Educação Superior) pelo conteúdo do dicionário e pelos nomes
  (`censo_etl/leitores/material.py:identificar_material`); a tela só mostra
  "Material identificado: …". No modo ZIP, `preparar` reclassifica o zip com o
  perfil do material, porque os questionários de cada censo têm nomes próprios.
- `interface/insumos.py:ano_previsto` aplica a cascata do ano só pelos nomes
  (`censo_etl/dominio/edicao.py:detectar_ano_em_cascata`).
- `interface/insumos.py:configuracao_da_sessao` chama
  `censo_etl/configuracao/carga.py:carregar` com o ano (perfil
  `config/edicoes/<ano>.toml`, se existir) e o perfil enviado.

Esses cálculos são memorizados em `interface/insumos.py:memo` pela impressão
digital (SHA-256) dos arquivos: um ZIP de 85 MB não é relido a cada clique.

## 3. Reconhecimento e pendências

- `censo_etl/analise/reconhecimento.py:reconhecer_zip` diz o que cada arquivo
  e cada aba virou, com pontuação e limiar (a coluna "Confiança").
- As abas viram tabelas em `censo_etl/leitores/dicionario.py:descobrir_abas`:
  conhecida (casa com `config/tabelas.toml`), por apelido, ou nova (F7+).
- `censo_etl/analise/assistente.py:diagnosticar` procura pendências típicas de
  edição nova; se houver, a tela aponta para o Assistente.

## 4. Processar

`interface/telas/gerar.py:_processar`:

1. `interface/insumos.py:materializar` grava os insumos numa pasta temporária
   (`extrair_insumos_zip` extrai só `.xlsx`/`.xls`/`.pdf`;
   `censo_etl/leitores/material.py:localizar_insumos_do_material` acha
   dicionário, Caderno e pasta de questionários **pelos nomes dos arquivos**,
   com o perfil do material, nunca pelo nome das pastas).
2. Recalcula o ano e a identificação do material com os arquivos reais.
3. Chama `censo_etl/pipeline.py:gerar_metadados` com `configuracao=cfg`,
   `identificacao=` e um callback `progresso` que move a barra.

## 5. Dentro do pipeline

`censo_etl/pipeline.py:gerar_metadados` identifica o material se ninguém o fez
(`pipeline.py:_identificar`), ativa a configuração dele (`with usar(cfg)`),
registra "Material identificado: …", coleta os avisos do log e chama `censo_etl/pipeline.py:_executar`, que faz:

| Ordem | Função | O que faz |
|---|---|---|
| 1 | `pipeline.py:_ler_e_recortar` | lê o dicionário **inteiro** (`leitores/dicionario.py:ler_dicionario`) e separa as tabelas pedidas |
| 2 | `despacho.py:tratador_para` | o módulo de PDF do material (`leitores/pdf/ceb` ou `leitores/pdf/ces`; D19) |
| 3 | `pipeline.py:_localizar_questionarios` | um ou mais PDFs por tabela (`insumos/pacote.py:localizar_questionarios`) |
| 4 | `pipeline.py:_ler_caderno` | duas leituras do Caderno pelo módulo, cada uma com cache (`cache.py:impressao_digital`); material sem Caderno passa por `pipeline.py:_sem_caderno` |
| 5 | `pipeline.py:_casar_conceitos` | `var_concept` de todas as tabelas (`casamento.py:mapear_conceitos_por_variavel`); vem antes do HTML porque o cartão de cada variável mostra o conceito |
| 6 | `pipeline.py:_censo_html` | grava o `censo.html` com tudo, sem recorte (`saidas/censo_html.py:gerar_censo_html`, com `ano`, `tem_caderno` e as ligações) |
| 7 | `pipeline.py:_processar_tabela` | por tabela do recorte: casa as questões (`pipeline.py:enriquecer`), grava o JSON (`metadata_editor.py:gravar_json`), monta as linhas do relatório e avisa o que faltou |
| 8 | `relatorio.py:gravar_relatorio` | o CSV de casamento |

Entre as etapas, `pipeline.py:_Etapas` chama `progresso` e confere `cancelar`.

### A configuração ativa

```mermaid
flowchart LR
    G[gerar_metadados] -->|with usar cfg| CV[(ContextVar)]
    CV --> A1[nomes.py: tokens_ruido]
    CV --> A2[dicionario.py: padroes_categoria]
    CV --> A3[casamento.py: limiar_conceito]
    CV --> A4[metadata_editor.py: textos]
```

Os módulos não recebem a configuração por parâmetro: chamam
`configuracao.ativa()` a cada uso. A `ContextVar` é por thread — cada sessão
do Streamlit enxerga a sua — e o `with usar(cfg)` restaura a anterior ao sair.
Fora de um `usar`, vale a padrão (`censo_etl/configuracao/__init__.py:padrao`).

### O casamento

`censo_etl/enriquecimento/casamento.py:melhor_questao` compara a descrição da
variável com cada questão por F1 de palavras específicas;
`pontuar_conceito` faz o mesmo contra títulos do Caderno. Abaixo do limiar
(`config/casamento.toml`), a variável fica sem o campo — nunca se força um
casamento duvidoso. O título que venceu e a pontuação ficam guardados (chaves
`_titulo_*`/`_pontos_*`) para a tela de exploração.

## 6. Montar o JSON

`censo_etl/saidas/metadata_editor.py:montar_variavel` monta os 35 campos na
ordem do Metadata Editor; `montar_payload` junta o `datafile`;
`serializar_json` produz os bytes exatos (`ensure_ascii=False`, `indent=2`). A
regra de cada campo está em [especificacao.md](../especificacao.md) §7.1.

## 7. Empacotar e mostrar

De volta à tela: `censo_etl/servico.py:artefatos` lê os arquivos da pasta
temporária para a memória (os caches ficam de fora), `zip_de` faz o ZIP, e o
resultado vira um `ResultadoApp` na sessão — junto com o `ResultadoExecucao`,
que guarda a tabela lida e o enriquecimento de cada variável. A pasta
temporária é apagada ao sair do `with`.

O download usa `on_click="ignore"`: baixar não reexecuta o script.

## 8. Depois: explorar e revisar

`interface/telas/explorar.py` lê o `ResultadoExecucao` em memória
(`censo_etl/analise/qualidade.py:linhas_variaveis`). Rejeitar um casamento e
aplicar chama `censo_etl/analise/revisao.py:regerar`, que remonta os JSONs e o
relatório **a partir do resultado original**, sem rodar o pipeline de novo.

## E na linha de comando?

`censo_etl/cli.py:_gerar` faz os passos 2, 4 e 5 sem sessão: detecta o ano,
carrega a configuração (`cli.py:_configuracao`, com `--perfil`) e chama
`gerar_metadados` gravando direto na pasta de saída.
