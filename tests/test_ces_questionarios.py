"""Leitor dos formulários "MÓDULO" do Censo da Educação Superior
(`leitores/pdf/ces/questionarios.py`): sem numeração, duas colunas de rótulo,
alternativas marcadas por um círculo à esquerda."""
import pytest

from censo_etl.leitores.pdf.ces.questionarios import extrair_questionario, rotulos_de_palavras

_LARGURA = 5.2   # pt por caractere no corpo 10 (Swiss721 dos formulários de 2025)


def _palavras(texto: str, x0: float, top: float, *, size: float = 10.0, fonte: str = "Swiss721BT-Roman",
              largura: float = _LARGURA) -> list[dict]:
    """As palavras de um trecho, uma após a outra, como o pdfplumber as devolve."""
    saida, x = [], x0
    for palavra in texto.split():
        x1 = x + largura * len(palavra)
        saida.append({"text": palavra, "x0": x, "x1": x1, "top": top, "bottom": top + size,
                      "size": size, "fontname": fonte})
        x = x1 + 3
    return saida


def _circulo(x_texto: float, top: float) -> dict:
    """Marcador de alternativa: termina 4 pt antes do texto, 18 × 11 pt."""
    return {"x0": x_texto - 22, "x1": x_texto - 4, "top": top - 1, "bottom": top + 10}


def test_rotulos_em_duas_colunas_sem_alternativas():
    palavras = [
        *_palavras("CENSO DA EDUCAÇÃO SUPERIOR 2025", 167, 55, size=16, fonte="Humanist777BT"),
        *_palavras("DADOS CADASTRAIS", 45, 180, size=12, fonte="Swiss721BT-Bold"),
        *_palavras("ID do Aluno no Inep", 40, 211), *_palavras("CPF do Aluno", 292, 211),
        *_palavras("Sexo do Aluno", 40, 250),
        *_palavras("Masculino", 59, 262), *_palavras("Feminino", 315, 262),
    ]
    marcadores = [_circulo(59, 262), _circulo(315, 262)]
    assert rotulos_de_palavras(palavras, marcadores) == ["ID do Aluno no Inep", "CPF do Aluno", "Sexo do Aluno"]


def test_sem_marcador_a_alternativa_passaria_por_rotulo():
    # Garante que é o marcador, e não a posição, que separa rótulo de alternativa.
    palavras = [*_palavras("Curso Gratuito?", 40, 100), *_palavras("Sim", 59, 112)]
    assert rotulos_de_palavras(palavras, []) == ["Curso Gratuito?", "Sim"]
    assert rotulos_de_palavras(palavras, [_circulo(59, 112)]) == ["Curso Gratuito?"]


def test_texto_sobreposto_cai_fora():
    palavras = [*_palavras("TAutrrinbou t(od on oA ilnugnroe nssoo C*urso)", 40, 100, largura=2.4),
                *_palavras("Código do Curso", 40, 130)]
    assert rotulos_de_palavras(palavras) == ["Código do Curso"]


def test_rotulo_em_duas_linhas_e_juntado():
    palavras = [*_palavras("Vagas Novas Oferecidas", 40, 100),
                *_palavras("Candidatos em Vagas Novas Oferecidas", 292, 100),
                *_palavras("(Por Turno, EAD ou Semipresencial )", 40, 112),
                *_palavras("(Por Turno, EAD ou Semipresencial )", 292, 112)]
    assert rotulos_de_palavras(palavras) == [
        "Vagas Novas Oferecidas (Por Turno, EAD ou Semipresencial )",
        "Candidatos em Vagas Novas Oferecidas (Por Turno, EAD ou Semipresencial )"]


def test_fragmento_solto_cai_fora():
    palavras = [*_palavras("Nome do Curso", 40, 100), *_palavras("oferecidos", 120, 160)]
    assert rotulos_de_palavras(palavras) == ["Nome do Curso"]


def test_titulo_em_caixa_alta_cai_fora():
    palavras = [*_palavras("VÍNCULO DO ALUNO AO CURSO", 40, 100), *_palavras("Código do Polo", 40, 130)]
    assert rotulos_de_palavras(palavras) == ["Código do Polo"]


def test_pdf_ilegivel_devolve_vazio_com_aviso(tmp_path, caplog):
    ruim = tmp_path / "ANEXO II - MÓDULO CURSO 2025.pdf"
    ruim.write_bytes(b"nao e pdf")
    assert extrair_questionario(ruim) == []
    assert "Erro ao ler" in caplog.text


@pytest.mark.insumos
@pytest.mark.lento
def test_formularios_reais(pasta_ces_questionarios):
    esperado = {"IES": "Nome da IES", "CURSO": "Grau Acadêmico", "DOCENTE": "Escolaridade",
                "ALUNO": "Forma de Ingresso/Seleção"}
    for modulo, rotulo in esperado.items():
        pdf = next(pasta_ces_questionarios.glob(f"*MÓDULO {modulo} *.pdf"))
        textos = [q["texto"] for q in extrair_questionario(pdf)]
        assert rotulo in textos, modulo
        assert not any(t in textos for t in ("Sim", "Não", "Masculino", "Bacharelado")), modulo
        assert all(q["numero"] == "" for q in extrair_questionario(pdf))
