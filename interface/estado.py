"""Estado da sessão, tipado. Único módulo que toca `st.session_state`.

Por que existe: o Streamlit apaga o estado de um widget quando a página que o
desenha deixa de ser exibida. Sem isto, ir de "Gerar metadados" para
"Explorar resultado" e voltar esvaziaria os uploads e as opções. Aqui ficam
os ARQUIVOS (bytes) e as ESCOLHAS, fora dos widgets; os widgets são semeados
a partir deles a cada execução (`ligar`).
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from functools import cached_property

import streamlit as st

from censo_etl.analise.revisao import Rejeicao
from censo_etl.servico import ResultadoApp

MODO_ZIP = "ZIP oficial do INEP"
MODO_ARQUIVOS = "Arquivos separados"
_CHAVE = "etl"


@dataclass
class ArquivoEnviado:
    """Um arquivo enviado pelo usuário, guardado em bytes na sessão."""
    nome: str
    dados: bytes

    @property
    def size(self) -> int:          # mesmo nome do UploadedFile (servico.assinatura)
        return len(self.dados)

    @property
    def name(self) -> str:
        return self.nome

    def arquivo(self) -> io.BytesIO:
        """File-like com `.name`, para o zipfile e o openpyxl."""
        buffer = io.BytesIO(self.dados)
        buffer.name = self.nome
        return buffer

    @cached_property
    def impressao(self) -> str:
        """SHA-256 (16 hex) do nome e do conteúdo, calculado uma vez (o zip tem dezenas de MB)."""
        return hashlib.sha256(self.nome.encode("utf-8") + b"\0" + self.dados).hexdigest()[:16]

    @classmethod
    def de_upload(cls, upload) -> ArquivoEnviado:
        return cls(upload.name, bytes(upload.getbuffer()))


@dataclass
class Sessao:
    """Tudo o que a sessão guarda: insumos, opções, resultado e revisão."""
    # Insumos
    modo: str = MODO_ZIP
    zip: ArquivoEnviado | None = None
    dicionario: ArquivoEnviado | None = None
    caderno: ArquivoEnviado | None = None
    questionarios: list[ArquivoEnviado] = field(default_factory=list)
    usar_caderno: bool = True
    usar_questionarios: bool = True
    perfil: ArquivoEnviado | None = None
    perfil_origem: str = ""                    # "upload" ou "assistente"
    # Opções
    tabelas: list[str] | None = None
    gerar_html: bool = True
    incluir_questionarios: bool = True
    # Grava tudo o que o dicionário traz (D18); na Educação Superior, sempre.
    saida_completa: bool = False
    # Resultado
    resultado: ResultadoApp | None = None
    assinatura: tuple | None = None
    ano: str | None = None
    tabelas_processadas: list[str] = field(default_factory=list)
    # Revisão de casamentos
    rejeicoes: set[Rejeicao] = field(default_factory=set)
    rejeicoes_aplicadas: set[Rejeicao] = field(default_factory=set)
    # Muda a chave dos uploaders para esvaziá-los ("Trocar arquivo").
    versao_upload: int = 0
    # Ajuda → Documentação para desenvolvedores: o guia aberto.
    guia_dev: str = "README.md"

    @property
    def uploads(self) -> list[ArquivoEnviado]:
        if self.modo == MODO_ZIP:
            return [a for a in (self.zip, self.perfil) if a]
        caderno = self.caderno if self.usar_caderno else None
        questionarios = self.questionarios if self.usar_questionarios else []
        return [a for a in (self.dicionario, caderno, *questionarios, self.perfil) if a]

    def limpar_insumos(self) -> None:
        self.zip = self.dicionario = self.caderno = None
        self.questionarios = []
        self.versao_upload += 1
        self.descartar_resultado()

    def descartar_resultado(self) -> None:
        self.resultado = None
        self.assinatura = None
        self.rejeicoes = set()
        self.rejeicoes_aplicadas = set()


def sessao() -> Sessao:
    """A `Sessao` desta sessão do navegador (criada na primeira chamada)."""
    if _CHAVE not in st.session_state:
        st.session_state[_CHAVE] = Sessao()
    return st.session_state[_CHAVE]


def ligar(campo: str, widget, rotulo: str, **kwargs):
    """Desenha `widget(rotulo, key=...)` com o valor guardado em `Sessao.campo`
    e guarda de volta o que o usuário escolher."""
    s = sessao()
    chave = f"w_{campo}"
    if chave not in st.session_state:
        st.session_state[chave] = getattr(s, campo)
    valor = widget(rotulo, key=chave, **kwargs)
    setattr(s, campo, valor)
    return valor
