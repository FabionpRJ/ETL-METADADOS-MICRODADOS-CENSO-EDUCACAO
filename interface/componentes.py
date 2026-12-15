"""Peças de interface reutilizadas pelas telas."""
from __future__ import annotations

import logging
from pathlib import Path

import streamlit as st

from censo_etl.analise.reconhecimento import ABA, Reconhecimento

LOG_MAX = 50   # linhas visíveis na janela de log

_CAMADA = {"nome": "pelo nome", "conteudo": "pelo conteúdo", "unico": "único do tipo"}


def _confianca(item) -> str:
    """Como a decisão foi tomada, e se foi "por pouco" (perto do limiar)."""
    if item.pontos is None:
        return _CAMADA.get(item.camada, "")
    texto = f"{item.pontos:.2f}"
    if item.limiar is not None:
        texto += f" (mín. {item.limiar:.2f})"
        if item.folga is not None and 0 <= item.folga < 0.1:
            texto += " ⚠ por pouco"
    return f"{_CAMADA.get(item.camada, '')} · {texto}"


def mostrar_reconhecimento(rec: Reconhecimento, *, expandido: bool | None = None) -> None:
    """O que o pacote trouxe, o que cada coisa virou e o que ficou de fora."""
    for alerta in rec.alertas:
        st.warning(alerta)
    if novas := rec.tabelas_novas:
        st.warning("Tabela(s) nova(s), sem correspondente conhecido: "
                   + ", ".join(f"**{i.destino}** (aba `{i.nome}`)" for i in novas)
                   + ". Elas geram JSON, mas sem questionário nem seções do Caderno associados. "
                   "O **Assistente de nova edição** ajuda a decidir o que elas são.")
    usados = len(rec.itens) - len(rec.ignorados)
    rotulo = (f"Reconhecimento do pacote: {usados} usado(s), {len(rec.ignorados)} ignorado(s)"
              + (f" · edição {rec.ano}" if rec.ano else ""))
    with st.expander(rotulo, expanded=bool(rec.alertas or novas) if expandido is None else expandido):
        st.dataframe(
            [{"Usado": "✅" if i.usado else "—",
              "Arquivo ou aba": i.nome if i.tipo == ABA else Path(i.nome).name,
              "Virou": i.destino, "Motivo": i.motivo, "Confiança": _confianca(i), "Tipo": i.tipo}
             for i in rec.itens],
            hide_index=True, width="stretch",
            column_config={
                "Usado": st.column_config.TextColumn(width=55),
                "Arquivo ou aba": st.column_config.TextColumn(width="medium"),
                "Virou": st.column_config.TextColumn(width="small"),
                "Motivo": st.column_config.TextColumn(width="large"),
                "Confiança": st.column_config.TextColumn(
                    width="small", help="Pontuação do reconhecimento pelo nome e o mínimo exigido. "
                                        "Perto do mínimo, confira se a decisão está certa."),
            })
        for nota in rec.notas:
            st.caption(nota)


def painel_cobertura(tem_caderno: bool, tem_questionarios: bool, *, material_tem_caderno: bool = True,
                     material: str = "Censo Escolar") -> None:
    """Antes de processar: quais campos a seleção atual preenche. Sem Caderno no
    material (`material_tem_caderno` falso), os campos dele não se aplicam."""
    def item(ok: bool, texto: str, fonte: str) -> str:
        return f"- {'✅' if ok else '❌'} {texto} — *{fonte}*" + ("" if ok else " — **ficará vazio**")

    caderno = (item(tem_caderno, "conceitos e definições (`var_concept`)", "Caderno de Conceitos")
               if material_tem_caderno else
               f"- ➖ conceitos e definições (`var_concept`) — *não se aplica: o {material} não publica "
               "Caderno de Conceitos*")
    with st.container(border=True):
        st.markdown("**Cobertura de metadados com a seleção atual**")
        st.markdown("\n".join([
            item(True, "nomes, tipos, rótulos e categorias", "dicionário"),
            caderno,
            item(tem_questionarios, "perguntas literais (`var_qstn_qstnlit`)", "questionários"),
        ]))
        st.caption("`case_count` sai **0** em todos os JSONs: o ETL não lê os microdados e portanto "
                   "não conhece o número de linhas de cada tabela.")


class JanelaLog(logging.Handler):
    """Mostra as últimas `LOG_MAX` linhas do log numa caixa de código."""

    def __init__(self, destino) -> None:
        super().__init__()
        self.destino = destino
        self.linhas: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.escrever(self.format(record))

    def escrever(self, texto: str) -> None:
        self.linhas.extend(texto.splitlines() or [""])
        visiveis = self.linhas[-LOG_MAX:]
        omitidas = len(self.linhas) - len(visiveis)
        cabecalho = [f"… ({omitidas} linha(s) anterior(es) omitida(s))"] if omitidas else []
        self.destino.code("\n".join(cabecalho + visiveis), language="text")


_MIME = {".json": "application/json", ".html": "text/html", ".csv": "text/csv", ".zip": "application/zip",
         ".toml": "application/toml"}


def baixar(rotulo: str, dados: bytes, nome: str, *, chave: str | None = None, primario: bool = False,
           icone: str | None = None) -> None:
    """Botão de download que não reexecuta o script (`on_click="ignore"`)."""
    st.download_button(rotulo, data=dados, file_name=nome, mime=_MIME.get(Path(nome).suffix, None),
                       key=chave, on_click="ignore", type="primary" if primario else "secondary",
                       icon=icone)
