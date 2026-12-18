# Decisões de domínio

Regras que parecem arbitrárias para quem só lê o código, mas foram decididas
em reunião ou medidas no insumo real. Não mude sem revisitar a decisão.

## D1. Códigos especiais são classificados pelo rótulo

**Contexto.** O dicionário lista 88888 ("valor extremo"), 9 ("Não informado")
e 99999999999999 ("Sem declaração") junto das categorias. Tratá-los como
categoria põe 88888 na média de "quantidade de televisões" (3,4 vira 4.317,0) e
pede frequência de 200 mil CNPJs.

**Decisão.** A classificação é pelo texto do rótulo, contra listas de
marcadores. A forma do número só audita: no mesmo dicionário, `8` é categoria
real ("Área onde se localizam povos e comunidades tradicionais") e `9` é "Não
informado".

**Consequência.** Redação nova do INEP gera aviso em vez de passar calada; o
ajuste é uma linha em `config/valores_especiais.toml` (ou uma escolha no
Assistente de nova edição, que gera o perfil) e um caso em
`tests/test_valores_especiais.py`.

## D2. Todo código especial vai para `var_invalrng` e `var_imputation`

**Decisão (reunião).** Tratar o valor especial como resultado do processamento
do INEP — todos são gravados pelo produtor no lugar da observação —, e não só o
de valor extremo. A distinção entre tratamento de consistência e ausência de
declaração fica na redação do texto e no relatório.

**Status.** A leitura do 88888 como imputação está **pendente de validação**
com as áreas responsáveis. Mudar a redação é editar as frases em
`config/valores_especiais.toml` (`[frases]`); mudar o destino (tirar um tipo de
`var_invalrng`) continua sendo código, em
`censo_etl/enriquecimento/valores_especiais.descrever_imputacao` e
`censo_etl/saidas/metadata_editor.montar_variavel`.

## D3. `var_notes` para quem analisa, `var_qstn_ivuinstr` para quem preenche

**Decisão (reunião).** `var_notes` recebe as notas do dicionário, os anos de
coleta e a descontinuidade. `var_qstn_ivuinstr` recebe as orientações de
preenchimento **e** os destaques "Importante!"/"Você sabia?" do Caderno, que
falam com o declarante do Educacenso.

**Consequência.** Em 2025, 40 blocos saíram de `var_notes`; `var_qstn_ivuinstr`
passou de 63 para 101 variáveis preenchidas.

## D4. Descontinuidade literal

**Decisão (reunião).** `"n"` na coluna do ano do dicionário na matriz "Coleta
por ano" = "Variável descontinuada no ano de {ano}." em `var_notes`.

**Consequência conhecida.** Vale também para as 9 variáveis de endereço da
Escola com `"n"` em todos os anos (nunca publicadas). A alternativa (exigir um
`"s"` anterior) foi **descartada**; a nota do dicionário, logo acima, já
explica a retirada por proteção de dados. Em 2025 são 85 variáveis (78 Escola,
3 Docente, 2 Matrícula, 2 Turma).

## D5. `var_universe` é a população e segue o ano do dicionário

**Decisão.** "Escola de Educação Básica declarada em {ano}", igual nas seis
tabelas: nesta publicação os microdados são agregados por escola. O ano é a
última coluna de "Coleta por ano" — o mesmo de D4 —, não o ano detectado pelo
nome dos arquivos. Os anos de coleta ficam em `var_notes`.

**Censo da Educação Superior.** Os dados são declarados por todas as
instituições de educação superior, públicas e privadas; o universo passa a ser
"Instituição de Educação Superior (IES), pública ou privada, declarada em {ano}" (sem ano: "Instituição de Educação Superior (IES), pública ou privada, declarada no Censo da Educação Superior"). A pesquisa é
reconhecida pelo nome do dicionário ou do zip do INEP — "educação superior" ou
"censup", em `textos.marcadores_educacao_superior` —; a CLI aceita
`--pesquisa educacao_superior` para forçar. Sem marcador, vale o Censo Escolar.

**Status.** O texto foi redigido de forma conservadora e merece revisão de quem
conhece o domínio.

## D6. `var_concept` guarda o título do conceito

**Decisão.** O título curto, em Title Case (o DDI trata `concept` como rótulo
de vocabulário); a definição fica em `var_txt`. Antes o mesmo parágrafo, de até
1.807 caracteres, ia nos dois campos.

## D7. O ano da saída é o ano do dicionário

**Decisão.** A edição do metadado é a edição do dicionário que o gerou. Os
demais insumos só decidem quando o dicionário não traz ano. Sem ano em nenhum,
a saída sai `ceb_…` com aviso — nunca um ano inventado.

## D8. O serviço só produz metadados

**Decisão.** Os microdados deixaram de ser insumo e os `.sav` de ser saída: o
produto é o JSON, e exigir centenas de MB de CSV acoplava o serviço ao insumo
mais caro sem que os metadados dependessem dele. Só o dicionário é
obrigatório.

**Custo aceito.** `case_count` sai 0 (só `popular-sav` o preenche) e o ano
perdeu a fonte mais confiável (`NU_ANO_CENSO`). As ferramentas de `.sav`
continuam disponíveis, fora do serviço.

## D9. Matrícula sem conceitos do Caderno é correto

**Contexto.** A tabela de matrícula casa com a seção "pessoa física" do
Caderno, mas nesta edição suas variáveis são contagens por escola ("Número de
Matrículas…"), sem conceito correspondente.

**Decisão.** Não forçar casamento; manter o aviso. Resolver de fato exige rever
o mapeamento tabela → seção para a natureza agregada da publicação — decisão de
conteúdo.

## D10. Sem peso amostral

O Censo é enumeração completa: `sum_stats_options` nunca marca `wgt`,
`mean_wgt` nem `stdev_wgt`.

## D11. O nome da tabela é o nome da aba do dicionário

**Contexto.** O registro (`tabelas.py` no 1.0; hoje `config/tabelas.toml`) dava nome fixo às seis tabelas, e a
aba `Cadastro_Escolas` de 2022 saía como "Escola" / `tabela_escola`, um nome
que a publicação não tem.

**Decisão.** Exibição e arquivos de saída usam o nome da aba ("Cadastro
Escolas", `cadastro_escolas`). O registro continua decidindo a identidade da
tabela (`fid`, questionário, Caderno), para a saída ser comparável entre anos.

**Custo aceito.** Os nomes de saída variam entre edições e não coincidem com
os CSVs do INEP (`Tabela_de_Escola` → `tabela_de_escola`, o CSV é
`tabela_escola`); o Metadata Editor amarra JSON e `.sav` por `file_name`,
que segue o mesmo nome.

---

# Decisões do ETL_2.0

Tomadas na construção do 2.0. Mesmo formato; o histórico está em
[historico.md](historico.md) §9.

## D12. O conhecimento de domínio é configuração, e o padrão é o 1.0

**Contexto.** A cada edição o INEP muda nomes, abas e tabelas; no 1.0 o
ajuste era editar `tabelas.py`, `nomes.py` ou `valores_especiais.py`.

**Decisão.** Tudo o que a tabela "Como estender" de
[identificacao.md](identificacao.md) mandava mudar em código está em
`config/*.toml`, lido com `tomllib` (biblioteca padrão) e validado na carga.
Perfis por edição ficam por cima: `config/edicoes/<ano>.toml` e o perfil
enviado na interface (ou `--perfil`). A configuração padrão reproduz o 1.0, e o
teste de paridade é a prova.

**Consequência.** Os módulos leem a configuração **ativa**, guardada numa
`ContextVar` (cada sessão do Streamlit enxerga a sua). As expressões que
exigem lógica (o padrão "- Não se aplica", a auditoria de notação nova, a
leitura tipográfica dos PDFs) ficaram em código.

## D13. O assistente sugere, mas não decide conteúdo

**Decisão.** Cada pendência do Assistente de nova edição tem uma sugestão. Ela
é **conservadora** quando a escolha é de conteúdo (ligar um questionário a
outra tabela, chamar um código de imputação, dizer que uma aba é apelido de
outra): a sugestão é não mudar nada. É **prática** quando a escolha é só de
formato (aceitar um cabeçalho renomeado, uma notação de categoria nova, um
sinônimo de tipo).

## D14. O `censo.html` continua com o template do 1.0

> **Substituída por D20** (abaixo; 2026-12, com autorização do dono do projeto). Mantida aqui como registro.

**Contexto.** O prompt do 2.0 permitia modernizar o template, desde que o
bloco de dados ficasse idêntico.

**Decisão.** Não modernizar nesta versão: o arquivo publicado continua byte a
byte o do 1.0, a paridade é total (não só do bloco de dados) e o risco de
regressão visual numa página que circula fora do app é zero. A interface nova
mostra a página como prévia. Fica em "Ideias futuras" no README.

## D15. Revisão manual só remove

**Decisão.** Rejeitar um casamento remove o campo; não há edição livre nem
escolha de "outro conceito". O que sai do ETL continua vindo das fontes
oficiais, e a revisão fica registrada na coluna `revisao` do relatório.
Sem revisão, os artefatos são os do processamento (paridade).

## D16. Dependências do 1.0 mantidas

**Decisão.** Mesmas versões fixadas do 1.0 (Streamlit 1.58.0 com
`starlette==1.7.0`, pandas 3.0.3, pyarrow 24.0.0). Nenhuma dependência nova em
produção: `tomllib` e `contextvars` são da biblioteca padrão. Subir o
Streamlit (≥ 1.66 trata a Starlette 1.8) exige rodar
`scripts/verificar_navegador.py`, que testa o download real.

**Consequência.** O Selenium do `verificar_navegador.py` não está em
`requirements-dev.txt`: é verificação manual de release.

## D17. Entrada continua sendo `streamlit run app.py`

**Contexto.** O prompt sugeria `app/principal.py`.

**Decisão.** Manter `app.py` na raiz (o comando do servidor systemd e do
Community Cloud não muda) e chamar o pacote da interface de `interface/`: um
pacote `app/` ao lado de um módulo `app.py` faria `import app` ambíguo.

## D18. Dois dicionários: perfil de pesquisa e saída completa

**Contexto.** O dicionário do Censo da Educação Superior tem outra estrutura:
abas próprias (IES, Local de Oferta, Biblioteca, Laboratório, Curso, Docente,
Aluno), a coluna **"Observação"** entre "Categoria" e "Coleta por ano", tipos
`Date` e `num`, categorias `1. Rótulo` com `(.) Não aplicável` e uma legenda
de cores com "Tratamento de Privacidade". Lido como Censo Escolar, a aba
`Tabela_de_Docente` herdava o Docente **F3** (questionário Profissional
Escolar), as outras viravam tabelas novas F7–F12, a saída saía `ceb…`, a
Observação era descartada e os tipos geravam alerta. E, nos **dois**
dicionários, o 1.0 deixava de fora dos metadados: as notas "Não aplicável" da
Categoria (só iam ao `censo.html`), as cores da legenda (variável nova,
alteração, descontinuidade), as lacunas nos anos de coleta ("2009–2025"
escondia anos com "n"), as marcações da matriz que não são `s`/`n` (o `-` de
2007 na Escola), o rodapé da aba ("Notas: 1) Tamanho do campo…"), títulos além
do primeiro e textos em células fora das colunas (as notas da coluna O do
Gestor). A comparação completa dos dois dicionários está em
[diferencas_dicionarios.md](diferencas_dicionarios.md).

**Decisão.**

1. **A pesquisa é entrada de primeira classe.** Vem do nome do dicionário ou do
   zip (`textos.marcadores_educacao_superior`), senão do conteúdo do
   dicionário (`textos.variaveis_educacao_superior`: `CO_IES`), senão de
   `--pesquisa`. A Educação Superior aplica `config/pesquisas/educacao_superior.toml`
   logo depois do padrão: a seção `[tabelas]` dele **substitui** o registro
   (sete tabelas, F1–F7 na ordem das abas, sem questionário nem seção do
   Caderno), o prefixo de saída passa a `ces` e a saída completa fica ligada.
2. **Saída completa** (`dicionario.saida_completa`): `var_notes` recebe também
   as notas da Categoria, os textos fora das colunas, os destaques da legenda
   ("Destaque no dicionário: Variável nova."), os anos exatos de coleta e as
   outras marcações da matriz; `datafile.notes`, os títulos extras, a legenda
   e o rodapé da aba; o `censo.html`, o mesmo nas notas de cada variável e a
   chave `notas` de cada tabela. Na Educação Superior, sempre. No Censo
   Escolar, é **opcional e desligada por padrão**, para a saída continuar
   idêntica à do 1.0 (D12): liga por perfil, `--completo` ou a caixa "Saída
   completa do dicionário" da interface.
3. **A Observação vai sempre para `var_notes`**, depois das notas do
   dicionário: só o dicionário da Educação Superior a tem, então a saída do
   Censo Escolar não muda.

**Custo aceito.** ~~O template do `censo.html` (D14) continua o do 1.0; na
Educação Superior os textos fixos que nomeiam o Censo Escolar são trocados
na gravação, e as notas da tabela vão no bloco de dados sem lugar próprio na
página.~~ Revisto por D20: os títulos e textos de cada pesquisa vêm da
configuração (`[textos.censo_html]`) e as notas da tabela têm um quadro no
topo da tabela na página. As duas linhas repetidas da Biblioteca (o INEP publica
`IN_MOBILIARIO_ADAPTADO` e `IN_ACERVO_FORMATO_ESPECIAL` duas vezes) seguem
para o JSON como estão, com o alerta de nome repetido.

**Status.** O prefixo `ces` e a redação das frases novas (`config/textos.toml`)
merecem revisão de quem conhece o domínio.

---

## D19. Um módulo de PDF por tipo de material, escolhido pela identificação

**Contexto.** O tratamento do Caderno de Conceitos e dos questionários foi
escrito para o Censo Escolar e é validado byte a byte contra o 1.0 (D12). O
Censo da Educação Superior não publica Caderno e seus questionários (Anexo II,
"MÓDULO IES/CURSO/DOCENTE/ALUNO") são formulários sem numeração, em duas
colunas, que o leitor do Censo Escolar não lê (0 a 5 "questões" por PDF).
Ajeitar o leitor do Censo Escolar para os dois o encheria de exceções e
arriscaria a paridade. A proposta da coordenação: identificar o material e
encaminhar, sem perguntar ao usuário, para o módulo adequado.

**Decisão.**

1. **Identificação** (`censo_etl/leitores/material.py:identificar_material`),
   do sinal mais forte para o mais fraco: a pesquisa **forçada**
   (`--pesquisa`); o **conteúdo do dicionário** (`textos.variaveis_escolar`:
   `CO_ENTIDADE`; `textos.variaveis_educacao_superior`: `CO_IES`), que decide
   quando só um lado aparece; os **nomes** do dicionário, do zip e dos PDFs
   (`textos.marcadores_escolar`, `textos.marcadores_educacao_superior`); e,
   sem nenhum sinal, Censo Escolar **com aviso**. Conteúdo e nome em
   desacordo: vale o conteúdo, com aviso. Isto revê a ordem do item 1 de D18,
   em que o nome vinha antes do conteúdo.
2. **Despacho** (`censo_etl/leitores/pdf/despacho.py:tratador_para`): cada
   pesquisa tem um módulo (`leitores/pdf/ceb/`, `leitores/pdf/ces/`) que cumpre
   o contrato `leitores/pdf/contrato.py` (`Questao`, `FontesCaderno`,
   `TratadorMaterial`). O resto do ETL só conhece o contrato. O que é igual
   nos dois fica em `leitores/pdf/comum/`; nada de um censo entra no módulo
   do outro.
3. **Censo Escolar:** os leitores de sempre, só movidos. Saída idêntica.
4. **Educação Superior:** sem Caderno (`tem_caderno` falso; a falta dele não é
   lacuna nem alerta). Os formulários são lidos pelo layout: alternativa é o
   trecho com marcador (círculo) logo à esquerda; o resto, menos cabeçalhos,
   títulos e texto sobreposto, é rótulo de campo, com `numero` vazio. O
   formulário de IES serve também Local de Oferta, Biblioteca e Laboratório.
5. **Transparência:** a interface e a CLI mostram "Material identificado: …";
   nenhuma pede que se escolha o módulo.

**Custo aceito.** Na Educação Superior, `var_qstn_qstnlit` passa a vir dos
formulários (272 de 806 variáveis no pacote de 2025), pelo mesmo casamento e
limiar do Censo Escolar: 144 desses casamentos ficam na faixa 0,50–0,59, onde
há acertos ("Cor/Raça do Aluno") e erros ("Número do endereço" →
"Endereço do Local de Oferta"). O relatório de casamento mostra todos.
A heurística de layout foi calibrada nos formulários de 2025.

**Status.** A ordem nova da identificação (item 1) e o limiar de casamento da
Educação Superior merecem revisão do dono do projeto (tabela abaixo).

---

## D20. `censo.html` modernizado; paridade só no bloco app-data

**Contexto.** D14 manteve o template do 1.0 byte a byte. Com duas pesquisas,
isso obrigava a trocar frases do Censo Escolar por `replace` na gravação
(`_TEXTOS_EDUCACAO_SUPERIOR`), deixava o ano "2025" fixo no título (errado em
qualquer outra edição), carregava fontes do Google (rede, proibida em
operação) e não dava lugar às notas de tabela da saída completa (D18). O dono
do projeto autorizou revogar D14.

**Decisão.**

1. **Template novo** (`censo_etl/saidas/templates/censo_template.html`), com a
   mesma paleta (tinta e dourado) e tipografia (serifada nos títulos, mono nos
   códigos), sem fontes externas, sem logotipo nem marca do INEP ou do
   governo, e com o aviso de que o guia é derivado dos documentos oficiais,
   não publicado pelo INEP.
2. **Paridade só no bloco app-data.** O objeto JSON de
   `<script id="app-data">` (chaves `conceitos`, `quadros`, `questionarios`,
   `dicionario`, o que vai dentro e a ordem das chaves) continua idêntico ao
   do 1.0 com a configuração padrão do Censo Escolar. O HTML em volta não é
   mais comparado.
3. **Chave nova `meta`** no app-data (pesquisa, nome curto, ano, títulos,
   data de geração, versão do ETL e contagens), que o comparador ignora de
   propósito (`tests/comparacao.py`): ela muda a cada execução.
4. **Textos por pesquisa são configuração**: `[textos.censo_html]` em
   `config/textos.toml` (Censo Escolar) e no perfil da pesquisa. O `{ano}` do
   título é o da edição. Os modos sem Caderno somem pelo `tem_caderno` do
   contrato, não pelo nome da pesquisa.

**Custo aceito.** O `censo.html` do 2.0 não é mais byte a byte o do 1.0; quem
comparava o arquivo inteiro passa a comparar o app-data sem `meta`. A página
nova é maior (mais JavaScript e CSS), sem dependência de rede.

---

# Decisões pendentes do dono do projeto

O 2.0 deixou cada uma configurável, sem decidir:

| Tema | Onde se resolve | Estado atual |
|---|---|---|
| 88888 como imputação (D2) | `config/valores_especiais.toml` (frases) e código (destino) | como no 1.0 |
| Redação de `var_universe` (D5) | `config/textos.toml` | como no 1.0 |
| Matrícula sem seções do Caderno (D9) | `secoes_caderno` em `config/tabelas.toml` | como no 1.0 |
| Questionários de Aluno, Profissional, Gestor e Turma na tabela larga de 2022–2024 (§8.15 do histórico) | `questionarios` de `escola` num perfil `config/edicoes/<ano>.toml`; o Assistente oferece a opção | não ligados |
| Logotipo na interface | `logo` em `config/interface.toml`, com arquivo fornecido e autorizado | sem logo |
| Atualizar o Streamlit | `requirements.txt` + `scripts/verificar_navegador.py` | 1.58 |
| Prefixo de saída da Educação Superior (D18) | `textos.prefixo_edicao` em `config/pesquisas/educacao_superior.toml` | `ces` |
| Saída completa por padrão também no Censo Escolar (D18) | `dicionario.saida_completa` em `config/dicionario.toml` (quebra a paridade com o 1.0) | desligada |
| Conteúdo do dicionário antes do nome na identificação do material (D19) | `censo_etl/leitores/material.py:identificar_material` | conteúdo primeiro |
| Limiar de casamento das questões na Educação Superior (D19) | `[casamento]` em `config/pesquisas/educacao_superior.toml` | o do Censo Escolar |
