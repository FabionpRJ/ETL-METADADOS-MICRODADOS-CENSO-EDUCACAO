"""Verificação ponta a ponta no navegador: upload → processar → DOWNLOAD do ZIP.

    python scripts/verificar_navegador.py [pacote.zip] [--porta 8599] [--referencia .referencia/saida]

Sobe `streamlit run app.py`, abre o Chromium headless (Selenium + chromedriver
do sistema), envia o pacote em "Gerar metadados", processa e clica em
"Baixar metadados (ZIP)". O arquivo baixado é aberto e, havendo a referência do
ETL_1.0 (`scripts/rodar_cenarios.py`), cada JSON e o relatório são comparados
BYTE A BYTE com o cenário "completo" do mesmo pacote; o censo.html, só pelo
bloco app-data sem a chave `meta` (docs/decisoes.md D20).

É o teste que o AppTest não cobre: o download passa pela rota /media do
servidor, que a Starlette 1.8 quebrou no ETL_1.0 (docs/historico.md §8.14).

Requer `pip install selenium` (fora de requirements-dev.txt: é uma
verificação manual de release, não um teste de CI) e Chromium + chromedriver.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(RAIZ / "tests"))
from comparacao import comparar_app_data  # noqa: E402
from rodar_cenarios import _id, pasta_insumos  # noqa: E402


def _esperar(condicao, segundos: float, o_que: str):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if (valor := condicao()):
            return valor
        time.sleep(0.5)
    raise TimeoutError(f"tempo esgotado esperando {o_que}")


def _servidor(porta: int, raiz: Path = RAIZ) -> subprocess.Popen:
    # PYTHONDONTWRITEBYTECODE: rodando o ETL_1.0 (--raiz), não cria __pycache__ nele.
    ambiente = dict(os.environ, STREAMLIT_BROWSER_GATHER_USAGE_STATS="false", PYTHONDONTWRITEBYTECODE="1")
    processo = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true",
         "--server.port", str(porta), "--server.maxUploadSize", "1024"], cwd=raiz, env=ambiente,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def no_ar():
        try:
            return urllib.request.urlopen(f"http://localhost:{porta}/_stcore/health", timeout=2).read() == b"ok"
        except OSError:
            return False
    _esperar(no_ar, 60, "o servidor Streamlit")
    return processo


def _navegador(pasta_download: Path):
    from selenium import webdriver

    opcoes = webdriver.ChromeOptions()
    opcoes.binary_location = "/usr/bin/chromium"
    for argumento in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1400,1000"):
        opcoes.add_argument(argumento)
    opcoes.add_experimental_option("prefs", {"download.default_directory": str(pasta_download),
                                             "download.prompt_for_download": False})
    driver = webdriver.Chrome(options=opcoes)
    driver.execute_cdp_cmd("Page.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(pasta_download)})
    return driver


def _clicar_botao(driver, texto: str, segundos: float) -> None:
    from selenium.webdriver.common.by import By

    def achar():
        for botao in driver.find_elements(By.TAG_NAME, "button"):
            if texto in botao.text and botao.is_enabled():
                return botao
        return None
    botao = _esperar(achar, segundos, f'o botão "{texto}"')
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", botao)
    botao.click()


def _pico_rss_mb(pid: int) -> float | None:
    """VmHWM: o maior RSS que o processo já teve (Linux)."""
    try:
        for linha in Path(f"/proc/{pid}/status").read_text().splitlines():
            if linha.startswith("VmHWM:"):
                return int(linha.split()[1]) / 1024
    except OSError:
        pass
    return None


def comparar_com_referencia(baixado: Path, referencia: Path) -> list[str]:
    problemas = []
    with zipfile.ZipFile(baixado) as zf:
        for nome in zf.namelist():
            esperado = referencia / Path(nome).name
            if not esperado.is_file():
                problemas.append(f"{nome}: ausente na referência")
            elif nome.endswith(".html"):
                problemas += [f"{nome}: {p}" for p in comparar_app_data(
                    esperado.read_text(encoding="utf-8"), zf.read(nome).decode("utf-8"))]
            elif zf.read(nome) != esperado.read_bytes():
                problemas.append(f"{nome}: bytes diferentes da referência")
        faltam = {p.name for p in referencia.iterdir() if p.suffix in (".json", ".html", ".csv")
                  and not p.name.startswith(("caderno_", "censo_html_"))} - {Path(n).name for n in zf.namelist()}
        problemas += [f"{n}: na referência, ausente do ZIP baixado" for n in sorted(faltam)]
    return problemas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("pacote", nargs="?", default=str(pasta_insumos() / "ceb2025_CSV.zip"))
    parser.add_argument("--porta", type=int, default=8599)
    parser.add_argument("--referencia", default=str(RAIZ / ".referencia" / "saida"))
    parser.add_argument("--raiz", default=str(RAIZ),
                        help="Outra versão do app (ex. ../ETL_1.0, para comparar a memória)")
    parser.add_argument("--pagina", default="gerar", help='Caminho da página de upload ("" no ETL_1.0)')
    args = parser.parse_args()
    from selenium.webdriver.common.by import By

    pacote = Path(args.pacote).resolve()
    servidor = _servidor(args.porta, Path(args.raiz).resolve())
    pasta = Path(tempfile.mkdtemp(prefix="download_"))
    driver = _navegador(pasta)
    inicio = time.monotonic()
    try:
        driver.get(f"http://localhost:{args.porta}/{args.pagina}")
        campo = _esperar(lambda: driver.find_elements(By.CSS_SELECTOR, "input[type=file]"), 60, "o campo de upload")
        campo[0].send_keys(str(pacote))
        _esperar(lambda: "Reconhecimento do pacote" in driver.page_source, 180, "o reconhecimento do pacote")
        print(f"[{time.monotonic() - inicio:5.1f} s] pacote enviado e reconhecido")
        _clicar_botao(driver, "Processar", 60)
        _clicar_botao(driver, "Baixar metadados (ZIP)", 600)
        print(f"[{time.monotonic() - inicio:5.1f} s] processado; baixando")
        baixado = _esperar(lambda: next((p for p in pasta.glob("*.zip")), None), 120, "o arquivo baixado")
        _esperar(lambda: not list(pasta.glob("*.crdownload")), 60, "o fim do download")
        print(f"[{time.monotonic() - inicio:5.1f} s] baixado: {baixado.name} ({baixado.stat().st_size:,} bytes)")
        with zipfile.ZipFile(baixado) as zf:
            print("  conteúdo: " + ", ".join(sorted(zf.namelist())))
        referencia = Path(args.referencia) / _id(pacote) / "completo"
        if not referencia.is_dir():
            print(f"Sem referência em {referencia}: conteúdo não comparado.")
            return 0
        if problemas := comparar_com_referencia(baixado, referencia):
            print("DIFERENÇAS:\n  " + "\n  ".join(problemas))
            return 1
        print(f"OK: o ZIP baixado pelo navegador é idêntico, arquivo a arquivo, à saída do ETL_1.0 "
              f"(o censo.html pelo app-data; {referencia}).")
        return 0
    finally:
        driver.quit()
        if (pico := _pico_rss_mb(servidor.pid)) is not None:
            print(f"Pico de RSS do servidor Streamlit (upload, processamento e download): {pico:.0f} MB")
        servidor.terminate()
        try:
            log, _ = servidor.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            servidor.kill()
            log = ""
        if "Traceback" in (log or "") or "Expected ASGI message" in (log or ""):
            print("--- log do servidor com erro ---\n" + log[-4000:])


if __name__ == "__main__":
    sys.exit(main())
