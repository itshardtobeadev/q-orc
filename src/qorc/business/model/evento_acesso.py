"""Dados restritos de eventos de acesso."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class AcaoAcesso(str, Enum):
    AUTENTICACAO = "AUTENTICACAO"


@dataclass(frozen=True, slots=True)
class EventoAcesso:
    instante_utc: datetime
    acao: AcaoAcesso
    sucesso: bool
    usuario_id: str | None
