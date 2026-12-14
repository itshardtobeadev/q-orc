"""Factories compartilhadas para testes das operações protegidas."""

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.model.usuario import DadosCadastro


def criar_contexto_administrativo(colecao):
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )
    usuarios = ControleUsuarios(colecao, autenticacao.exigir_administrador)
    if colecao.buscar_por_login("admin") is None:
        usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))
    token = autenticacao.abrir_sessao("admin", "AdminSegura1!")
    return autenticacao, usuarios, token


class ControleUsuariosDeTeste:
    def __init__(self, colecao):
        self._autenticacao, self._controle, self._token = criar_contexto_administrativo(
            colecao
        )

    def cadastrar(self, login, senha, papel=None):
        self._controle.cadastrar(self._token, DadosCadastro(login, senha, papel))

    def listar(self):
        return self._controle.listar(self._token)


def cadastrar_usuario_de_teste(colecao, login, senha, papel=None):
    autenticacao, usuarios, token = criar_contexto_administrativo(colecao)
    usuarios.cadastrar(token, DadosCadastro(login, senha, papel))
    return autenticacao, usuarios, token
