"""Fábricas das famílias de repositórios disponíveis."""

from pathlib import Path

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.repositorios import Repositorios
from qorc.infra.criptografia_workflow import CodificadorWorkflow
from qorc.infra.eventos_ram import ColecaoEventosRAM
from qorc.infra.eventos_sqlite import ColecaoEventosSQLite
from qorc.infra.jobs_ram import ColecaoJobsRAM
from qorc.infra.jobs_sqlite import ColecaoJobsSQLite
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite
from qorc.infra.workflows_ram import ColecaoWorkflowsRAM
from qorc.infra.workflows_sqlite import ColecaoWorkflowsSQLite


class FabricaRepositoriosRAM:
    def criar(self) -> Repositorios:
        eventos = ColecaoEventosRAM()
        usuarios = ColecaoUsuariosRAM(eventos)
        return Repositorios(usuarios, ColecaoWorkflowsRAM(), eventos, ColecaoJobsRAM())


class FabricaRepositoriosSQLite:
    def __init__(self, caminho, chave):
        try:
            self._caminho = Path(caminho).absolute()
        except (OSError, TypeError, ValueError) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro
        self._chave = chave

    def criar(self) -> Repositorios:
        eventos = ColecaoEventosSQLite(self._caminho)
        usuarios = ColecaoUsuariosSQLite(self._caminho, eventos)
        codificador = CodificadorWorkflow(self._chave)
        return Repositorios(
            usuarios,
            ColecaoWorkflowsSQLite(self._caminho, codificador),
            eventos,
            ColecaoJobsSQLite(self._caminho, codificador),
        )
