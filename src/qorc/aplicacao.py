"""Composição pública da aplicação q-orc."""

from collections.abc import Mapping

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.fachada import ControlesAplicacao, FacadeSingletonController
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
