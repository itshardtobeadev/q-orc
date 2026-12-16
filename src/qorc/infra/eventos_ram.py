"""Repositório RAM de eventos de acesso."""

from datetime import datetime
from threading import Lock

from qorc.business.model.evento_acesso import EventoAcesso


class ColecaoEventosRAM:
    def __init__(self):
        self._eventos: list[EventoAcesso] = []
        self._lock = Lock()

    def registrar_evento(self, evento: EventoAcesso) -> None:
        with self._lock:
            self._eventos.append(evento)

    def listar_no_periodo(self, inicio_utc: datetime, fim_utc: datetime):
        with self._lock:
            return tuple(
                evento
                for evento in self._eventos
                if inicio_utc <= evento.instante_utc < fim_utc
            )
