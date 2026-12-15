"""Verificação de credenciais de usuário."""

import secrets
from datetime import UTC, datetime
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from qorc.business.model.credenciais import LoginInvalido, normalizar_login
from qorc.business.model.erros import (
    CredenciaisInvalidas,
    PermissaoNegada,
    SessaoNecessaria,
)
from qorc.business.model.evento_acesso import AcaoAcesso, EventoAcesso
from qorc.business.model.usuario import IdentidadeAutenticada, Papel


class ControleAutenticacao:
    def __init__(self, buscar_usuario, registrar_evento):
        self._buscar_usuario = buscar_usuario
        self._registrar_evento = registrar_evento
        self._hasher = PasswordHasher()
        self._hash_ficticio = self._hasher.hash(secrets.token_urlsafe(32))
        self._sessoes = {}
        self._lock = Lock()

    def verificar_credenciais(self, login, senha):
        identidade, _usuario_id = self._verificar(login, senha)
        if identidade is None:
            raise CredenciaisInvalidas("Login ou senha inválidos")
        return identidade

    def _verificar(self, login, senha):
        if not isinstance(senha, str) or not 8 <= len(senha) <= 128:
            return None, None
        try:
            login_tratado = normalizar_login(login)
        except LoginInvalido:
            self._verificar_hash(self._hash_ficticio, senha)
            return None, None

        usuario = self._buscar_usuario(login_tratado)
        hash_senha = self._hash_ficticio if usuario is None else usuario.hash_senha
        senha_valida = self._verificar_hash(hash_senha, senha)
        if usuario is None or not senha_valida:
            return None, None if usuario is None else usuario.id

        return IdentidadeAutenticada(
            usuario.id, usuario.login, usuario.papel
        ), usuario.id

    def abrir_sessao(self, login, senha):
        identidade, usuario_id = self._verificar(login, senha)
        self._registrar_evento(
            EventoAcesso(
                instante_utc=datetime.now(UTC),
                acao=AcaoAcesso.AUTENTICACAO,
                sucesso=identidade is not None,
                usuario_id=usuario_id,
            )
        )
        if identidade is None:
            raise CredenciaisInvalidas("Login ou senha inválidos")
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessoes[token] = (identidade.id, identidade.login)
        return token

    def exigir_administrador(self, token):
        identidade = self.exigir_identidade(token)
        if identidade.papel is not Papel.ADMIN:
            raise PermissaoNegada("operação restrita a administradores")
        return identidade

    def exigir_identidade(self, token):
        if not isinstance(token, str):
            raise SessaoNecessaria("sessão necessária")
        with self._lock:
            sessao = self._sessoes.get(token)
        if sessao is None:
            raise SessaoNecessaria("sessão necessária")

        id_usuario, login = sessao
        usuario = self._buscar_usuario(login)
        if usuario is None or usuario.id != id_usuario:
            with self._lock:
                self._sessoes.pop(token, None)
            raise SessaoNecessaria("sessão necessária")
        return IdentidadeAutenticada(usuario.id, usuario.login, usuario.papel)

    def encerrar_sessao(self, token):
        if not isinstance(token, str):
            raise SessaoNecessaria("sessão necessária")
        with self._lock:
            if self._sessoes.pop(token, None) is None:
                raise SessaoNecessaria("sessão necessária")

    def _verificar_hash(self, hash_senha, senha):
        try:
            return self._hasher.verify(hash_senha, senha)
        except (VerificationError, TypeError, ValueError):
            return False
