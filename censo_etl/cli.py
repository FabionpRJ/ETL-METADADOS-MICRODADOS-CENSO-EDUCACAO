"""Linha de comando.

    python -m censo_etl reconhecer pacote.zip|pasta [--perfil perfil.toml]
    python -m censo_etl gerar [dicionario.xlsx] [pasta_saida] [pasta_questionarios] [caderno.pdf]
                              [--ano 2026] [--pesquisa educacao_superior] [--completo]
                              [--tabelas ...] [--perfil perfil.toml]
    python -m censo_etl comparar dicionario_antigo.xlsx dicionario_novo.xlsx [--csv saida.csv]
    python -m censo_etl assistente pacote.zip|pasta [--saida perfil.toml]
    python -m censo_etl configuracao [--ano 2026] [--pesquisa educacao_superior] [--perfil perfil.toml]
    python -m censo_etl criar-sav-vazio [pasta_json] [pasta_saida] [--tabelas ...]
    python -m censo_etl popular-sav [pasta_csv] [pasta_sav] [--modo {1,2}] [--tabelas ...]

`--perfil` aplica um perfil de edição (o arquivo que o Assistente de nova
edição gera) por cima da configuração padrão e de `config/edicoes/<ano>.toml`.
O material (Censo Escolar ou da Educação Superior) é identificado sozinho,
pelo conteúdo do dicionário e, se ele não disser, pelos nomes; cada comando
mostra "Material identificado: …". Ele escolhe o módulo que lê os PDFs
(`leitores/pdf/ceb` ou `leitores/pdf/ces`) e, na Educação Superior, aplica
`config/pesquisas/educacao_superior.toml` antes do perfil da edição.
`--pesquisa` só serve para forçar quando a identificação falhar.

Os scripts da raiz do ETL_1.0 (gerar_json_metadata_editor.py, criar_sav_vazio.py,
popular_sav.py) continuam aqui, com os mesmos argumentos.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from censo_etl import configuracao
from censo_etl.dominio.edicao import (
    ESCOLAR,
    PESQUISAS,
    detectar_ano_censo,
    detectar_ano_em_cascata,
)
from censo_etl.erros import EntradaInvalida
from censo_etl.insumos.pacote import classificar_nomes
from censo_etl.logs import registrar_saida


def _dicionario_no_diretorio_atual() -> Path | None:
    nome = classificar_nomes(p.name for p in Path(".").iterdir() if p.is_file()).dicionario
    return Path(nome) if nome else None


def _caderno_no_diretorio_atual() -> Path | None:
    nome = classificar_nomes(p.name for p in Path(".").glob("*.pdf")).caderno
    return Path(nome) if nome else None


def _configuracao(args: argparse.Namespace, ano: str | None, pesquisa: str = ESCOLAR) -> configuracao.Configuracao:
    """Padrão + perfil da pesquisa + `config/edicoes/<ano>.toml` + os `--perfil` da linha de comando."""
    perfis = [(p, Path(p)) for p in getattr(args, "perfil", None) or []]
    return configuracao.carregar(ano=ano, perfis=perfis, pesquisa=pesquisa)


def _material_do_pacote(caminho: Path):
    """Identificação do material de um zip ou pasta (`leitores.material`): pelo
    dicionário de dentro e pelos nomes; sem dicionário, só pelos nomes."""
    from censo_etl.insumos.pacote import inspecionar_zip, ler_membro_zip, localizar_insumos
    from censo_etl.leitores.material import identificar_material

    if caminho.is_dir():
        if dicionario := localizar_insumos(caminho).dicionario:
            return identificar_material(dicionario, [caminho])
    elif caminho.is_file() and (info := inspecionar_zip(caminho)) and info.dicionario:
        if dados := ler_membro_zip(caminho, info.dicionario):
            return identificar_material(dados, [caminho, info.dicionario])
    return identificar_material(b"", [caminho])


def _mostrar_material(identificacao) -> None:
    print(identificacao.descricao())
    if identificacao.aviso:
        print(f"[aviso] {identificacao.aviso}")


def _gerar(args: argparse.Namespace) -> int:
    from censo_etl.pipeline import gerar_metadados

    dicionario = Path(args.dicionario) if args.dicionario else _dicionario_no_diretorio_atual()
    if dicionario is None:
        sys.exit("Informe o caminho do dicionário .xlsx:\n"
                 "    python -m censo_etl gerar dicionario.xlsx [pasta_saida] [pasta_questionarios] [caderno.pdf]")
    questionarios = Path(args.pasta_questionarios) if args.pasta_questionarios else None
    caderno = Path(args.caderno) if args.caderno else _caderno_no_diretorio_atual()
    pdfs = sorted(questionarios.glob("*.pdf")) if questionarios and questionarios.is_dir() else []
    ano = args.ano or detectar_ano_em_cascata(dicionario, [caderno, *pdfs])
    from censo_etl.leitores.material import identificar_material

    # O módulo que lê os PDFs segue o material; --pesquisa só para forçar.
    identificacao = identificar_material(dicionario, [caderno], forcada=args.pesquisa)
    _mostrar_material(identificacao)
    cfg = _configuracao(args, ano, identificacao.pesquisa)
    for origem in cfg.origens[1:]:
        print(f"Perfil aplicado: {origem}")

    resultado = gerar_metadados(
        dicionario, Path(args.pasta_saida), questionarios, caderno, ano=ano, identificacao=identificacao,
        tabelas_alvo=args.tabelas, gerar_html=not args.sem_html,
        incluir_questionarios=not args.sem_questionarios_no_html,
        saida_completa=True if args.completo else None, configuracao=cfg,
    )
    print(f"\nConcluído: {len(resultado.jsons)} JSON(s), {len(resultado.avisos)} aviso(s).")
    return 0


def _reconhecimento(args: argparse.Namespace):
    """Relatório de reconhecimento do pacote, com a configuração da edição."""
    from censo_etl.analise.reconhecimento import reconhecer_pasta, reconhecer_zip

    caminho = Path(args.pacote)
    # O ano (que escolhe o perfil da edição) sai só do nome, como no relatório.
    ano = detectar_ano_censo(nomes_extra=[caminho])
    identificacao = _material_do_pacote(caminho)
    _mostrar_material(identificacao)
    cfg = _configuracao(args, ano, identificacao.pesquisa)
    with configuracao.usar(cfg):
        if caminho.is_dir():
            return reconhecer_pasta(caminho), cfg
        if caminho.is_file():
            if (relatorio := reconhecer_zip(caminho)) is None:
                raise EntradaInvalida(f'"{caminho}" não é um .zip legível.')
            return relatorio, cfg
    raise EntradaInvalida(f'Arquivo ou pasta não encontrado: "{caminho}"')


def _reconhecer(args: argparse.Namespace) -> int:
    """Só o relatório de reconhecimento: o que o pacote trouxe e o que fica de fora."""
    relatorio, _ = _reconhecimento(args)
    print(relatorio.como_texto())
    tem_tabela = any(i.tipo == "Aba do dicionário" and i.usado for i in relatorio.itens)
    return 0 if tem_tabela else 1


def _assistente(args: argparse.Namespace) -> int:
    """Pendências do pacote para uma edição nova e o perfil com as sugestões padrão."""
    from censo_etl.analise.assistente import diagnosticar_pacote, gerar_perfil

    caminho = Path(args.pacote)
    ano = detectar_ano_censo(nomes_extra=[caminho])
    identificacao = _material_do_pacote(caminho)
    _mostrar_material(identificacao)
    with configuracao.usar(_configuracao(args, ano, identificacao.pesquisa)):
        diagnostico = diagnosticar_pacote(caminho)
    print(diagnostico.como_texto())
    if not diagnostico.pendencias:
        return 0
    escolhas = {p.id: p.sugestao for p in diagnostico.pendencias}
    texto = gerar_perfil(diagnostico, escolhas)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
        print(f"\nPerfil com as sugestões gravado em {args.saida}. Revise antes de usar "
              "(--perfil, ou copie para config/edicoes/<ano>.toml).")
    else:
        print("\n# Perfil com as sugestões (use --saida para gravar):\n" + texto)
    return 0


def _comparar(args: argparse.Namespace) -> int:
    """Diferenças estruturais entre os dicionários de duas edições."""
    from censo_etl.analise.comparacao_edicoes import comparar_dicionarios

    comparacao = comparar_dicionarios(Path(args.antigo), Path(args.novo))
    print(comparacao.como_texto())
    if args.csv:
        Path(args.csv).write_bytes(comparacao.csv_bytes())
        print(f"\nDiferenças gravadas em {args.csv}")
    return 0


def _mostrar_configuracao(args: argparse.Namespace) -> int:
    """Configuração efetiva (padrão + perfis), em TOML."""
    cfg = _configuracao(args, args.ano, args.pesquisa or ESCOLAR)
    print("# Arquivos aplicados: " + ", ".join(cfg.origens))
    print(configuracao.para_toml(cfg.bruto))
    return 0


def _tabelas_dos_jsons(pasta: Path) -> list[str]:
    from censo_etl.sav.metadados_json import listar_jsons

    if not (tabelas := list(listar_jsons(pasta))):
        raise EntradaInvalida(f'Nenhum *_import_metadata_editor.json em "{pasta}".')
    return tabelas


def _criar_sav_vazio(args: argparse.Namespace) -> int:
    from censo_etl.sav.criar_vazio import executar

    pasta_json = Path(args.pasta_json)
    pasta_saida = Path(args.pasta_saida) if args.pasta_saida else pasta_json
    tabelas = args.tabelas or _tabelas_dos_jsons(pasta_json)
    erros = executar(tabelas, pasta_json, pasta_saida)
    print(f"\nConcluído: {len(tabelas) - len(erros)}/{len(tabelas)} tabela(s).")
    if erros:
        print(f"Com erro: {', '.join(erros)}")
    return 1 if erros else 0


def _perguntar_modo() -> int:
    print("\nComo gerar os arquivos .sav?\n"
          "  [1] TODAS as colunas do dicionário (ausentes no CSV ficam vazias)\n"
          "  [2] Apenas as colunas disponíveis no CSV")
    while (resposta := input("Escolha [1/2]: ").strip()) not in ("1", "2"):
        print("Digite 1 ou 2.")
    return int(resposta)


def _popular_sav(args: argparse.Namespace) -> int:
    from censo_etl.sav.popular import MODOS, executar

    pasta_csv, pasta_sav = Path(args.pasta_csv), Path(args.pasta_sav)
    if not pasta_csv.is_dir():
        sys.exit(f'Pasta CSV não encontrada: "{pasta_csv.resolve()}"')
    if not pasta_sav.is_dir():
        sys.exit(f'Pasta SAV/JSON não encontrada: "{pasta_sav.resolve()}"')
    tabelas = args.tabelas or _tabelas_dos_jsons(pasta_sav)
    modo = args.modo or _perguntar_modo()
    print(f"Modo [{modo}] {MODOS[modo]}\nCSV : {pasta_csv.resolve()}\nSAV : {pasta_sav.resolve()}\n")
    erros = executar(tabelas, pasta_csv, pasta_sav, modo)
    print(f"\nConcluído: {len(tabelas) - len(erros)}/{len(tabelas)} tabela(s) gravada(s).")
    if erros:
        print(f"Com erro : {', '.join(erros)}")
    return 1 if erros else 0


def _argumento_tabelas(parser: argparse.ArgumentParser, ajuda: str) -> None:
    parser.add_argument("--tabelas", nargs="+", metavar="TABELA",
                        help=f"{ajuda} Conhecidas: {', '.join(configuracao.padrao().chaves)}.")


def _argumento_perfil(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--perfil", action="append", metavar="ARQUIVO.toml",
                        help="Perfil de edição aplicado por cima da configuração (pode repetir).")


def criar_parser() -> argparse.ArgumentParser:
    """O `argparse` com todos os subcomandos."""
    parser = argparse.ArgumentParser(prog="python -m censo_etl",
                                     description="ETL de metadados do Censo Escolar e do Censo da "
                                                 "Educação Superior (INEP).")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("reconhecer", help="O que um pacote traz e o que cada arquivo e aba vira, sem processar")
    p.add_argument("pacote", help="ZIP do INEP ou pasta com os insumos")
    _argumento_perfil(p)
    p.set_defaults(executar=_reconhecer)

    p = sub.add_parser("gerar", help="JSONs do Metadata Editor + censo.html + relatório")
    p.add_argument("dicionario", nargs="?", help="Dicionário .xlsx (padrão: o do diretório atual)")
    p.add_argument("pasta_saida", nargs="?", default="sav", help="Destino (padrão: ./sav)")
    p.add_argument("pasta_questionarios", nargs="?", help="Pasta com os questionários PDF")
    p.add_argument("caderno", nargs="?", help="Caderno de Conceitos PDF (padrão: o do diretório atual)")
    p.add_argument("--ano", help="Ano da edição (padrão: detectado pelos nomes dos insumos)")
    p.add_argument("--pesquisa", choices=PESQUISAS,
                   help="Força o material quando a identificação automática falhar (padrão: "
                        "identificado pelo conteúdo do dicionário e pelos nomes). Muda o módulo que lê "
                        "os PDFs, o registro de tabelas, os textos e var_universe")
    p.add_argument("--completo", action="store_true",
                   help="Grava tudo o que o dicionário traz (notas da Categoria, destaques da legenda, "
                        "anos exatos, rodapé da aba). Sempre ligado na Educação Superior; no Censo "
                        "Escolar a saída deixa de ser idêntica à do ETL_1.0")
    p.add_argument("--sem-html", action="store_true", help="Não gerar o censo.html")
    p.add_argument("--sem-questionarios-no-html", action="store_true",
                   help="Não incluir os questionários no censo.html")
    _argumento_tabelas(p, "Só estas tabelas (chaves das abas do dicionário; padrão: todas).")
    _argumento_perfil(p)
    p.set_defaults(executar=_gerar)

    p = sub.add_parser("comparar", help="Diferenças entre os dicionários de duas edições")
    p.add_argument("antigo", help="Dicionário .xlsx da edição anterior")
    p.add_argument("novo", help="Dicionário .xlsx da edição nova")
    p.add_argument("--csv", help="Grava as diferenças neste CSV (;, utf-8-sig)")
    p.set_defaults(executar=_comparar)

    p = sub.add_parser("assistente", help="Pendências de um pacote de edição nova e o perfil sugerido")
    p.add_argument("pacote", help="ZIP do INEP ou pasta com os insumos")
    p.add_argument("--saida", help="Grava o perfil sugerido neste arquivo .toml")
    _argumento_perfil(p)
    p.set_defaults(executar=_assistente)

    p = sub.add_parser("configuracao", help="Mostra a configuração efetiva (padrão + perfis) em TOML")
    p.add_argument("--ano", help="Aplica config/edicoes/<ano>.toml, se existir")
    p.add_argument("--pesquisa", choices=PESQUISAS, help="Aplica config/pesquisas/<pesquisa>.toml")
    _argumento_perfil(p)
    p.set_defaults(executar=_mostrar_configuracao)

    p = sub.add_parser("criar-sav-vazio", help=".sav vazios a partir dos JSONs")
    p.add_argument("pasta_json", nargs="?", default="sav", help="Pasta dos JSONs (padrão: ./sav)")
    p.add_argument("pasta_saida", nargs="?", help="Destino (padrão: a pasta dos JSONs)")
    _argumento_tabelas(p, "Só estas tabelas (padrão: todas as que têm JSON na pasta).")
    p.set_defaults(executar=_criar_sav_vazio)

    p = sub.add_parser("popular-sav", help=".sav com os dados dos CSVs; regrava case_count")
    p.add_argument("pasta_csv", nargs="?", default="dados", help="Pasta dos CSVs (padrão: ./dados)")
    p.add_argument("pasta_sav", nargs="?", default="sav", help="Pasta dos JSONs e destino (padrão: ./sav)")
    p.add_argument("--modo", type=int, choices=[1, 2],
                   help="1 = todas as colunas; 2 = só as do CSV (sem a opção, pergunta)")
    _argumento_tabelas(p, "Só estas tabelas (padrão: todas as que têm JSON na pasta).")
    p.set_defaults(executar=_popular_sav)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada da CLI; converte `EntradaInvalida` em código de saída."""
    args = criar_parser().parse_args(argv)
    registrar_saida(logging.StreamHandler(sys.stdout))
    try:
        return args.executar(args)
    except EntradaInvalida as exc:
        sys.exit(str(exc))
