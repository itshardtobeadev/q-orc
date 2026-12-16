from datetime import date, datetime, timezone

import pytest

from qorc.business.control.relatorios import (
    ConfiguracaoRelatorios,
    ControleRelatorios,
    FormatoRelatorioInvalido,
    GeradorRelatorioAcessos,
)
from qorc.business.model.evento_acesso import AcaoAcesso, EventoAcesso
from qorc.business.model.relatorio_acesso import PeriodoAcessos
from qorc.infra.diagnostico import AdapterLogging


class Gerador(GeradorRelatorioAcessos):
    def renderizar(self, resumo):
        self.resumo = resumo
        return b"documento"


class Repositorio:
    def __init__(self, eventos=()):
        self.eventos, self.chamadas = eventos, []

    def listar_no_periodo(self, inicio, fim):
        self.chamadas.append((inicio, fim))
        return self.eventos


class Diagnostico:
    def __init__(self):
        self.chamadas = 0

    def relatorio_gerado(self):
        self.chamadas += 1


def evento(ok, usuario):
    return EventoAcesso(
        datetime(2025, 1, 2, tzinfo=timezone.utc), AcaoAcesso.AUTENTICACAO, ok, usuario
    )


def setup(eventos=(), autorizador=None):
    gerador, repo, diag = Gerador(), Repositorio(eventos), Diagnostico()
    controle = ControleRelatorios(
        repo,
        autorizador or (lambda _token: None),
        ConfiguracaoRelatorios({"html": gerador}, diag),
    )
    return controle, repo, gerador, diag


def test_agrega_aceitas_rejeitadas_e_usuarios_distintos_e_janela_utc():
    periodo = PeriodoAcessos(date(2025, 1, 1), date(2025, 1, 3))
    controle, repo, gerador, diag = setup(
        [
            evento(True, "a"),
            evento(True, "a"),
            evento(True, "b"),
            evento(False, "a"),
            evento(False, None),
        ]
    )
    assert controle.gerar_relatorio("admin", periodo, "html") == b"documento"
    assert (
        gerador.resumo.aceitas,
        gerador.resumo.rejeitadas,
        gerador.resumo.usuarios_distintos,
    ) == (3, 2, 2)
    assert repo.chamadas == [(periodo.inicio_utc, periodo.fim_utc)]
    assert periodo.inicio_utc == datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert periodo.fim_utc == datetime(2025, 1, 3, tzinfo=timezone.utc)
    assert diag.chamadas == 1


@pytest.mark.parametrize(
    "inicio,fim",
    [
        (date(2025, 1, 1), date(2025, 1, 1)),
        (date(2025, 1, 2), date(2025, 1, 1)),
        (datetime.now(), date(2025, 1, 2)),
    ],
)
def test_periodo_invalido(inicio, fim):
    with pytest.raises(ValueError):
        PeriodoAcessos(inicio, fim)


def test_recusa_nao_autorizado_antes_de_consultar():
    def negar(_):
        raise PermissionError

    controle, repo, _, diag = setup([evento(True, "a")], negar)
    with pytest.raises(PermissionError):
        controle.gerar_relatorio(
            "x", PeriodoAcessos(date(2025, 1, 1), date(2025, 1, 2)), "inexistente"
        )
    assert repo.chamadas == []
    assert diag.chamadas == 0


def test_formato_e_periodo_invalidos_nao_leem():
    controle, repo, _, diag = setup()
    periodo = PeriodoAcessos(date(2025, 1, 1), date(2025, 1, 2))
    with pytest.raises(FormatoRelatorioInvalido):
        controle.gerar_relatorio("a", periodo, "pdf")
    with pytest.raises(ValueError):
        controle.gerar_relatorio("a", None, "html")
    assert repo.chamadas == [] and diag.chamadas == 0


def test_diagnostico_nao_chamado_quando_renderizacao_falha():
    class Falha(GeradorRelatorioAcessos):
        def renderizar(self, resumo):
            raise RuntimeError

    repo, diag = Repositorio(), Diagnostico()
    controle = ControleRelatorios(
        repo, lambda _: None, ConfiguracaoRelatorios({"x": Falha()}, diag)
    )
    with pytest.raises(RuntimeError):
        controle.gerar_relatorio(
            "x", PeriodoAcessos(date(2025, 1, 1), date(2025, 1, 2)), "x"
        )
    assert diag.chamadas == 0


def test_adapter_logging_usa_logger_injetado():
    class Logger:
        def __init__(self):
            self.registros = []

        def info(self, mensagem):
            self.registros.append(mensagem)

    logger = Logger()
    AdapterLogging(logger).relatorio_gerado()
    assert logger.registros == ["Relatório de acessos gerado"]


def deve_gerar_relatorio_quando_diagnostico_nao_foi_configurado():
    periodo = PeriodoAcessos(date(2025, 1, 1), date(2025, 1, 2))
    controle = ControleRelatorios(
        Repositorio(), lambda _: None, ConfiguracaoRelatorios({"html": Gerador()}, None)
    )

    assert controle.gerar_relatorio("admin", periodo, "html") == b"documento"


def deve_manter_formatos_configurados_na_composicao():
    periodo = PeriodoAcessos(date(2025, 1, 1), date(2025, 1, 2))
    registro = {"html": Gerador()}
    controle = ControleRelatorios(
        Repositorio(), lambda _: None, ConfiguracaoRelatorios(registro, Diagnostico())
    )
    registro.clear()

    assert controle.gerar_relatorio("admin", periodo, "html") == b"documento"
