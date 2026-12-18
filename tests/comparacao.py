"""Compara pastas de saída do pipeline (referência × nova).

Layout das duas pastas: `<pacote>/<cenário>/<arquivos>`, como gravado por
`scripts/rodar_cenarios.py`. JSONs e app-data do censo.html como objeto
(inclusive ordem das chaves) e em bytes; relatório em bytes; caches só em
`dados`; logs só pelos avisos (todo aviso da referência tem de aparecer).
Do censo.html, só o app-data conta, sem a chave `meta` (docs/decisoes.md D20).

    python tests/comparacao.py <pasta_referencia> <pasta_nova>
"""
import json
import re
import sys
from pathlib import Path

# Mudanças INTENCIONAIS do 2.0 em relação à referência do 1.0 (docs/historico.md §9):
#
# 1. Avisos que mandavam editar um .py agora apontam para a configuração. O
#    aviso da referência é reescrito antes de procurar o equivalente na nova.
AVISOS_REESCRITOS = (
    ("acrescente um apelido em censo_etl/tabelas.py.",
     "acrescente um apelido em config/tabelas.toml (ou use o assistente de nova edição)."),
    ("caso, estenda censo_etl.valores_especiais.marcadores_*:",
     "caso, acrescente o marcador em config/valores_especiais.toml (ou use o assistente de nova edição):"),
)
# 2. O cache do Caderno guarda, além do que vai para o JSON, o título e a
#    pontuação de cada casamento (chaves com "_" inicial), para a revisão.
CHAVES_DE_BASTIDOR = ("_titulo_definicao", "_pontos_definicao", "_titulo_orientacao", "_pontos_orientacao")
# 3. O censo.html tem template novo (docs/decisoes.md D20): o HTML em volta do
#    app-data não é comparado, e a chave `meta` do app-data (títulos, data de
#    geração, versão, contagens) é ignorada — muda a cada execução. O resto do
#    app-data continua igual ao do 1.0, como objeto e em bytes.
CHAVES_HTML_IGNORADAS = ("meta",)


def sem_bastidor(dados):
    if isinstance(dados, dict):
        return {k: sem_bastidor(v) for k, v in dados.items() if k not in CHAVES_DE_BASTIDOR}
    if isinstance(dados, list):
        return [sem_bastidor(v) for v in dados]
    return dados


def reescrever_aviso(aviso: str) -> str:
    for antigo, novo in AVISOS_REESCRITOS:
        aviso = aviso.replace(antigo, novo)
    return aviso


APP = re.compile(r'(<script id="app-data" type="application/json">)(.*?)(</script>)', re.S)


def primeira_diferenca(a, b, caminho="$"):
    if type(a) is not type(b):
        return f"{caminho}: tipo {type(a).__name__} × {type(b).__name__}"
    if isinstance(a, dict):
        if list(a) != list(b):
            return f"{caminho}: chaves {list(a)[:8]} × {list(b)[:8]}"
        for k in a:
            if (d := primeira_diferenca(a[k], b[k], f"{caminho}.{k}")):
                return d
    elif isinstance(a, list):
        if len(a) != len(b):
            return f"{caminho}: len {len(a)} × {len(b)}"
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            if (d := primeira_diferenca(x, y, f"{caminho}[{i}]")):
                return d
    elif a != b:
        return f"{caminho}: {str(a)[:120]!r} × {str(b)[:120]!r}"
    return None


def app_data(html: str) -> tuple[str, dict] | None:
    """O texto cru do bloco app-data e o objeto que ele guarda."""
    if not (m := APP.search(html)):
        return None
    return m.group(2), json.loads(m.group(2).replace("<\\/", "</"))


def serializar_app_data(dados: dict) -> str:
    """Como `censo_etl.saidas.censo_html` grava o app-data."""
    return json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def comparar_app_data(html_ref: str, html_nova: str) -> list[str]:
    """Só o app-data, sem `CHAVES_HTML_IGNORADAS`, como objeto e em bytes."""
    ref, nova = app_data(html_ref), app_data(html_nova)
    if ref is None or nova is None:
        return [f"bloco app-data ausente na {'referência' if ref is None else 'nova'}"]
    (texto_ref, da), (texto_nova, db) = ref, nova
    da = {k: v for k, v in da.items() if k not in CHAVES_HTML_IGNORADAS}
    db = {k: v for k, v in db.items() if k not in CHAVES_HTML_IGNORADAS}
    if (d := primeira_diferenca(da, db)):
        return [f"app-data {d}"]
    # As chaves ignoradas vêm depois das comparadas: o texto cru começa com o
    # app-data sem elas (menos o "}" final), byte a byte.
    inicio = serializar_app_data(da)[:-1]
    if not (texto_ref.startswith(inicio) and texto_nova.startswith(inicio)):
        return ["bytes do app-data diferem (objeto igual)"]
    return []


def avisos(texto: str) -> list[str]:
    """Linhas de aviso, sem etiqueta, caixa, espaço extra nem caminho absoluto."""
    saida = []
    for linha in texto.splitlines():
        if not re.search(r"\[aviso\]", linha, re.I):
            continue
        linha = re.sub(r"^.*?\[aviso\]\s*", "", linha, flags=re.I)
        linha = re.sub(r'"/[^"]*"', '"<caminho>"', linha)
        saida.append(" ".join(linha.lower().split()))
    return sorted(saida)


def comparar(ref: Path, nova: Path, pacotes: set[str] | None = None,
             somente: set[str] | None = None) -> list[str]:
    """Diferenças entre os cenários de `ref` e os de mesmo nome em `nova`."""
    problemas: list[str] = []
    for pacote in sorted(p for p in ref.iterdir() if p.is_dir()):
        if pacotes is None or pacote.name in pacotes:
            problemas += comparar_pacote(pacote, nova / pacote.name, somente)
    return problemas


def comparar_pacote(ref: Path, nova: Path, somente: set[str] | None = None) -> list[str]:
    problemas: list[str] = []
    for pasta_ref in sorted(p for p in ref.iterdir() if p.is_dir()):
        if somente is not None and pasta_ref.name not in somente:
            continue
        pasta_nova = nova / pasta_ref.name
        rot_cenario = f"{ref.name}/{pasta_ref.name}"
        if not pasta_nova.is_dir():
            problemas.append(f"{rot_cenario}: cenário ausente")
            continue
        arqs_ref = {p.name for p in pasta_ref.iterdir()}
        arqs_nova = {p.name for p in pasta_nova.iterdir()}
        if arqs_ref != arqs_nova:
            problemas.append(f"{rot_cenario}: arquivos {sorted(arqs_ref ^ arqs_nova)}")
        for nome in sorted(arqs_ref & arqs_nova):
            a, b = pasta_ref / nome, pasta_nova / nome
            rot = f"{rot_cenario}/{nome}"
            if nome == "_log.txt":
                ra, rb = [reescrever_aviso(x) for x in avisos(a.read_text())], avisos(b.read_text())
                faltam = [x for x in ra if x not in rb]
                if faltam:
                    problemas.append(f"{rot}: avisos ausentes na nova: {faltam}")
                continue
            if nome.endswith(".json"):
                ja, jb = json.loads(a.read_text()), json.loads(b.read_text())
                if isinstance(ja, dict) and "_fingerprint" in ja:
                    ja, jb = ja["dados"], sem_bastidor(jb.get("dados"))
                elif a.read_bytes() != b.read_bytes() and ja == jb:
                    problemas.append(f"{rot}: bytes diferentes (objeto igual)")
                if (d := primeira_diferenca(ja, jb)):
                    problemas.append(f"{rot}: {d}")
            elif nome.endswith(".html"):
                problemas += [f"{rot}: {p}" for p in comparar_app_data(a.read_text(), b.read_text())]
            elif a.read_bytes() != b.read_bytes():
                la, lb = a.read_text(encoding="utf-8-sig").splitlines(), b.read_text(encoding="utf-8-sig").splitlines()
                i = next((i for i, (x, y) in enumerate(zip(la, lb, strict=False)) if x != y), min(len(la), len(lb)))
                problemas.append(f"{rot}: bytes diferem (linha {i}: {la[i:i+1]} × {lb[i:i+1]})")

    return problemas


if __name__ == "__main__":
    problemas = comparar(Path(sys.argv[1]), Path(sys.argv[2]))
    if problemas:
        print("\n".join(problemas))
        print(f"\n{len(problemas)} diferença(s).")
        sys.exit(1)
    print("Paridade: nenhuma diferença.")
