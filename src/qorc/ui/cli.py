"""Interface interativa local para cadastro e listagem."""

import argparse
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path

from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.model.credenciais import LoginInvalido, SenhaInvalida
from qorc.business.model.erros import FalhaArmazenamento, LoginDuplicado
from qorc.business.model.usuario import Papel
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite


def main(argv=None):
    argumentos = _analisar_argumentos(argv)
    try:
        colecao = (
            ColecaoUsuariosSQLite(argumentos.sqlite)
            if argumentos.sqlite is not None
            else ColecaoUsuariosRAM()
        )
    except FalhaArmazenamento:
        print("Não foi possível iniciar o armazenamento selecionado.")
        return 1

    controle = ControleUsuarios(colecao.obter_todos, colecao.adicionar)
    try:
        _executar_menu(controle)
    except (EOFError, KeyboardInterrupt):
        print("\nOperação encerrada.")
    return 0


def _analisar_argumentos(argv):
    parser = argparse.ArgumentParser(prog="q-orc")
    parser.add_argument("--sqlite", type=Path, metavar="CAMINHO")
    return parser.parse_args(argv)


def _executar_menu(controle):
    while True:
        print("\n1. Cadastrar usuário\n2. Listar usuários\n0. Sair")
        opcao = input("Opção: ").strip()
        if opcao == "0":
            print("Até logo.")
            return
        if opcao in {"1", "2"}:
            try:
                if opcao == "1":
                    _cadastrar(controle)
                else:
                    _listar(controle)
            except FalhaArmazenamento:
                print("Falha no armazenamento; operação não concluída.")
        else:
            print("Opção inválida.")


def _cadastrar(controle):
    login = input("Login: ")
    papel_informado = input("Papel [USER/ADMIN] (padrão USER): ").strip()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            senha = getpass("Senha: ")
    except GetPassWarning:
        print("Entrada de senha sem eco indisponível; cadastro recusado.")
        return
    except UnicodeError:
        print("Entrada não suportada pelo terminal; cadastro recusado.")
        return

    try:
        controle.cadastrar(login, senha, papel_informado or Papel.USER)
    except LoginDuplicado:
        print("Cadastro recusado: login já está em uso.")
        return
    except (LoginInvalido, SenhaInvalida) as erro:
        print(f"Cadastro recusado: {erro}.")
        return
    except ValueError:
        print("Cadastro recusado; confira login, senha e papel.")
        return
    print("Usuário cadastrado.")


def _listar(controle):
    usuarios = controle.listar()
    if not usuarios:
        print("Nenhum usuário cadastrado.")
        return
    for usuario in usuarios:
        print(f"{usuario.login} | {usuario.papel.value}")
