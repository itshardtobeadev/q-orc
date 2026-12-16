"""Coleção volátil de usuários, isolada por instância."""

from threading import Lock

from qorc.business.model.erros import InicializacaoRecusada, LoginDuplicado
from qorc.business.model.evento_acesso import EventoAcesso
from qorc.business.repositorios import RepositorioEventosAcesso
from qorc.infra.eventos_ram import ColecaoEventosRAM


class ColecaoUsuariosRAM:
    def __init__(self, repositorio_eventos: RepositorioEventosAcesso | None = None):
        self._usuarios = {}
        if repositorio_eventos is None:
            repositorio_eventos = ColecaoEventosRAM()
        self._repositorio_eventos = repositorio_eventos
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
        self._repositorio_eventos.registrar_evento(evento)
