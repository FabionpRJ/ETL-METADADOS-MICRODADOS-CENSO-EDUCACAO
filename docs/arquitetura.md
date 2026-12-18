# Arquitetura

Como o código está dividido, por onde os dados passam e o que cada módulo faz
— e o que ele **não** faz. Para o contrato de saída, ver
[especificacao.md](especificacao.md); para a configuração,
[configuracao.md](configuracao.md). Para **manter** o código (percurso
detalhado, receitas, testes, armadilhas):
[desenvolvimento/README.md](desenvolvimento/README.md).

## Camadas

```
app.py                 ponto de entrada (streamlit run app.py): só a navegação
interface/             Streamlit: desenha e coleta. Única camada que importa streamlit
  telas/               uma tela por arquivo (inicio, gerar, explorar, assistente, comparar, ajuda)
  paginas/             scripts de 3 linhas que o st.navigation executa e chamam a tela
  estado.py            sessão tipada: arquivos e escolhas fora dos widgets
  insumos.py           da sessão para o núcleo (entradas, ano, configuração, disco)
  componentes.py       reconhecimento, cobertura, janela de log, download
  tema.py, estilo.css  aparência (cores-base no .streamlit/config.toml)
censo_etl/             núcleo, sem streamlit (testável e usável pela CLI)
  configuracao/        carga e validação de config/*.toml; perfis; configuração ativa
  dominio/             modelos (Variavel, TabelaDicionario), registro de tabelas, edição e nomes de saída
  insumos/             identificação pelo nome, pacote zip/pasta, CSVs
  leitores/            dicionário .xlsx, identificação do material (material.py) e PDFs:
    pdf/               contrato.py + despacho.py; um módulo por material: ceb/, ces/; comum/
  enriquecimento/      casamento por similaridade, valores especiais, formato numérico
  saidas/              JSON do Metadata Editor, relatório, censo.html (+ template)
  analise/             reconhecimento, comparação de edições, assistente, revisão, qualidade
  sav/                 ferramentas standalone de .sav (fora do serviço)
  pipeline.py          orquestração: gerar_metadados(...) → ResultadoExecucao
  servico.py           lógica da interface que não depende do Streamlit
  cli.py               python -m censo_etl
config/                o conhecimento de domínio que muda entre edições (TOML)
  edicoes/<ano>.toml   perfis por edição
tests/                 pytest (inclui AppTest e paridade com o 1.0)
scripts/               paridade, medição, verificação no navegador
docs/                  esta documentação (a tela de Ajuda lê daqui)
```

**Regras da fronteira**

- `censo_etl/` nunca importa `streamlit` (`grep -r "import streamlit" censo_etl`
  tem de voltar vazio). Decisão testável vai para o núcleo ou para `servico.py`.
- A interface não decide regra de negócio: chama `censo_etl` e desenha.
- Os módulos do núcleo leem a **configuração ativa**
  (`censo_etl.configuracao.ativa()`), nunca constantes de módulo com valores
  de domínio — senão um perfil de edição não os alcançaria.

## Fluxo de dados do processamento

```mermaid
flowchart LR
    subgraph Entrada
        ZIP[ZIP do INEP<br/>ou arquivos separados]
        PERFIL[perfil de edição<br/>.toml opcional]
    end
    ZIP --> PACOTE[insumos.pacote<br/>classificar_nomes / extrair]
    PACOTE --> DIC[leitores.dicionario<br/>descobrir_abas / ler_aba]
    PACOTE --> MAT[leitores.material<br/>identificar_material]
    DIC -.-> MAT
    MAT --> DESP{leitores.pdf.despacho<br/>tratador_para}
    DESP -->|Censo Escolar| CAD[leitores.pdf.ceb<br/>Caderno + questionários numerados]
    DESP -->|Educação Superior| QST[leitores.pdf.ces<br/>formulários MÓDULO, sem Caderno]
    PERFIL --> CFG[configuracao.carregar<br/>padrão + edicoes/ano + perfil]
    CFG -. ativa .-> DIC
    CFG -. ativa .-> CAS
    DIC --> CAS[enriquecimento.casamento<br/>questão, seção, conceito]
    CAD --> CAS
    QST --> CAS
    DIC --> VE[enriquecimento.valores_especiais]
    CAS --> ME[saidas.metadata_editor<br/>35 campos por variável]
    VE --> ME
    ME --> JSON[(json/*_import_metadata_editor.json)]
    CAS --> REL[(relatorio_casamento.csv)]
    DIC --> HTML[(censo.html)]
    CAD --> HTML
    QST --> HTML
    JSON --> ZIPOUT[servico.empacotar]
    REL --> ZIPOUT
    HTML --> ZIPOUT
```

`pipeline.gerar_metadados` faz, nesta ordem: lê o dicionário inteiro e
recorta as tabelas pedidas; localiza os questionários de cada tabela; lê o
Caderno (com cache); casa os conceitos; grava o `censo.html` (que mostra o
conceito de cada variável); para cada tabela
do recorte, casa as questões, grava o JSON e junta as linhas do relatório; grava
o relatório. Avisos vão para o logger `censo_etl` e também voltam em
`ResultadoExecucao.avisos`; o progresso vai para o callback
`progresso(fração, mensagem)`.

O `ResultadoExecucao` guarda, por tabela, a `TabelaDicionario` lida, o
enriquecimento de cada variável e as pontuações dos casamentos. É o que permite
à interface explorar e **regerar em memória** depois de uma revisão
(`analise.revisao.regerar`) sem rodar o pipeline de novo.

### Módulos de PDF por material (D19)

O pipeline não importa leitor de PDF nenhum: pede o módulo do material a
`censo_etl/leitores/pdf/despacho.py:tratador_para` e só conhece o contrato
(`censo_etl/leitores/pdf/contrato.py`: `Questao`, `FontesCaderno`,
`TratadorMaterial`). Os dois módulos entregam as mesmas estruturas, então
`enriquecimento/`, `saidas/` e `interface/` não sabem qual rodou. O que muda
de um material para outro e o resto do ETL precisa saber vem do contrato
(`tem_caderno`: a falta do Caderno é lacuna ou não; `nome`: o nome do censo),
nunca de `if pesquisa == …`.

| | `ceb/` (Censo Escolar) | `ces/` (Educação Superior) |
|---|---|---|
| Caderno de Conceitos | seções, conceitos e quadros (do 1.0) | não existe (`tem_caderno` falso) |
| Questionários | numerados ("1 - Nome"); Turma pelo corpo de fonte | formulários "MÓDULO" pelo layout (marcador à esquerda = alternativa) |
| Validação | paridade byte a byte com o 1.0 | `tests/test_ces_questionarios.py` + relatório de casamento |

## Configuração ativa

```mermaid
flowchart TB
    P[config/*.toml<br/>padrão = ETL_1.0] --> M{mesclar}
    E[config/edicoes/ano.toml] --> M
    U[perfil enviado / --perfil] --> M
    M --> V[validar: chaves, tipos,<br/>fid único, limiares, regex]
    V --> C[Configuracao imutável]
    C -->|with usar cfg| A[ContextVar: configuração ativa]
    A --> N[módulos do núcleo<br/>chamam ativa]
```

A `ContextVar` é por thread: cada execução de script do Streamlit (uma por
sessão) enxerga a sua, e o que uma sessão usa não vaza para outra
(`tests/test_configuracao.py::test_ativa_e_por_contexto_e_por_thread`).

## Interface: estado e páginas

O Streamlit apaga o estado de um widget quando a página que o desenha sai de
cena. Por isso a sessão (`interface/estado.py`, um `Sessao` em
`st.session_state["etl"]`) guarda os **bytes** dos arquivos enviados e as
**escolhas**; os widgets são semeados a partir dela (`ligar`). Um arquivo
enviado vira um cartão com "Trocar"; o resultado do processamento, a revisão e
o perfil sobrevivem à troca de página.

Cálculos caros da tela (índice do zip, abas, reconhecimento, diagnóstico do
assistente) são memorizados por processo em `interface.insumos.memo`, pela
impressão digital (SHA-256) dos arquivos e da configuração — o mesmo pacote
não é relido a cada clique.

## Onde cada coisa é testada

| O quê | Teste |
|---|---|
| saída idêntica ao 1.0 | `tests/test_paridade.py` (`pytest -m lento`) |
| censo.html (títulos, modos, `meta`, sem rede, comparador) | `test_censo_html.py`, `test_educacao_superior.py` |
| identificação pelo nome e pelo conteúdo | `test_identificacao.py`, `test_reconhecimento.py` |
| leitura do dicionário | `test_dicionario.py` |
| campos do JSON | `test_metadata_editor.py`, `test_valores_especiais.py` |
| configuração e perfis | `test_configuracao.py` |
| edição nova resolvida por perfil | `test_edicao_sintetica.py` |
| comparação, revisão, qualidade, serviço | `test_analise.py`, `test_servico.py` |
| interface | `test_app.py` (AppTest); `scripts/verificar_navegador.py` (navegador real) |
| `.sav` | `test_sav.py` |
