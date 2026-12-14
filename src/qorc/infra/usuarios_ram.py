"""Coleção volátil de usuários, isolada por instância."""

from threading import Lock

from qorc.business.model.erros import InicializacaoRecusada, LoginDuplicado
from qorc.business.model.evento_acesso import EventoAcesso


class ColecaoUsuariosRAM:
    def __init__(self):
        self._usuarios = {}
        self._eventos = []
        self._lock = Lock()

    def obter_todos(self):
        with self._lock:
            return tuple(self._usuarios.values())

    def buscar_por_login(self, login):
        with self._lock:
            return self._usuarios.get(login)

    def adicionar(self, usuario):
        with self._lock:
            if usuario.login in self._usuarios:
                raise LoginDuplicado("login já está em uso")
            self._usuarios[usuario.login] = usuario

    def inicializar_administrador(self, usuario):
        with self._lock:
            if self._usuarios:
                raise InicializacaoRecusada("armazenamento já inicializado")
            self._usuarios[usuario.login] = usuario

    def registrar_evento(self, evento: EventoAcesso):
        with self._lock:
            self._eventos.append(evento)
