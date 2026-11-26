"""A documentação diz a verdade sobre o código de hoje.

- Todo link relativo, em qualquer documento, aponta para um arquivo que existe.
- Nos documentos "vivos" (`DOCUMENTOS_VIVOS`: guias de desenvolvimento, README,
  CLAUDE.md, CONTRIBUTING.md), todo caminho citado (`censo_etl/…py`,
  `interface/…py`, `scripts/…py`, `tests/…py`, `config/…toml`) existe, toda
  referência `arquivo.py:nome` aponta para uma função, classe ou atributo
  daquele arquivo, e todo `python -m censo_etl <subcomando>` usa um
  subcomando que existe.
- A referência dos módulos está em dia com o código.

`historico.md` e `migracao_1_para_2.md` citam módulos do ETL_1.0 de propósito
e ficam fora das conferências de caminho (só os links são conferidos).
"""
import ast
import re
from functools import cache
from pathlib import Path

import pytest

import gerar_referencia
from conftest import RAIZ

DOCS = RAIZ / "docs"
DOCUMENTOS_VIVOS = sorted([*(DOCS / "desenvolvimento").glob("*.md"), RAIZ / "README.md", RAIZ / "CLAUDE.md",
                           RAIZ / "CONTRIBUTING.md"])
TODOS = sorted([*DOCS.rglob("*.md"), RAIZ / "README.md", RAIZ / "CLAUDE.md", RAIZ / "CHANGELOG.md",
                RAIZ / "CONTRIBUTING.md", *(RAIZ / ".github").rglob("*.md")])

_LINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
_CAMINHO = re.compile(r"(?<![\w/.<-])((?:censo_etl|interface|scripts|tests|config)/[\w/.-]*\w\.(?:py|toml|css|html))")
_REFERENCIA = re.compile(r"(?<![\w/])((?:[\w-]+/)*\w+\.py):(\w+)(?:\.(\w+))?")
_CLI = re.compile(r"python -m censo_etl ([a-z][\w-]*)")


def _existentes(lista):
    return [p for p in lista if p.is_file()]


def _ids(lista):
    return [str(p.relative_to(RAIZ)) for p in lista]


@cache
def _nomes_do_modulo(caminho: Path) -> frozenset[str]:
    """Nomes de nível de módulo e `Classe.metodo` definidos no arquivo."""
    nomes = set()
    for no in ast.parse(caminho.read_text(encoding="utf-8")).body:
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            nomes.add(no.name)
            if isinstance(no, ast.ClassDef):
                nomes |= {f"{no.name}.{m.name}" for m in no.body
                          if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
                nomes |= {f"{no.name}.{a.target.id}" for a in no.body
                          if isinstance(a, ast.AnnAssign) and isinstance(a.target, ast.Name)}
        elif isinstance(no, ast.Assign):
            nomes |= {t.id for t in no.targets if isinstance(t, ast.Name)}
        elif isinstance(no, ast.AnnAssign) and isinstance(no.target, ast.Name):
            nomes.add(no.target.id)
    return frozenset(nomes)


@cache
def _arquivos_python() -> tuple[Path, ...]:
    return tuple(p for pasta in ("censo_etl", "interface", "scripts", "tests")
                 for p in (RAIZ / pasta).rglob("*.py")) + (RAIZ / "app.py",)


def _sem_blocos_de_codigo_de_saida(texto: str) -> str:
    """Remove blocos ```text (saídas de exemplo), onde nomes não são citações de código."""
    return re.sub(r"```text\n.*?```", "", texto, flags=re.S)


@pytest.mark.parametrize("documento", _existentes(TODOS), ids=_ids(_existentes(TODOS)))
def test_links_relativos_existem(documento):
    ruins = [alvo for alvo in _LINK.findall(documento.read_text(encoding="utf-8"))
             if not alvo.startswith(("http://", "https://", "mailto:"))
             and not (documento.parent / alvo).exists()]
    assert ruins == [], f"{documento.name}: links para arquivos inexistentes"


@pytest.mark.parametrize("documento", _existentes(DOCUMENTOS_VIVOS), ids=_ids(_existentes(DOCUMENTOS_VIVOS)))
def test_caminhos_citados_existem(documento):
    texto = _sem_blocos_de_codigo_de_saida(documento.read_text(encoding="utf-8"))
    ausentes = sorted({c for c in _CAMINHO.findall(texto) if not (RAIZ / c).exists()})
    assert ausentes == [], f"{documento.name}: caminhos que não existem"


@pytest.mark.parametrize("documento", _existentes(DOCUMENTOS_VIVOS), ids=_ids(_existentes(DOCUMENTOS_VIVOS)))
def test_referencias_arquivo_nome_existem(documento):
    texto = _sem_blocos_de_codigo_de_saida(documento.read_text(encoding="utf-8"))
    ruins = []
    for arquivo, nome, membro in _REFERENCIA.findall(texto):
        alvo = f"{nome}.{membro}" if membro else nome
        # "pipeline.py", "insumos/pacote.py" ou "censo_etl/insumos/pacote.py": vale
        # qualquer arquivo cujo caminho termine no que foi citado.
        candidatos = [p for p in _arquivos_python()
                      if p.relative_to(RAIZ).as_posix() == arquivo
                      or p.relative_to(RAIZ).as_posix().endswith("/" + arquivo)]
        if not any(alvo in _nomes_do_modulo(p) for p in candidatos):
            ruins.append(f"{arquivo}:{alvo}")
    assert ruins == [], f"{documento.name}: referências a nomes que não existem"


@pytest.mark.parametrize("documento", _existentes(DOCUMENTOS_VIVOS), ids=_ids(_existentes(DOCUMENTOS_VIVOS)))
def test_subcomandos_da_cli_existem(documento):
    from censo_etl.cli import criar_parser

    acao = next(a for a in criar_parser()._actions if a.dest == "comando")
    citados = set(_CLI.findall(documento.read_text(encoding="utf-8")))
    assert citados - set(acao.choices) == set(), f"{documento.name}: subcomandos que não existem"


def test_referencia_dos_modulos_em_dia():
    texto, sem_docstring = gerar_referencia.gerar()
    assert gerar_referencia.DESTINO.read_text(encoding="utf-8") == texto, \
        "docs/desenvolvimento/08_referencia_dos_modulos.md desatualizado: rode python scripts/gerar_referencia.py"
    assert sem_docstring == [], f"itens públicos sem docstring: {sem_docstring}"


def test_o_verificador_pega_erros(tmp_path):
    """O próprio verificador: um documento com citações falsas tem de falhar."""
    falso = "Veja `censo_etl/nao_existe.py` e `pipeline.py:funcao_inventada`; rode python -m censo_etl voar."
    assert _CAMINHO.findall(falso) == ["censo_etl/nao_existe.py"]
    assert _REFERENCIA.findall(falso) == [("pipeline.py", "funcao_inventada", "")]
    assert "funcao_inventada" not in _nomes_do_modulo(RAIZ / "censo_etl" / "pipeline.py")
    assert "gerar_metadados" in _nomes_do_modulo(RAIZ / "censo_etl" / "pipeline.py")
    assert _CLI.findall(falso) == ["voar"]
