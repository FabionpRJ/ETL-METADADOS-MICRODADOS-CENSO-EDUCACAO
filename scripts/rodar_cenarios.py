"""Roda os cenários de paridade num código do ETL (1.0 ou 2.0) e grava as saídas.

    python scripts/rodar_cenarios.py <raiz_do_codigo> <destino> [pacote ...]

`raiz_do_codigo` é a pasta que contém o pacote `censo_etl` (ETL_1.0 ou ETL_2.0):
ela entra no início do `sys.path`, e o script usa só a API pública que as duas
versões têm em comum (`insumos.extrair_insumos_zip`, `insumos.localizar_insumos`,
`detectar_ano_em_cascata`, `tabelas_do_dicionario`, `pipeline.gerar_metadados`,
`logs.registrar_saida`). Os módulos mudaram de lugar no 2.0 (`dominio.edicao`,
`leitores.dicionario`); `carregar_etl` procura nos dois.

Sem `pacote`, usa os pacotes de `$CENSO_ETL_INSUMOS` (padrão
`../ETL_1.0/exemplo_input`) e a pasta `ETL_1.0/OUTROS/microdados_censo_escolar_2025`,
se existirem. Saída: `<destino>/<pacote>/<cenário>/` com os artefatos, os caches
e `_log.txt`; `<destino>/<pacote>/_tempos.json` com a duração de cada cenário.

Para o ETL_1.0, rode com PYTHONDONTWRITEBYTECODE=1 para não criar __pycache__
dentro dele.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

RAIZ_2 = Path(__file__).resolve().parents[1]
PACOTES_PADRAO = (
    "ceb2025_CSV.zip",
    "microdados_censo_escolar_2022.zip",
    "microdados_censo_escolar_2023.zip",
    "microdados_censo_escolar_2024.zip",
)
PASTA_EXTRA = RAIZ_2.parent / "ETL_1.0" / "OUTROS" / "microdados_censo_escolar_2025"
CENARIOS = (
    "completo", "so_dicionario", "sem_caderno", "sem_questionarios",
    "recorte_2_tabelas", "sem_html", "html_sem_questionarios", "completo_cache",
)


def pasta_insumos() -> Path:
    return Path(os.environ.get("CENSO_ETL_INSUMOS", RAIZ_2.parent / "ETL_1.0" / "exemplo_input"))


def pacotes_padrao() -> list[Path]:
    base = pasta_insumos()
    achados = [base / p for p in PACOTES_PADRAO if (base / p).is_file()]
    if PASTA_EXTRA.is_dir():
        achados.append(PASTA_EXTRA)
    return achados


def _id(pacote: Path) -> str:
    return pacote.stem if pacote.is_file() else f"{pacote.name}_pasta"


def cenarios_do_pacote(etl, raiz: Path, pacote: Path) -> tuple[Path, dict[str, dict]]:
    """Dicionário e argumentos de `gerar_metadados` de cada cenário."""
    if hasattr(etl, "material"):
        # 2.0: com o perfil do material (os questionários da Educação Superior têm
        # nomes próprios). No Censo Escolar é a mesma localização do 1.0.
        ins, _ = etl.material.localizar_insumos_do_material(raiz, [pacote.name])
    else:
        ins = etl.insumos.localizar_insumos(raiz)
    if ins.dicionario is None:
        raise SystemExit(f"{pacote}: dicionário não encontrado")
    q, c = ins.pasta_questionarios, ins.caderno
    pdfs = sorted(q.glob("*.pdf")) if q else []
    extras = [Path(pacote.name)] if pacote.is_file() else []
    ano = etl.edicao.detectar_ano_em_cascata(ins.dicionario, [c, *pdfs, *extras])
    tabelas = etl.dicionario.tabelas_do_dicionario(ins.dicionario)
    recorte = [t for t in ("gestor", "curso_tecnico") if t in tabelas] or tabelas[:1]
    completo = dict(pasta_questionarios=q, caminho_caderno=c, ano=ano)
    return ins.dicionario, {
        "completo": completo,
        "so_dicionario": dict(ano=None),
        "sem_caderno": dict(pasta_questionarios=q, ano=ano),
        "sem_questionarios": dict(caminho_caderno=c, ano=ano),
        "recorte_2_tabelas": {**completo, "tabelas_alvo": recorte},
        "sem_html": {**completo, "gerar_html": False},
        "html_sem_questionarios": {**completo, "incluir_questionarios": False},
        "completo_cache": completo,
    }


def rodar(etl, dicionario: Path, destino: Path, cenario: str, kwargs: dict) -> float:
    shutil.rmtree(destino, ignore_errors=True)
    destino.mkdir(parents=True)
    vezes = 2 if cenario == "completo_cache" else 1   # a 2ª reaproveita os caches
    inicio = time.monotonic()
    with open(destino / "_log.txt", "w", encoding="utf-8") as log:
        handler = etl.logs.registrar_saida(logging.StreamHandler(log))
        try:
            for _ in range(vezes):
                etl.pipeline.gerar_metadados(dicionario, destino, **kwargs)
        finally:
            etl.logs.remover_saida(handler)
    return time.monotonic() - inicio


def carregar_etl(raiz_codigo: Path):
    sys.path.insert(0, str(raiz_codigo.resolve()))
    import importlib
    from types import SimpleNamespace

    # Nome do módulo em cada versão: o 1.0 é plano, o 2.0 é dividido em camadas.
    nomes = {"insumos": ("insumos",), "edicao": ("dominio.edicao", "edicao"),
             "dicionario": ("leitores.dicionario", "dicionario"), "pipeline": ("pipeline",),
             "logs": ("logs",), "material": ("leitores.material",)}   # material: só no 2.0
    modulos = {}
    for apelido, candidatos in nomes.items():
        for nome in candidatos:
            try:
                modulos[apelido] = importlib.import_module(f"censo_etl.{nome}")
                break
            except ModuleNotFoundError:
                continue
    origem = Path(modulos["pipeline"].__file__).resolve()
    if raiz_codigo.resolve() not in origem.parents:
        raise SystemExit(f"censo_etl importado de {origem}, fora de {raiz_codigo}")
    return SimpleNamespace(**modulos)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    etl = carregar_etl(Path(argv[0]))
    destino = Path(argv[1])
    pacotes = [Path(p) for p in argv[2:]] or pacotes_padrao()
    if not pacotes:
        print(f"Nenhum pacote encontrado em {pasta_insumos()}")
        return 1
    for pacote in pacotes:
        with tempfile.TemporaryDirectory() as tmp:
            if pacote.is_file():
                etl.insumos.extrair_insumos_zip(pacote, Path(tmp))
                raiz = Path(tmp)
            else:
                raiz = pacote
            dicionario, cenarios = cenarios_do_pacote(etl, raiz, pacote)
            tempos = {}
            for cenario in CENARIOS:
                segundos = rodar(etl, dicionario, destino / _id(pacote) / cenario, cenario, cenarios[cenario])
                tempos[cenario] = round(segundos, 2)
                print(f"{_id(pacote):45} {cenario:24} {segundos:6.1f} s", flush=True)
            (destino / _id(pacote) / "_tempos.json").write_text(json.dumps(tempos, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
