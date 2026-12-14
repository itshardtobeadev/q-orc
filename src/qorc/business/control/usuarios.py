"""Cadastro e consulta de usuários."""

from unicodedata import normalize
from uuid import uuid4

from argon2 import PasswordHasher

from qorc.business.model.usuario import Papel, ResumoUsuario, Usuario


class ControleUsuarios:
    def __init__(self, obter_usuarios, adicionar_usuario):
        self._obter_usuarios = obter_usuarios
        self._adicionar_usuario = adicionar_usuario
        self._hasher = PasswordHasher()

    def cadastrar(self, login, senha, papel=None):
        if not isinstance(login, str) or not login.strip():
            raise ValueError("login é obrigatório")
        if not isinstance(senha, str) or not senha:
            raise ValueError("senha é obrigatória")

        login_tratado = normalize("NFC", login.strip())
        papel_tratado = self._validar_papel(papel)
        if normalize("NFC", senha) == login_tratado:
            raise ValueError("senha deve ser diferente do login")

        usuario = Usuario(
            id=str(uuid4()),
            login=login_tratado,
            hash_senha=self._hasher.hash(senha),
            papel=papel_tratado,
        )
        self._adicionar_usuario(usuario)

    def listar(self):
        return tuple(
            ResumoUsuario(login=usuario.login, papel=usuario.papel)
            for usuario in self._obter_usuarios()
        )

    @staticmethod
    def _validar_papel(papel):
        if papel is None or papel == "":
            return Papel.USER
        if isinstance(papel, Papel):
            return papel
        try:
            return Papel(papel)
        except (TypeError, ValueError):
            raise ValueError("papel inválido; use ADMIN ou USER") from None
