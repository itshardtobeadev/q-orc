"""Verificação de credenciais de usuário."""

import secrets
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from qorc.business.model.credenciais import LoginInvalido, normalizar_login
from qorc.business.model.erros import (
    CredenciaisInvalidas,
    PermissaoNegada,
    SessaoNecessaria,
)
from qorc.business.model.usuario import IdentidadeAutenticada, Papel


class ControleAutenticacao:
    def __init__(self, buscar_usuario):
        self._buscar_usuario = buscar_usuario
        self._hasher = PasswordHasher()
        self._hash_ficticio = self._hasher.hash(secrets.token_urlsafe(32))
        self._sessoes = {}
        self._lock = Lock()

    def verificar_credenciais(self, login, senha):
        if not isinstance(senha, str) or not 8 <= len(senha) <= 128:
            raise CredenciaisInvalidas("Login ou senha inválidos")
        try:
            login_tratado = normalizar_login(login)
        except LoginInvalido:
            self._verificar_hash(self._hash_ficticio, senha)
            raise CredenciaisInvalidas("Login ou senha inválidos") from None

        usuario = self._buscar_usuario(login_tratado)
        hash_senha = self._hash_ficticio if usuario is None else usuario.hash_senha
        senha_valida = self._verificar_hash(hash_senha, senha)
        if usuario is None or not senha_valida:
            raise CredenciaisInvalidas("Login ou senha inválidos")

        return IdentidadeAutenticada(usuario.id, usuario.login, usuario.papel)

    def abrir_sessao(self, login, senha):
        identidade = self.verificar_credenciais(login, senha)
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessoes[token] = (identidade.id, identidade.login)
        return token

    def exigir_administrador(self, token):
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
        if usuario.papel is not Papel.ADMIN:
            raise PermissaoNegada("operação restrita a administradores")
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
