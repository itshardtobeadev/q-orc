"""Composição pública da aplicação q-orc."""

from collections.abc import Mapping

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.control.fachada import ControlesAplicacao, FacadeSingletonController
from qorc.business.control.jobs import AcessoJobs, ControleJobs
from qorc.business.control.relatorios import (
    ConfiguracaoRelatorios,
    ControleRelatorios,
    DiagnosticoRelatorios,
    GeradorRelatorioAcessos,
)
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.control.workflows import ControleWorkflows
from qorc.business.repositorios import FabricaRepositorios


def compor_aplicacao(
    fabrica: FabricaRepositorios,
    geradores: Mapping[str, GeradorRelatorioAcessos],
    diagnostico: DiagnosticoRelatorios | None = None,
) -> FacadeSingletonController:
    """Compõe uma fachada; a fábrica escolhe e mantém persistência da aplicação."""
    repositorios = fabrica.criar()
    autenticacao = ControleAutenticacao(
        repositorios.usuarios.buscar_por_login,
        repositorios.eventos.registrar_evento,
    )
    usuarios = ControleUsuarios(
        repositorios.usuarios, autenticacao.exigir_administrador
    )
    workflows = ControleWorkflows(
        repositorios.workflows, autenticacao.exigir_identidade
    )
    configuracao = ConfiguracaoRelatorios(geradores, diagnostico)
    relatorios = ControleRelatorios(
        repositorios.eventos, autenticacao.exigir_administrador, configuracao
    )
    controles = ControlesAplicacao(autenticacao, usuarios, workflows, relatorios)
    return FacadeSingletonController.compor_controles(controles)


def compor_orquestracao(
    fabrica: FabricaRepositorios,
    execucao: ConfiguracaoExecucao,
    relatorios: ConfiguracaoRelatorios,
) -> FacadeSingletonController:
    """Compõe a fachada com execução de workflows e persistência de jobs."""
    repositorios = fabrica.criar()
    autenticacao = ControleAutenticacao(
        repositorios.usuarios.buscar_por_login,
        repositorios.eventos.registrar_evento,
    )
    usuarios = ControleUsuarios(
        repositorios.usuarios, autenticacao.exigir_administrador
    )
    workflows = ControleWorkflows(
        repositorios.workflows, autenticacao.exigir_identidade
    )
    relatorios_controle = ControleRelatorios(
        repositorios.eventos, autenticacao.exigir_administrador, relatorios
    )
    jobs_repositorio = getattr(repositorios, "jobs", None)
    jobs = (
        ControleJobs(
            jobs_repositorio,
            AcessoJobs(
                workflows.consultar_workflow,
                autenticacao.exigir_identidade,
                autenticacao.exigir_administrador,
            ),
            execucao,
        )
        if jobs_repositorio is not None
        else None
    )
    controles = ControlesAplicacao(
        autenticacao, usuarios, workflows, relatorios_controle, jobs
    )
    return FacadeSingletonController.compor_controles(controles)
