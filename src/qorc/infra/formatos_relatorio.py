"""Renderizadores de relatórios de estatísticas de acesso."""

from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from qorc.business.control.relatorios import GeradorRelatorioAcessos


def _conteudo(resumo):
    return (
        (
            "Período UTC (início inclusivo, fim exclusivo)",
            f"{resumo.periodo.inicio} – {resumo.periodo.fim}",
        ),
        ("Autenticações aceitas", resumo.aceitas),
        ("Autenticações rejeitadas", resumo.rejeitadas),
        ("Contas distintas autenticadas", resumo.usuarios_distintos),
    )


class RelatorioHTML(GeradorRelatorioAcessos):
    """Produz um relatório HTML5 autônomo em UTF-8."""

    def renderizar(self, resumo) -> bytes:
        linhas = "\n".join(
            f'      <tr><th scope="row">{escape(str(rotulo))}</th><td>{escape(str(valor))}</td></tr>'
            for rotulo, valor in _conteudo(resumo)
        )
        html = (
            '<!DOCTYPE html>\n<html lang="pt-BR">\n<head>\n'
            '  <meta charset="utf-8">\n'
            '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "  <title>Relatório de acessos</title>\n</head>\n<body>\n"
            "  <main>\n    <h1>Relatório de acessos</h1>\n"
            f"    <table>\n      <tbody>\n{linhas}\n      </tbody>\n    </table>\n"
            "  </main>\n</body>\n</html>\n"
        )
        return html.encode("utf-8")


class RelatorioPDF(GeradorRelatorioAcessos):
    """Produz PDF pesquisável sem carregar fontes ou recursos externos."""

    def renderizar(self, resumo) -> bytes:
        saida = BytesIO()
        documento = SimpleDocTemplate(saida, pagesize=A4, title="Relatório de acessos")
        estilos = getSampleStyleSheet()
        titulo = ParagraphStyle(
            "TituloRelatorio", parent=estilos["Title"], alignment=TA_CENTER
        )
        linhas = [
            [
                Paragraph(escape(str(rotulo)), estilos["BodyText"]),
                Paragraph(escape(str(valor)), estilos["BodyText"]),
            ]
            for rotulo, valor in _conteudo(resumo)
        ]
        tabela = Table(linhas, colWidths=(330, 180), hAlign="LEFT")
        tabela.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#8a98a8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        documento.build(
            [Paragraph("Relatório de acessos", titulo), Spacer(1, 18), tabela]
        )
        return saida.getvalue()
