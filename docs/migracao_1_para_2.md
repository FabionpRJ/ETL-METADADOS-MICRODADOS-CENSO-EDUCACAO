# Do ETL_1.0 para o ETL_2.0: onde cada coisa está

Para quem conhece o 1.0 (ou lê o [historico.md](historico.md), que cita os
módulos dele). Comportamento igual; o que mudou foi o lugar e, para as
constantes de domínio, o formato (TOML).

## Módulos

| ETL_1.0 | ETL_2.0 |
|---|---|
| `app.py` (459 linhas, página única) | `app.py` (navegação) + `interface/telas/*.py` + `interface/estado.py`, `insumos.py`, `componentes.py`, `tema.py` |
| `censo_etl/tabelas.py` (`TABELAS`, `POR_CHAVE`, `CHAVES`) | `config/tabelas.toml` + `censo_etl/dominio/tabelas.py` (`tabelas()`, `por_chave()`, `chaves()`) |
| `censo_etl/nomes.py` (`TOKENS_RUIDO`, `ASSINATURA_*`, `LIMIAR_*`, `TOKENS_CADERNO`) | `censo_etl/insumos/nomes.py` (funções `tokens_ruido()`, `assinaturas_tabela()`…) + `config/identificacao.toml` |
| `censo_etl/insumos.py` | `censo_etl/insumos/pacote.py` (reexportado por `censo_etl.insumos`) |
| `censo_etl/leitura_csv.py` (`DELIMITADORES`, `LIMIAR_COLUNAS`) | `censo_etl/insumos/leitura_csv.py` + `config/identificacao.toml` `[csv]` |
| `censo_etl/edicao.py` (`PREFIXO_EDICAO`) | `censo_etl/dominio/edicao.py` + `config/textos.toml` |
| `censo_etl/dicionario.py` (`Variavel`, `TabelaDicionario`, `_COLUNAS`, `_CODIGO_RE`, `TIPOS_CONHECIDOS`) | `censo_etl/dominio/modelos.py` (modelos) + `censo_etl/leitores/dicionario.py` (leitura) + `config/dicionario.toml` |
| `censo_etl/pdf/*.py` | `censo_etl/leitores/pdf/*.py` (sem mudança) |
| `censo_etl/casamento.py` (`LIMIAR_QUESTAO`, `LIMIAR_CONCEITO`) | `censo_etl/enriquecimento/casamento.py` + `config/casamento.toml` |
| `censo_etl/valores_especiais.py` (`MARCADORES_*`, `FRASE_POR_TIPO`) | `censo_etl/enriquecimento/valores_especiais.py` + `config/valores_especiais.toml` |
| `censo_etl/formato.py` (`DECIMAIS_POR_VARIAVEL`) | `censo_etl/enriquecimento/formato.py` + `config/formato.toml` |
| `censo_etl/metadata_editor.py` (`UNIVERSO_SEM_ANO`, `PREFIXOS_*`) | `censo_etl/saidas/metadata_editor.py` + `config/textos.toml`, `config/formato.toml` |
| `censo_etl/relatorio.py`, `censo_html.py`, `templates/` | `censo_etl/saidas/` |
| `censo_etl/reconhecimento.py` | `censo_etl/analise/reconhecimento.py` |
| `censo_etl/cache.py`, `pipeline.py`, `servico.py`, `cli.py`, `sav/` | mesmos nomes, mesmo lugar |
| — | `censo_etl/configuracao/` (carga, validação, perfis, configuração ativa) |
| — | `censo_etl/analise/assistente.py`, `comparacao_edicoes.py`, `revisao.py`, `qualidade.py` |

## API pública que mudou

| ETL_1.0 | ETL_2.0 | Por quê |
|---|---|---|
| constantes de módulo (`CHAVES`, `LIMIAR_NOME`, …) | funções que leem a configuração ativa | um perfil de edição precisa alcançá-las |
| `pipeline.gerar_metadados(..., incluir_questionarios)` | os mesmos argumentos + `configuracao=`, `progresso=`, `cancelar=` (opcionais) | perfis, barra de progresso, cancelamento |
| `ResultadoTabela` | os mesmos campos + `tabela`, `enriquecimento`, `pontos_questao`, `pontos_conceito`, `questionarios` | exploração e revisão em memória |
| `insumos.localizar_questionario(pasta, tabela)` | continua; novo `localizar_questionarios` (lista) | vários questionários por tabela |
| `mapear_conceitos_por_variavel(conceitos, variaveis)` | + argumento opcional `pontuacoes` | pontuação para a exploração |
| `gerar_censo_html(..., pesquisa)` (template do 1.0, textos trocados por `replace`) | `gerar_censo_html(..., *, pesquisa=, ano=, tem_caderno=, ligacoes=)`; template novo, textos de `[textos.censo_html]`, bloco `meta` | o guia das duas pesquisas (D20) |
| `servico.empacotar(resultado)` | continua; novos `artefatos`, `zip_de`, `aplicar_revisao`, `resumo_para_copiar`, `estimar_segundos` | downloads avulsos e revisão |
| `ler_dicionario(caminho)` | aceita também `bytes` | interface e assistente trabalham com uploads |
| CLI: `--tabelas` das ferramentas `.sav` só aceitava as seis | qualquer tabela; padrão = as que têm JSON | tabelas novas (F7+) |

## Testes

Os 195 testes do 1.0 foram portados com os imports ajustados (e passam). O
teste de paridade do 1.0 apontava para caminhos que não existiam
(`exemplo_input/microdados_censo_escolar_2025`, `OUTROS/referencia/`) e era
sempre pulado; o do 2.0 compara com a saída real do 1.0 em 5 pacotes.
