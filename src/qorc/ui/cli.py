"""Interface interativa local para inicialização e administração de contas."""

import argparse
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.model.credenciais import LoginInvalido, SenhaInvalida
from qorc.business.model.erros import (
    CredenciaisInvalidas,
    FalhaArmazenamento,
    InicializacaoRecusada,
    LoginDuplicado,
    PermissaoNegada,
    SessaoNecessaria,
)
from qorc.business.model.usuario import DadosCadastro, Papel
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

    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )
    controle = ControleUsuarios(colecao, autenticacao.exigir_administrador)
    try:
        _executar_menu(autenticacao, controle)
    except (EOFError, KeyboardInterrupt):
        print("\nOperação encerrada.")
    return 0


def _analisar_argumentos(argv):
    parser = argparse.ArgumentParser(prog="q-orc")
    parser.add_argument("--sqlite", type=Path, metavar="CAMINHO")
    return parser.parse_args(argv)


def _executar_menu(autenticacao, controle):
    token = None
    try:
        while True:
            print(
                "\n1. Inicializar administrador\n2. Entrar\n"
                "3. Cadastrar usuário\n4. Listar usuários\n"
                "5. Encerrar sessão\n0. Sair"
            )
            opcao = input("Opção: ").strip()
            try:
                if opcao == "0":
                    print("Até logo.")
                    return
                if opcao == "1":
                    _inicializar_administrador(controle)
                elif opcao == "2":
                    if token is not None:
                        print("Encerre a sessão atual antes de entrar novamente.")
                    else:
                        token = _entrar(autenticacao)
                elif opcao == "3":
                    _cadastrar(autenticacao, controle, token)
                elif opcao == "4":
                    _listar(controle, token)
                elif opcao == "5":
                    if token is None:
                        print("Autenticação necessária.")
                    else:
                        autenticacao.encerrar_sessao(token)
                        token = None
                        print("Sessão encerrada.")
                else:
                    print("Opção inválida.")
            except FalhaArmazenamento:
                print("Falha no armazenamento; operação não concluída.")
            except SessaoNecessaria:
                token = None
                print("Autenticação necessária.")
            except PermissaoNegada:
                print("Operação restrita a administradores.")
    finally:
        if token is not None:
            try:
                autenticacao.encerrar_sessao(token)
            except SessaoNecessaria:
                pass


def _inicializar_administrador(controle):
    login = input("Login do administrador: ")
    try:
        senha = _ler_senha()
    except (GetPassWarning, UnicodeError) as erro:
        _mensagem_entrada_senha(erro)
        return
    try:
        controle.inicializar_administrador(DadosCadastro(login, senha, Papel.ADMIN))
    except InicializacaoRecusada:
        print("Inicialização recusada: o armazenamento não está vazio.")
    except (LoginInvalido, SenhaInvalida) as erro:
        print(f"Inicialização recusada: {erro}.")
    else:
        print("Administrador inicializado.")


def _entrar(autenticacao):
    login = input("Login: ")
    try:
        senha = _ler_senha()
    except (GetPassWarning, UnicodeError) as erro:
        _mensagem_entrada_senha(erro)
        return None
    try:
        token = autenticacao.abrir_sessao(login, senha)
    except CredenciaisInvalidas:
        print("Login ou senha inválidos.")
        return None
    print("Sessão iniciada.")
    return token


def _cadastrar(autenticacao, controle, token):
    autenticacao.exigir_administrador(token)
    login = input("Login: ")
    papel = input("Papel [USER/ADMIN] (padrão USER): ").strip()
    try:
        senha = _ler_senha()
    except (GetPassWarning, UnicodeError) as erro:
        _mensagem_entrada_senha(erro)
        return
    try:
        controle.cadastrar(token, DadosCadastro(login, senha, papel or None))
    except LoginDuplicado:
        print("Cadastro recusado: login já está em uso.")
    except (LoginInvalido, SenhaInvalida) as erro:
        print(f"Cadastro recusado: {erro}.")
    except ValueError as erro:
        print(f"Cadastro recusado: {erro}.")
    else:
        print("Usuário cadastrado.")


def _listar(controle, token):
    usuarios = controle.listar(token)
    for usuario in usuarios:
        print(f"{usuario.login} | {usuario.papel.value}")


def _ler_senha():
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass("Senha: ")


def _mensagem_entrada_senha(erro):
    if isinstance(erro, GetPassWarning):
        print("Entrada de senha sem eco indisponível; operação recusada.")
    else:
        print("Entrada não suportada pelo terminal; operação recusada.")
