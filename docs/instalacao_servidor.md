# Instalação no servidor

Como publicar a interface do ETL_2.0 para outras pessoas: servidor Linux com
systemd e proxy reverso, ou o Streamlit Community Cloud. Para instalar na
própria máquina, basta o [README](../README.md#instalação).

## Servidor Linux (systemd)

Roteiro para servidor Linux com systemd. Os caminhos (`/opt/censo-etl`), o
usuário (`censo`) e a porta (`8501`) são sugestões; ajuste ao padrão da casa.

### Dimensionamento

Medido no ETL_1.0 com o pacote completo do INEP de 2025 (ZIP de 85 MB, as
seis tabelas, com Caderno, questionários e `censo.html`), que é o caso mais
pesado da interface, num Intel Core i5-1135G7. O 2.0 foi medido lado a lado
com o 1.0 e não ficou mais lento nem mais pesado ([operacao.md](operacao.md),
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
