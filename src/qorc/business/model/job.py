"""Modelos imutáveis de execução de workflows."""

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from enum import Enum
from types import MappingProxyType
from uuid import uuid4

from qorc.business.model.workflow import Workflow


class EstadoJob(str, Enum):
    PENDENTE = "PENDENTE"
    EM_EXECUCAO = "EM_EXECUCAO"
    CONCLUIDO = "CONCLUIDO"
    FALHOU = "FALHOU"
    INTERROMPIDO = "INTERROMPIDO"

    @property
    def nome(self):
        return self.value


def estado_por_nome(nome):
    return _ESTADOS[EstadoJob(nome).value]


class Estado:
    __slots__ = ()
    nome = ""
    rotulo = None
    permitidos = ()

    def transicionar(self, job, estado, *, resultado=None, falha=None):
        if (
            estado.rotulo == job.estado.rotulo
            and resultado is not None
            and self.rotulo == EstadoJob.EM_EXECUCAO
        ):
            resultados = job.resultados + (resultado,)
            return replace(
                job,
                resultados=resultados,
                atualizado_em=datetime.now(timezone.utc),
                revisao=job.revisao + 1,
                tarefa_ativa=None,
            )
        if estado.rotulo not in self.permitidos:
            raise ValueError(f"transição inválida: {self.nome} -> {estado.nome}")
        resultados = job.resultados + ((resultado,) if resultado is not None else ())
        return replace(
            job,
            estado=estado,
            resultados=resultados,
            falha=falha,
            atualizado_em=datetime.now(timezone.utc),
            revisao=job.revisao + 1,
        )


class Pendente(Estado):
    __slots__ = ()
    nome, rotulo, permitidos = (
        "PENDENTE",
        EstadoJob.PENDENTE,
        (EstadoJob.EM_EXECUCAO, EstadoJob.FALHOU, EstadoJob.INTERROMPIDO),
    )


class EmExecucao(Estado):
    __slots__ = ()
    nome, rotulo, permitidos = (
        "EM_EXECUCAO",
        EstadoJob.EM_EXECUCAO,
        (EstadoJob.CONCLUIDO, EstadoJob.FALHOU, EstadoJob.INTERROMPIDO),
    )


class Concluido(Estado):
    __slots__ = ()
    nome, rotulo = "CONCLUIDO", EstadoJob.CONCLUIDO


class Falhou(Estado):
    __slots__ = ()
    nome, rotulo = "FALHOU", EstadoJob.FALHOU


class Interrompido(Estado):
    __slots__ = ()
    nome, rotulo = "INTERROMPIDO", EstadoJob.INTERROMPIDO


_ESTADOS = {
    c.nome: c() for c in (Pendente, EmExecucao, Concluido, Falhou, Interrompido)
}


@dataclass(frozen=True, slots=True)
class TarefaEmExecucao:
    tarefa_id: str
    backend: str | None = None
    execucao_id: str | None = None
    submissao_iniciada: bool = False


@dataclass(frozen=True, slots=True)
class ResultadoTarefa:
    tarefa_id: str
    backend: str
    execucao_id: str | None
    shots: int
    contagens: tuple[tuple[str, int], ...]

    def __post_init__(self):
        if not isinstance(self.contagens, (tuple, list)):
            raise ValueError("contagens inválidas")
        try:
            contagens = tuple(tuple(item) for item in self.contagens)
        except TypeError:
            raise ValueError("contagens inválidas") from None
        if any(len(item) != 2 for item in contagens):
            raise ValueError("contagens inválidas")
        if not isinstance(self.tarefa_id, str) or not self.tarefa_id.strip():
            raise ValueError("tarefa inválida")
        if not isinstance(self.backend, str) or not self.backend.strip():
            raise ValueError("backend inválido")
        if self.execucao_id is not None and not isinstance(self.execucao_id, str):
            raise ValueError("identificador de execução inválido")
        if type(self.shots) is not int or self.shots <= 0:
            raise ValueError("shots inválido")
        if any(
            not isinstance(k, str)
            or not k
            or set(k) - {"0", "1"}
            or type(v) is not int
            or v < 0
            for k, v in contagens
        ):
            raise ValueError("contagens inválidas")
        if (
            len({k for k, _ in contagens}) != len(contagens)
            or sum(v for _, v in contagens) != self.shots
        ):
            raise ValueError("contagens devem ser únicas e somar shots")
        object.__setattr__(self, "contagens", contagens)


@dataclass(frozen=True, slots=True)
class Job:
    workflow: Workflow = field(repr=False)
    id: str = field(default_factory=lambda: str(uuid4()), repr=False)
    estado: Estado = field(default_factory=lambda: estado_por_nome("PENDENTE"))
    resultados: tuple[ResultadoTarefa, ...] = field(default=(), repr=False)
    falha: str | None = field(default=None, repr=False)
    criado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    atualizado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    revisao: int = 0
    tarefa_ativa: TarefaEmExecucao | None = None
    chave_idempotencia: str | None = field(default=None, repr=False)
    fingerprint: str | None = field(default=None, repr=False)
    remoto: bool = field(default=False, repr=False)

    @property
    def proprietario_id(self):
        return self.workflow.proprietario_id

    @property
    def estados_tarefas(self):
        estados = {t.id: "PENDENTE" for t in self.workflow.definicao.tarefas}
        for resultado in self.resultados:
            estados[resultado.tarefa_id] = "CONCLUIDA"
        if self.tarefa_ativa is not None:
            estados[self.tarefa_ativa.tarefa_id] = (
                "FALHOU"
                if self.estado.nome == "FALHOU"
                else "INTERROMPIDA"
                if self.estado.nome == "INTERROMPIDO"
                else "EM_EXECUCAO"
            )
        return MappingProxyType(estados)

    @property
    def tarefa_id(self):
        return self.tarefa_ativa.tarefa_id if self.tarefa_ativa else None

    @property
    def backend(self):
        return self.tarefa_ativa.backend if self.tarefa_ativa else None

    @property
    def execucao_id(self):
        return self.tarefa_ativa.execucao_id if self.tarefa_ativa else None

    def atualizar_tarefa(self, tarefa_ativa):
        if self.estado.rotulo != EstadoJob.EM_EXECUCAO:
            raise ValueError("job não está em execução")
        return replace(
            self,
            tarefa_ativa=tarefa_ativa,
            atualizado_em=datetime.now(timezone.utc),
            revisao=self.revisao + 1,
        )

    def transicionar(self, estado, *, resultado=None, falha=None):
        if isinstance(estado, EstadoJob):
            estado = estado_por_nome(estado.nome)
        return self.estado.transicionar(self, estado, resultado=resultado, falha=falha)

    def __post_init__(self):
        if not isinstance(self.workflow, Workflow):
            raise ValueError("snapshot workflow inválido")
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("identificador de job inválido")
        try:
            self.id.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("identificador de job inválido") from None
        if type(self.revisao) is not int or self.revisao < 0:
            raise ValueError("revisão de job inválida")
        if type(self.estado) not in (
            Pendente,
            EmExecucao,
            Concluido,
            Falhou,
            Interrompido,
        ):
            raise ValueError("estado de job inválido")
        object.__setattr__(self, "estado", _ESTADOS[self.estado.nome])
        if not isinstance(self.resultados, (list, tuple)) or any(
            not isinstance(resultado, ResultadoTarefa) for resultado in self.resultados
        ):
            raise ValueError("resultados de job inválidos")
        object.__setattr__(self, "resultados", tuple(self.resultados))
