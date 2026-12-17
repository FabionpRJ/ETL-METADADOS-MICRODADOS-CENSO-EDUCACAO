# ETL_2.0 — metadados do Censo Escolar e do Censo da Educação Superior para o World Bank Metadata Editor

Transforma os insumos oficiais do INEP nos metadados consumidos pelo
**World Bank Metadata Editor**. Segunda geração do ETL: **mesma saída do
ETL_1.0, byte a byte**, com interface nova, ajuste a edições futuras sem
mexer no código e revisão dos resultados antes de publicar.

```
dicionário .xlsx  (obrigatório) ─┐
Caderno de Conceitos .pdf (opc.) ├─► ETL ─► json/ceb2025_microdados_tabela_<t>_import_metadata_editor.json
questionários .pdf (opcionais)  ─┤          ceb2025_censo.html          (guia dos microdados)
perfil de edição .toml (opc.)   ─┘          ceb2025_relatorio_casamento.csv  (auditoria)
```

- **Só o dicionário de variáveis é obrigatório.** Caderno e questionários
  preenchem `var_concept`, `var_txt` e `var_qstn_qstnlit`; sem eles, esses
  campos ficam vazios.
- **Os microdados não são lidos.** Do ZIP oficial só saem o dicionário e os
  PDFs; por isso `case_count` sai 0.
- A saída segue a convenção do INEP (`ceb2025_…`), qualquer que seja o formato
  do insumo. O ano vem do nome do dicionário; sem ano, sai `ceb_…` com aviso.
- **Revise antes de publicar**: boa parte dos metadados semânticos vem de
  casamento por similaridade. A tela **Explorar resultado** foi feita para isso.
- **Censo da Educação Superior também.** O dicionário da Educação Superior é
  reconhecido pelo nome ou pelo conteúdo e sai com as próprias tabelas (F1–F7,
  prefixo `ces`) e **tudo** o que ele traz, inclusive a coluna "Observação".
  No Censo Escolar, a mesma **saída completa** é opcional (`--completo`), para
  a saída padrão continuar a do 1.0. Ver [docs/decisoes.md](docs/decisoes.md) D18.
- **Cada censo com o seu módulo de PDF, sem perguntar.** O ETL identifica o
  material (pelo conteúdo do dicionário e, se ele não disser, pelos nomes) e
  manda os PDFs para o módulo certo; a tela mostra "Material identificado: …".
  O Censo Escolar usa o Caderno de Conceitos e os questionários numerados, como
  sempre; a Educação Superior não tem Caderno, e os formulários "MÓDULO" do
  Anexo II são lidos pelo layout. Se a identificação falhar, há aviso e o
  material é tratado como Censo Escolar (`--pesquisa` força na CLI). Ver D19.

  ```
  identificação ─► despacho ─┬─► módulo do Censo Escolar ──────────┐
                             └─► módulo da Educação Superior ──────┴─► mesma saída: JSON, censo.html, relatório
  ```

## O que há de novo em relação ao 1.0

- **Interface em páginas**, com tema claro/escuro: Início, Gerar metadados (5
  etapas visíveis), Explorar resultado, Assistente de nova edição, Comparar
  edições e Ajuda. Trocar de página não perde arquivos nem resultado.
- **Edições futuras sem programar.** O que mudava em código a cada ano
  (tabelas, apelidos, palavras, marcadores, sinônimos de cabeçalho, limiares,
  textos) está em `config/*.toml`. Um **perfil de edição** muda só o que
  precisa; o **Assistente de nova edição** gera o perfil a partir das suas
  escolhas, e **Comparar edições** mostra o que mudou entre dois dicionários.
- **Exploração e revisão.** Qualidade por tabela, filtros por variável,
  origem e pontuação de cada campo, rejeição de casamentos duvidosos com o
  pacote regerado na hora, prévia do `censo.html`.
- Downloads avulsos, resumo para copiar, estimativa de tempo, confiança de
  cada reconhecimento, vários questionários por tabela, ferramentas `.sav`
  para qualquer tabela.

## Instalação

Python 3.13. As versões em `requirements.txt` são as do 1.0, fixadas,
inclusive algumas dependências indiretas. A Starlette fica na 1.7.0 porque a
1.8.0 quebra o download no Streamlit 1.58 (ver [docs/historico.md](docs/historico.md),
§8.14). Só suba a Starlette junto com um Streamlit que trate a mudança, e
rode `scripts/verificar_navegador.py` antes de publicar.

```bash
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt          # requirements-dev.txt para testes
```

## Uso

```bash
streamlit run app.py
```

Pela linha de comando (mesmos argumentos do 1.0, e comandos novos):

```bash
python -m censo_etl reconhecer pacote.zip   # o que o pacote traz e o que fica de fora
python -m censo_etl gerar dicionario.xlsx pasta_saida pasta_questionarios caderno.pdf [--perfil x.toml]
python -m censo_etl comparar dic_2025.xlsx dic_2026.xlsx --csv diferencas.csv
python -m censo_etl assistente pacote_2026.zip --saida perfil_2026.toml
python -m censo_etl configuracao --ano 2026  # configuração efetiva
python -m censo_etl criar-sav-vazio pasta_json            # .sav vazios (fora do serviço)
python -m censo_etl popular-sav pasta_csv pasta_json      # .sav com dados; regrava case_count
```

**Chegou uma edição nova?** Siga [docs/nova_edicao.md](docs/nova_edicao.md).

## Testes

```bash
pytest            # ~10 s: unitários, configuração, assistente, interface (AppTest)
pytest -m lento   # paridade com o ETL_1.0 em 5 pacotes × 8 cenários (precisa dos insumos)
ruff check .
```

Os pacotes reais ficam fora do repositório (por padrão, em
`../ETL_1.0/exemplo_input/`; outra pasta com `CENSO_ETL_INSUMOS`). Detalhes,
referência de paridade e verificação no navegador em
[docs/operacao.md](docs/operacao.md).

## Instalação no servidor

Roteiro para servidor Linux com systemd. Os caminhos (`/opt/censo-etl`), o
usuário (`censo`) e a porta (`8501`) são sugestões; ajuste ao padrão da casa.

### Dimensionamento

Medido no ETL_1.0 com o pacote completo do INEP de 2025 (ZIP de 85 MB, as
seis tabelas, com Caderno, questionários e `censo.html`), que é o caso mais
pesado da interface, num Intel Core i5-1135G7. O 2.0 foi medido lado a lado
com o 1.0 e não ficou mais lento nem mais pesado ([docs/operacao.md](docs/operacao.md),
"Medições": servidor com 391 MB de pico no 2.0 contra 380 MB no 1.0, medidos
do mesmo jeito). A diferença que importa é a **sessão guardar os arquivos
enviados** (um ZIP de 85 MB ocupa 85 MB por sessão ativa). Tabela do 1.0:

| Medida | Valor |
|---|---|
| Tempo de um processamento | ~36 s |
| CPU | 1 núcleo (o código não paraleliza) |
| Pico de RAM do processo durante um processamento | ~290 MB |
| RAM do Streamlit ocioso | ~60 MB |
| Disco temporário por processamento | ~30 MB extraídos + o upload |
| Ambiente Python instalado (`venv`) | ~0,5 GB |

O Streamlit atende todos os usuários num único processo. Processamentos
simultâneos somam memória (~230 MB cada) e disputam praticamente um núcleo,
porque a leitura dos PDFs é Python puro (GIL). Mais núcleos não aceleram um
processamento nem paralelizam vários.

| Recurso | Mínimo | Recomendado (2–3 usos simultâneos) |
|---|---|---|
| vCPU | 1 | 2 |
| RAM | 1 GB | 2 GB |
| Disco | 5 GB | 10 GB |
| GPU | não usa | não usa |

- O disco cobre o sistema, o `venv`, o código e o `/tmp`. Nada é gravado de
  forma permanente: cada processamento usa uma pasta temporária, apagada ao
  final.
- Não há banco de dados nem serviço externo. Só a instalação (`pip`, `git`)
  precisa de internet; em operação, o app não faz chamadas para fora.

### 1. Pré-requisitos

- **Arquitetura: x86_64 (Intel/AMD) ou ARM64 (aarch64).** Não é preciso ARM;
  todas as dependências fixadas em `requirements.txt` têm pacotes binários
  prontos para as duas arquiteturas, e nada é compilado na instalação. Outras
  arquiteturas (32 bits, ppc64le, s390x) não foram verificadas.
- **Linux com glibc 2.28 ou mais nova** (`ldd --version`): RHEL/Rocky/Alma 8+,
  Debian 10+, Ubuntu 20.04+. Distribuições com musl (Alpine) não têm esses
  pacotes binários e exigiriam compilação.
- **Python 3.13** com `venv` (`python3.13 --version`). Se a distribuição não
  trouxer o 3.13, instale-o pelo gerenciador de pacotes, pelo `uv` ou compilado.
- `git` e acesso de leitura ao repositório.

### 2. Usuário e código

```bash
sudo useradd --system --create-home --home-dir /opt/censo-etl --shell /usr/sbin/nologin censo
sudo -u censo git clone <url-do-repositorio-do-ETL_2.0> /opt/censo-etl/app
cd /opt/censo-etl/app
sudo -u censo git checkout main        # ou a tag/branch homologada
```

### 3. Ambiente Python

```bash
sudo -u censo python3.13 -m venv /opt/censo-etl/venv
sudo -u censo /opt/censo-etl/venv/bin/pip install --upgrade pip
sudo -u censo /opt/censo-etl/venv/bin/pip install -r /opt/censo-etl/app/requirements.txt
```

Atrás de proxy corporativo, exporte `HTTPS_PROXY` antes do `pip` (ou use
`pip --proxy`).

Teste rápido, ainda sem serviço:

```bash
sudo -u censo /opt/censo-etl/venv/bin/python -m censo_etl --help
```

### 4. Configuração do Streamlit

O repositório já traz `.streamlit/config.toml` com o limite de upload
(`maxUploadSize = 1024`), o tema e `gatherUsageStats = false`. No servidor,
acrescente à seção `[server]`:

```toml
[server]
headless = true
address = "127.0.0.1"     # só o proxy reverso acessa; use "0.0.0.0" se não houver proxy
port = 8501
maxUploadSize = 1024      # já está no arquivo; o padrão (200) não comporta o ZIP completo do INEP
```

### 5. Serviço systemd

Crie `/etc/systemd/system/censo-etl.service`:

```ini
[Unit]
Description=Censo Escolar - gerador de metadados ETL_2.0 (Streamlit)
After=network.target

[Service]
User=censo
Group=censo
WorkingDirectory=/opt/censo-etl/app
ExecStart=/opt/censo-etl/venv/bin/streamlit run app.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now censo-etl
sudo systemctl status censo-etl
curl -s http://127.0.0.1:8501/_stcore/health    # deve responder "ok"
```

Logs: `journalctl -u censo-etl -f`.

### 6. Proxy reverso (nginx)

O Streamlit usa WebSocket; o proxy precisa repassar o `Upgrade` e aceitar
uploads do mesmo tamanho de `maxUploadSize`. Exemplo de `server` do nginx:

```nginx
server {
    listen 443 ssl;
    server_name censo-etl.empresa.local;
    # ssl_certificate / ssl_certificate_key conforme o padrão da casa

    client_max_body_size 1024m;

    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;    # processamentos com o Caderno levam minutos
        proxy_send_timeout 3600s;
    }
}
```

Para publicar sob um subcaminho (ex.: `https://intranet/censo-etl/`), use
`location /censo-etl/` e acrescente `baseUrlPath = "censo-etl"` em `[server]`
no `config.toml`.

**O app não tem autenticação.** Restrinja o acesso pela rede interna, pelo
proxy (`auth_basic`, SSO) ou pelo firewall.

### 7. Atualização

```bash
cd /opt/censo-etl/app
sudo -u censo git pull
sudo -u censo /opt/censo-etl/venv/bin/pip install -r requirements.txt
sudo systemctl restart censo-etl
```

Ao trocar a versão do Python, recrie o `venv` (passo 3).

## Streamlit Community Cloud

- **Dependências:** só `requirements.txt`. Não há `pyproject.toml`; a
  configuração de pytest e ruff fica em `pytest.ini` e `ruff.toml`.
- **Python:** escolha **3.13** em *Advanced settings* ao criar o app. O Cloud
  não lê a versão do repositório, e ela só muda apagando e recriando o app.
- **Memória:** um processamento completo ocupa ~290 MB (medido no 1.0), dentro
  do limite de ~1 GB, mas processamentos simultâneos somam memória, e cada
  sessão guarda os arquivos que enviou.


## Para desenvolvedores

Vai mexer no código? Comece por
[docs/desenvolvimento/README.md](docs/desenvolvimento/README.md): visão geral,
ambiente, o percurso de um processamento, **receitas de manutenção** passo a
passo, testes, armadilhas, fluxo de Git e a referência dos módulos gerada do
código. Os mesmos guias estão no app, em **Ajuda → Documentação para
desenvolvedores**. Regras de contribuição: [CONTRIBUTING.md](CONTRIBUTING.md).

## Estrutura

```
app.py                     interface: navegação (streamlit run app.py)
interface/                 telas, sessão, componentes e tema (único lugar com streamlit)
censo_etl/                 núcleo
  configuracao/            config/*.toml: carga, validação, perfis, configuração ativa
  dominio/                 modelos, registro de tabelas, ano e nomes de saída
  insumos/                 identificação pelo nome, pacote zip/pasta, CSVs
  leitores/                dicionário .xlsx, identificação do material e PDFs
    pdf/                   contrato + despacho; ceb/ (Censo Escolar), ces/ (Educação Superior), comum/
  enriquecimento/          casamento, valores especiais, formato
  saidas/                  JSON do Metadata Editor, relatório, censo.html
  analise/                 reconhecimento, comparação de edições, assistente, revisão, qualidade
  sav/                     ferramentas standalone de .sav
  pipeline.py, servico.py, cli.py
config/                    conhecimento de domínio (TOML) e perfis em config/edicoes/
tests/                     pytest
scripts/                   paridade, medição e verificação no navegador
docs/                      documentação
```

## Documentação

- [docs/nova_edicao.md](docs/nova_edicao.md) — roteiro passo a passo para uma
  edição nova, para quem nunca viu o código.
- [docs/especificacao.md](docs/especificacao.md) — entradas, saídas e a regra
  de cada campo (o contrato).
- [docs/configuracao.md](docs/configuracao.md) — cada arquivo e chave de
  `config/`, perfis de edição.
- [docs/arquitetura.md](docs/arquitetura.md) — camadas, fluxo de dados,
  responsabilidade de cada módulo.
- [docs/identificacao.md](docs/identificacao.md) — como os insumos e as
  tabelas são reconhecidos e o que mexer quando o INEP mudar a convenção.
- [docs/decisoes.md](docs/decisoes.md) — decisões de domínio D1–D17 e as
  pendentes do dono do projeto.
- [docs/operacao.md](docs/operacao.md) — comandos, testes, paridade, medições,
  bytes vs. caracteres no SPSS e pontos de atenção.
- [docs/historico.md](docs/historico.md) — cada mudança, com diagnóstico e
  números medidos (§9: o ETL_2.0).
- [docs/migracao_1_para_2.md](docs/migracao_1_para_2.md) — onde cada coisa do
  1.0 está no 2.0.
- [docs/glossario.md](docs/glossario.md) e
  [docs/perguntas_frequentes.md](docs/perguntas_frequentes.md) — também na
  tela de Ajuda.
- [docs/desenvolvimento/](docs/desenvolvimento/README.md) — documentação para
  desenvolvedores (também na Ajuda do app).
- [CONTRIBUTING.md](CONTRIBUTING.md) — como contribuir.
- [CLAUDE.md](CLAUDE.md) — guia para agentes de IA que forem manter o projeto.

## Ideias futuras

Não implementadas de propósito (fora do escopo combinado ou com decisão de
conteúdo pendente):

- **Ler dicionário `.xls`** direto (exige a dependência `xlrd`).
- **Histórico de processamentos** por edição (exigiria persistência no
  servidor, que hoje não grava nada).
- **Comparar dois resultados** (JSON a JSON) de edições diferentes, além dos
  dicionários.
- **Sugestão de apelido pelo conteúdo**: o Assistente poderia sugerir "é a
  tabela X" quando o conjunto de variáveis de uma aba nova se parece com o da
  edição anterior (o comparador já calcula essa semelhança).
- **Leitor de PDF configurável** para quando o layout do Caderno mudar.
- **`censo.html`**: fontes IBM Plex e Source Serif embutidas (OFL; hoje a
  página usa as do sistema, para o arquivo não crescer) e busca em todas as
  tabelas de uma vez, além da contagem por aba.
