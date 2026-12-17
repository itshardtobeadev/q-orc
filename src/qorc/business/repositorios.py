"""Portas de persistência e composição das famílias de repositórios."""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from qorc.business.model.evento_acesso import EventoAcesso
from qorc.business.model.job import Job
from qorc.business.model.usuario import Usuario
from qorc.business.model.workflow import AlteracaoWorkflow, Workflow


class RepositorioUsuarios(Protocol):
    def obter_todos(self) -> tuple[Usuario, ...]: ...
    def buscar_por_login(self, login: str) -> Usuario | None: ...
    def adicionar(self, usuario: Usuario) -> None: ...
    def inicializar_administrador(self, usuario: Usuario) -> None: ...


class RepositorioWorkflows(Protocol):
    def adicionar(self, workflow: Workflow) -> None: ...
    def buscar(self, proprietario_id: str, workflow_id: str) -> Workflow: ...
    def listar(self, proprietario_id: str) -> tuple[Workflow, ...]: ...
    def contar(self, proprietario_id: str) -> int: ...
    def atualizar(
        self, proprietario_id: str, workflow_id: str, alteracao: AlteracaoWorkflow
    ) -> Workflow: ...
    def excluir(
        self, proprietario_id: str, workflow_id: str, versao_esperada: int
    ) -> None: ...
    def desfazer(
        self, proprietario_id: str, workflow_id: str, versao_esperada: int
    ) -> Workflow: ...


class RepositorioEventosAcesso(Protocol):
    def registrar_evento(self, evento: EventoAcesso) -> None: ...

    def listar_no_periodo(
        self, inicio_utc: datetime, fim_utc: datetime
    ) -> tuple[EventoAcesso, ...]:
        """Lista eventos no intervalo UTC [início, fim)."""
        ...


class JobIndisponivel(LookupError):
    """Job ausente ou fora do escopo do titular."""


class ConflitoRevisaoJob(ValueError):
    """A revisão corrente diverge da revisão esperada."""


class ConflitoIdempotenciaJob(ValueError):
    """A chave idempotente foi reutilizada para outro payload."""


class RepositorioJobs(Protocol):
    def adicionar(self, job: Job) -> None: ...
    def salvar(self, job: Job) -> Job: ...
    def buscar(self, proprietario_id: str, job_id: str) -> Job: ...
    def listar(self, proprietario_id: str) -> tuple[Job, ...]: ...
    def guardar_execucao(
        self, aguardar: bool = True
    ) -> AbstractContextManager[bool]: ...


@dataclass(frozen=True, slots=True)
class Repositorios:
    usuarios: RepositorioUsuarios
    workflows: RepositorioWorkflows
    eventos: RepositorioEventosAcesso
    jobs: RepositorioJobs | None = None


class FabricaRepositorios(Protocol):
    def criar(self) -> Repositorios: ...
