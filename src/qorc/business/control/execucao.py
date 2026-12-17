"""Contratos e políticas de seleção e notificação da execução."""

from dataclasses import dataclass
from math import isfinite
from typing import Callable, Protocol

from qorc.business.control.provedores import RegistroProvedores


@dataclass(frozen=True, slots=True)
class SubmissaoTarefa:
    id_externo: str | None
    coletar: Callable[[], tuple[tuple[str, int], ...]]

    def aguardar_resultado(self):
        return tuple(self.coletar())


class BackendExecucao(Protocol):
    @property
    def nome(self) -> str: ...
    def compativel(self, tarefa) -> bool: ...
    def submeter(self, tarefa) -> SubmissaoTarefa: ...


class EstrategiaSelecao(Protocol):
    def escolher(self, tarefa, backends): ...


class ObservadorExecucao(Protocol):
    def __call__(self, evento: object) -> None: ...


class PrimeiroCompativel:
    def escolher(self, tarefa, backends):
        return next(iter(backends), None)


class PreferirBackend:
    def __init__(self, nome, fallback=None):
        self.nome = nome
        self.fallback = fallback or PrimeiroCompativel()

    def escolher(self, tarefa, backends):
        registrado = tuple(backends)
        escolhido = next((b for b in registrado if b.nome == self.nome), None)
        return escolhido or self.fallback.escolher(tarefa, registrado)


@dataclass(frozen=True, slots=True)
class ConfiguracaoExecucao:
    backends: tuple[BackendExecucao, ...] = ()
    estrategia: EstrategiaSelecao = PrimeiroCompativel()
    observadores: tuple[ObservadorExecucao, ...] = ()
    provedores: RegistroProvedores | None = None
    permitir_fisicos: bool = False
    intervalo: float = 1.0
    timeout: float = 900.0

    def __post_init__(self):
        object.__setattr__(self, "backends", tuple(self.backends))
        object.__setattr__(self, "observadores", tuple(self.observadores))
        if type(self.permitir_fisicos) is not bool:
            raise ValueError("permissão de execução física inválida")
        if any(
            not isfinite(valor) or valor <= 0
            for valor in (self.intervalo, self.timeout)
        ):
            raise ValueError("intervalo e timeout devem ser positivos e finitos")
