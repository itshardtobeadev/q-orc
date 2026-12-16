"""Dados restritos de eventos de acesso."""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum


class AcaoAcesso(str, Enum):
    AUTENTICACAO = "AUTENTICACAO"


@dataclass(frozen=True, slots=True)
class EventoAcesso:
    instante_utc: datetime
    acao: AcaoAcesso
    sucesso: bool
    usuario_id: str | None

    def __post_init__(self):
        if self.instante_utc.utcoffset() is None:
            raise ValueError("instante de acesso deve indicar o fuso horário")
        object.__setattr__(self, "instante_utc", self.instante_utc.astimezone(UTC))
