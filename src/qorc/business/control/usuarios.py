"""Cadastro e consulta de usuários."""

from unicodedata import normalize
from uuid import uuid4

from argon2 import PasswordHasher

from qorc.business.model.credenciais import (
    SenhaInvalida,
    normalizar_login,
)
from qorc.business.model.usuario import DadosCadastro, Papel, ResumoUsuario, Usuario

SIMBOLOS_SENHA = frozenset("!@#$%^&*()_+-=[]{}|'")


class ControleUsuarios:
    def __init__(self, colecao, exigir_administrador):
        self._colecao = colecao
        self._exigir_administrador = exigir_administrador
        self._hasher = PasswordHasher()

    def cadastrar(self, token: str, dados: DadosCadastro):
        self._exigir_administrador(token)
        self._colecao.adicionar(self._criar_usuario(dados))

    def listar(self, token):
        self._exigir_administrador(token)
        return tuple(
            ResumoUsuario(login=usuario.login, papel=usuario.papel)
            for usuario in self._colecao.obter_todos()
        )

    def inicializar_administrador(self, dados: DadosCadastro):
        usuario = self._criar_usuario(dados, Papel.ADMIN)
        self._colecao.inicializar_administrador(usuario)

    def _criar_usuario(self, dados, papel_override=None):
        login_tratado = normalizar_login(dados.login)
        senha = dados.senha
        if not isinstance(senha, str) or not senha:
            raise SenhaInvalida("senha é obrigatória")

        papel = papel_override or self._validar_papel(dados.papel)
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

        return Usuario(str(uuid4()), login_tratado, hash_senha, papel)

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
