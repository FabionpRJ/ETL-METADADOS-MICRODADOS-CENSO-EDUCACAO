"""Tempo e pico de memória de um processamento completo, no ETL_1.0 e no 2.0.

    python scripts/medir.py [pacote.zip] [--vezes 3] [--etl ../ETL_1.0 --etl .]

Cada medição roda num SUBPROCESSO novo (memória não se acumula entre elas):
extrai o pacote, detecta o ano e chama `gerar_metadados` com tudo (Caderno,
questionários, censo.html), como a interface faz. Mede o tempo de parede do
pipeline e o pico de RSS do processo (`ru_maxrss`). Padrão: o ZIP de 2025
(`ceb2025_CSV.zip`) em `$CENSO_ETL_INSUMOS`, três vezes em cada versão.

Para o ETL_1.0, PYTHONDONTWRITEBYTECODE=1 é posto automaticamente (não cria
__pycache__ dentro dele).
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
from rodar_cenarios import pasta_insumos  # noqa: E402

_FILHO = r'''
import json, logging, resource, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[3])
from rodar_cenarios import carregar_etl, cenarios_do_pacote
etl = carregar_etl(Path(sys.argv[1]))
pacote = Path(sys.argv[2])
logging.getLogger("censo_etl").setLevel(logging.INFO)
with tempfile.TemporaryDirectory() as tmp:
    etl.insumos.extrair_insumos_zip(pacote, Path(tmp) / "in")
    dicionario, cenarios = cenarios_do_pacote(etl, Path(tmp) / "in", pacote)
    inicio = time.monotonic()
    etl.pipeline.gerar_metadados(dicionario, Path(tmp) / "out", **cenarios["completo"])
    segundos = time.monotonic() - inicio
print(json.dumps({"segundos": segundos, "pico_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}))
'''


def medir(etl: Path, pacote: Path) -> dict:
    ambiente = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    saida = subprocess.run([sys.executable, "-c", _FILHO, str(etl.resolve()), str(pacote), str(Path(__file__).parent)],
                           capture_output=True, text=True, env=ambiente, check=True)
    return json.loads(saida.stdout.strip().splitlines()[-1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("pacote", nargs="?", default=str(pasta_insumos() / "ceb2025_CSV.zip"))
    parser.add_argument("--vezes", type=int, default=3)
    parser.add_argument("--etl", action="append", help="Raiz do código (repita para comparar)")
    args = parser.parse_args()
    raizes = [Path(e) for e in args.etl] if args.etl else [RAIZ.parent / "ETL_1.0", RAIZ]
    pacote = Path(args.pacote)
    print(f"Pacote: {pacote.name} · {args.vezes} execução(ões) por versão\n")
    print(f"{'versão':12} {'tempo (s) mediana [min–max]':32} {'pico RSS (MB) mediana':22}")
    for raiz in raizes:
        medidas = [medir(raiz, pacote) for _ in range(args.vezes)]
        tempos = [m["segundos"] for m in medidas]
        picos = [m["pico_mb"] for m in medidas]
        print(f"{raiz.resolve().name:12} {statistics.median(tempos):6.1f} [{min(tempos):.1f}–{max(tempos):.1f}]"
              f"{'':16} {statistics.median(picos):6.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
