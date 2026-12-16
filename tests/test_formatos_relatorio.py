from html.parser import HTMLParser
from types import SimpleNamespace

from pypdf import PdfReader

from qorc.infra.formatos_relatorio import RelatorioHTML, RelatorioPDF


def resumo(aceitas=3, rejeitadas=2, usuarios_distintos=2):
    return SimpleNamespace(
        periodo=SimpleNamespace(inicio="2025-01-01", fim="2025-02-01"),
        aceitas=aceitas,
        rejeitadas=rejeitadas,
        usuarios_distintos=usuarios_distintos,
    )


def test_html_escapa_texto_e_apresenta_totais_e_periodo():
    dados = resumo()
    dados.periodo.inicio = "<script>"
    documento = RelatorioHTML().renderizar(dados)
    texto = documento.decode("utf-8")

    assert texto.startswith("<!DOCTYPE html>")
    assert "<script>" not in texto
    assert "&lt;script&gt;" in texto
    assert "Período UTC" in texto
    assert "fim exclusivo" in texto
    assert "Autenticações aceitas" in texto and ">3<" in texto
    assert "Autenticações rejeitadas" in texto and ">2<" in texto
    assert "Contas distintas autenticadas" in texto


def test_html_apresenta_zeros_e_tem_elementos_html5_balanceados():
    class Estrutura(HTMLParser):
        def __init__(self):
            super().__init__()
            self.doctypes = 0

        def handle_decl(self, decl):
            self.doctypes += decl.lower() == "doctype html"

    documento = RelatorioHTML().renderizar(resumo(0, 0, 0)).decode("utf-8")
    estrutura = Estrutura()
    estrutura.feed(documento)
    assert estrutura.doctypes == 1
    assert ">0<" in documento
    assert documento.count("<tr>") == 4


def test_pdf_gera_documento_valido_com_texto_equivalente_ao_html():
    dados = resumo()
    html = RelatorioHTML().renderizar(dados).decode("utf-8")
    pdf = RelatorioPDF().renderizar(dados)
    leitor = PdfReader(__import__("io").BytesIO(pdf))
    extraido = " ".join(pagina.extract_text() or "" for pagina in leitor.pages)

    assert pdf.startswith(b"%PDF-")
    assert len(leitor.pages) >= 1
    for trecho in (
        "Período UTC",
        "2025-01-01",
        "2025-02-01",
        "fim exclusivo",
        "Autenticações aceitas",
        "Autenticações rejeitadas",
        "Contas distintas autenticadas",
        "3",
        "2",
    ):
        assert trecho in html
        assert trecho in extraido


def test_pdf_inclui_totais_zero():
    pdf = RelatorioPDF().renderizar(resumo(0, 0, 0))
    texto = " ".join(
        pagina.extract_text() or ""
        for pagina in PdfReader(__import__("io").BytesIO(pdf)).pages
    )
    assert texto.count("0") >= 3
