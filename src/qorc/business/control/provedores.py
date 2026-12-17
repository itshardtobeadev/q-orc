"""Contratos para descoberta, submissão e consulta em provedores quânticos."""

import re
from dataclasses import dataclass
from enum import StrEnum
from threading import Lock
from typing import Protocol

from qorc.business.model.workflow import DefinicaoTarefa

_IDENTIFICADOR = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")


class TipoDispositivo(StrEnum):
    SIMULADOR = "SIMULADOR"
    FISICO = "FISICO"


class EstadoExecucao(StrEnum):
    PENDENTE = "PENDENTE"
    EM_EXECUCAO = "EM_EXECUCAO"
    CONCLUIDA = "CONCLUIDA"
    FALHOU = "FALHOU"
    INTERROMPIDA = "INTERROMPIDA"


class ErroProvedor(RuntimeError):
    """Falha na interoperabilidade ou na execução do provedor."""


class FalhaComunicacao(ErroProvedor):
    """Falha transitória. A submissão pode ter sido recebida pelo provedor."""


class ExecucaoRecusada(ErroProvedor):
    """Rejeição definitiva da solicitação pelo provedor."""


@dataclass(frozen=True, slots=True)
class Dispositivo:
    id: str
    provedor_id: str
    tipo: TipoDispositivo
    qubits: int
    max_shots: int
    disponivel: bool = True
    pendentes: int = 0
    portas: tuple[str, ...] = ()
    min_shots: int = 1

    def __post_init__(self):
        _validar_identificador(self.id)
        _validar_identificador(self.provedor_id)
        if not isinstance(self.tipo, TipoDispositivo):
            raise ValueError("tipo de dispositivo inválido")
        if (
            type(self.qubits) is not int
            or type(self.max_shots) is not int
            or self.qubits < 1
            or type(self.min_shots) is not int
            or not 1 <= self.min_shots <= self.max_shots
            or type(self.disponivel) is not bool
            or type(self.pendentes) is not int
            or self.pendentes < 0
        ):
            raise ValueError("capacidade ou disponibilidade inválida")
        portas = tuple(self.portas)
        if any(not isinstance(porta, str) or not porta for porta in portas):
            raise ValueError("portas inválidas")
        object.__setattr__(self, "portas", portas)

    @property
    def nome(self) -> str:
        return f"{self.provedor_id}/{self.id}"


@dataclass(frozen=True, slots=True)
class ExecucaoRemota:
    estado: EstadoExecucao
    contagens: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        if not isinstance(self.estado, EstadoExecucao):
            raise ValueError("estado de execução inválido")
        contagens = tuple(tuple(par) for par in self.contagens)
        if any(
            len(par) != 2
            or not isinstance(par[0], str)
            or not par[0]
            or set(par[0]) - {"0", "1"}
            or type(par[1]) is not int
            or par[1] < 0
            for par in contagens
        ):
            raise ValueError("contagens inválidas")
        if bool(contagens) != (self.estado == EstadoExecucao.CONCLUIDA) or len(
            {bits for bits, _ in contagens}
        ) != len(contagens):
            raise ValueError("resultado incompatível com o estado de execução")
        object.__setattr__(self, "contagens", tuple(sorted(contagens)))


class ProvedorExecucao(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def idempotente(self) -> bool: ...

    def listar_dispositivos(self) -> tuple[Dispositivo, ...]: ...

    def compativel(self, dispositivo: Dispositivo, tarefa: DefinicaoTarefa) -> bool: ...

    def submeter(
        self, dispositivo: Dispositivo, tarefa: DefinicaoTarefa, chave: str
    ) -> str: ...

    def consultar(self, execucao_id: str) -> ExecucaoRemota: ...


class RegistroProvedores:
    def __init__(self, provedores=()):
        self._provedores: dict[str, ProvedorExecucao] = {}
        self._trava = Lock()
        for provedor in provedores:
            self.registrar(provedor)

    def registrar(self, provedor: ProvedorExecucao) -> None:
        identificador = provedor.id
        _validar_identificador(identificador)
        with self._trava:
            if identificador in self._provedores:
                raise ValueError("provedor já registrado")
            self._provedores[identificador] = provedor

    def obter(self, identificador: str) -> ProvedorExecucao:
        with self._trava:
            try:
                return self._provedores[identificador]
            except KeyError:
                raise ExecucaoRecusada("provedor não registrado") from None

    def listar(self) -> tuple[ProvedorExecucao, ...]:
        with self._trava:
            return tuple(self._provedores.values())

    def descobrir(self) -> tuple[Dispositivo, ...]:
        dispositivos = []
        for provedor in self.listar():
            try:
                recursos = tuple(provedor.listar_dispositivos())
            except ErroProvedor:
                continue
            nomes = {recurso.id for recurso in recursos}
            if len(nomes) != len(recursos) or any(
                recurso.provedor_id != provedor.id for recurso in recursos
            ):
                continue
            dispositivos.extend(recursos)
        return tuple(dispositivos)


def _validar_identificador(valor: str) -> None:
    if not isinstance(valor, str) or not _IDENTIFICADOR.fullmatch(valor):
        raise ValueError("identificador de recurso inválido")
