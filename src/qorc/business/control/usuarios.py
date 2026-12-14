"""Cadastro e consulta de usuários."""

from unicodedata import normalize
from uuid import uuid4

from argon2 import PasswordHasher

from qorc.business.model.credenciais import LoginInvalido, SenhaInvalida
from qorc.business.model.usuario import Papel, ResumoUsuario, Usuario

SIMBOLOS_SENHA = frozenset("!@#$%^&*()_+-=[]{}|'")


class ControleUsuarios:
    def __init__(self, obter_usuarios, adicionar_usuario):
        self._obter_usuarios = obter_usuarios
        self._adicionar_usuario = adicionar_usuario
        self._hasher = PasswordHasher()

    def cadastrar(self, login, senha, papel=None):
        if not isinstance(login, str) or not login.strip():
            raise LoginInvalido("login é obrigatório")
        if not isinstance(senha, str) or not senha:
            raise SenhaInvalida("senha é obrigatória")

        login_tratado = normalize("NFC", login.strip())
        if len(login_tratado) > 12:
            raise LoginInvalido("login deve ter entre 1 e 12 caracteres")
        if any(caractere.isnumeric() for caractere in login_tratado):
            raise LoginInvalido("login não pode conter números")

        papel_tratado = self._validar_papel(papel)
        if normalize("NFC", senha) == login_tratado:
            raise SenhaInvalida("senha deve ser diferente do login")
        if len(senha) < 8:
            raise SenhaInvalida("senha precisa de pelo menos 8 caracteres")
        if len(senha) > 128:
            raise SenhaInvalida("senha excede o limite de 128 caracteres")
        if not self._tem_tres_tipos(senha):
            raise SenhaInvalida("senha precisa conter pelo menos três tipos válidos")

        try:
            hash_senha = self._hasher.hash(senha)
        except UnicodeEncodeError:
            raise SenhaInvalida("senha contém caracteres não suportados") from None

        usuario = Usuario(
            id=str(uuid4()),
            login=login_tratado,
            hash_senha=hash_senha,
            papel=papel_tratado,
        )
        self._adicionar_usuario(usuario)

    def listar(self):
        return tuple(
            ResumoUsuario(login=usuario.login, papel=usuario.papel)
            for usuario in self._obter_usuarios()
        )

    @staticmethod
    def _tem_tres_tipos(senha):
        tipos = (
            any(caractere.isupper() for caractere in senha),
            any(caractere.islower() for caractere in senha),
            any(caractere.isdecimal() for caractere in senha),
            any(caractere in SIMBOLOS_SENHA for caractere in senha),
        )
        return sum(tipos) >= 3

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
