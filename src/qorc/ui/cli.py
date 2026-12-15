"""Interface interativa local para inicialização e administração de contas."""

import argparse
import json
import os
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.fachada import FacadeSingletonController
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.control.workflows import ControleWorkflows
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
from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    ConflitoVersaoWorkflow,
    DefinicaoTarefa,
    DefinicaoWorkflow,
    WorkflowIndisponivel,
    WorkflowInvalido,
)
from qorc.infra.criptografia_workflow import CodificadorWorkflow
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite
from qorc.infra.workflows_ram import ColecaoWorkflowsRAM
from qorc.infra.workflows_sqlite import ColecaoWorkflowsSQLite


def main(argv=None):
    argumentos = _analisar_argumentos(argv)
    try:
        colecao_usuarios = (
            ColecaoUsuariosSQLite(argumentos.sqlite)
            if argumentos.sqlite is not None
            else ColecaoUsuariosRAM()
        )
        colecao_workflows = (
            ColecaoWorkflowsRAM()
            if argumentos.sqlite is None
            else ColecaoWorkflowsSQLite(
                argumentos.sqlite,
                CodificadorWorkflow(os.environ.get("QORC_CHAVE_WORKFLOW")),
            )
        )
    except FalhaArmazenamento:
        print("Não foi possível iniciar o armazenamento selecionado.")
        return 1

    autenticacao = ControleAutenticacao(
        colecao_usuarios.buscar_por_login, colecao_usuarios.registrar_evento
    )
    controle = ControleUsuarios(colecao_usuarios, autenticacao.exigir_administrador)
    controle_workflows = ControleWorkflows(
        colecao_workflows, autenticacao.exigir_identidade
    )
    with FacadeSingletonController.compor(
        autenticacao, controle, controle_workflows
    ) as fachada:
        try:
            _executar_menu(fachada)
        except (EOFError, KeyboardInterrupt):
            print("\nOperação encerrada.")
    return 0


def _analisar_argumentos(argv):
    parser = argparse.ArgumentParser(prog="q-orc")
    parser.add_argument("--sqlite", type=Path, metavar="CAMINHO")
    return parser.parse_args(argv)


def _executar_menu(fachada):
    token = None
    try:
        while True:
            print(
                "\n1. Inicializar administrador\n2. Entrar\n"
                "3. Cadastrar usuário\n4. Listar usuários\n"
                "5. Encerrar sessão\n6. Criar workflow\n"
                "7. Listar workflows\n8. Consultar workflow\n"
                "9. Atualizar workflow\n10. Excluir workflow\n"
                "11. Contar workflows\n0. Sair"
            )
            opcao = input("Opção: ").strip()
            try:
                if opcao == "0":
                    print("Até logo.")
                    return
                if opcao == "1":
                    _inicializar_administrador(fachada)
                elif opcao == "2":
                    if token is not None:
                        print("Encerre a sessão atual antes de entrar novamente.")
                    else:
                        token = _entrar(fachada)
                elif opcao == "3":
                    _cadastrar(fachada, token)
                elif opcao == "4":
                    _listar(fachada, token)
                elif opcao == "5":
                    if token is None:
                        print("Autenticação necessária.")
                    else:
                        fachada.encerrar_sessao(token)
                        token = None
                        print("Sessão encerrada.")
                elif opcao in {"6", "7", "8", "9", "10", "11"}:
                    _operar_workflow(fachada, token, opcao)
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
                fachada.encerrar_sessao(token)
            except SessaoNecessaria:
                pass


def _inicializar_administrador(fachada):
    login = input("Login do administrador: ")
    try:
        senha = _ler_senha()
    except (GetPassWarning, UnicodeError) as erro:
        _mensagem_entrada_senha(erro)
        return
    try:
        fachada.inicializar_administrador(DadosCadastro(login, senha, Papel.ADMIN))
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


def _cadastrar(fachada, token):
    fachada.exigir_administrador(token)
    login = input("Login: ")
    papel = input("Papel [USER/ADMIN] (padrão USER): ").strip()
    try:
        senha = _ler_senha()
    except (GetPassWarning, UnicodeError) as erro:
        _mensagem_entrada_senha(erro)
        return
    try:
        fachada.cadastrar(token, DadosCadastro(login, senha, papel or None))
    except LoginDuplicado:
        print("Cadastro recusado: login já está em uso.")
    except (LoginInvalido, SenhaInvalida) as erro:
        print(f"Cadastro recusado: {erro}.")
    except ValueError as erro:
        print(f"Cadastro recusado: {erro}.")
    else:
        print("Usuário cadastrado.")


def _listar(fachada, token):
    usuarios = fachada.listar(token)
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


def _ler_definicao_json(caminho):
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
        if not isinstance(dados, dict) or set(dados) - {"nome", "descricao", "tarefas"}:
            raise ValueError
        tarefas_dados = dados["tarefas"]
        if not isinstance(tarefas_dados, list):
            raise ValueError
        tarefas = []
        for tarefa in tarefas_dados:
            if not isinstance(tarefa, dict) or set(tarefa) - {
                "id",
                "programa_openqasm",
                "shots",
                "dependencias",
            }:
                raise ValueError
            tarefas.append(
                DefinicaoTarefa(
                    tarefa["id"],
                    tarefa["programa_openqasm"],
                    tarefa["shots"],
                    tarefa.get("dependencias", ()),
                )
            )
        return DefinicaoWorkflow(dados["nome"], tarefas, dados.get("descricao"))
    except WorkflowInvalido:
        raise
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError,
        RecursionError,
    ):
        raise ValueError("arquivo JSON inválido ou inacessível") from None


def _workflow_para_json(workflow):
    definicao = workflow.definicao
    return {
        "id": workflow.id,
        "versao": workflow.versao,
        "nome": definicao.nome,
        "descricao": definicao.descricao,
        "tarefas": [
            {
                "id": tarefa.id,
                "programa_openqasm": tarefa.programa_openqasm,
                "shots": tarefa.shots,
                "dependencias": list(tarefa.dependencias),
            }
            for tarefa in definicao.tarefas
        ],
    }


def _operar_workflow(fachada, token, opcao):
    fachada.exigir_identidade(token)
    try:
        if opcao == "6":
            caminho = input("Arquivo JSON do workflow: ")
            definicao = _ler_definicao_json(caminho)
            workflow = fachada.criar_workflow(token, definicao)
            print(f"Workflow criado: {workflow.id}")
        elif opcao == "7":
            workflows = fachada.listar_workflows(token)
            dados = [
                {"id": item.id, "nome": item.nome, "versao": item.versao}
                for item in workflows
            ]
            print(json.dumps(dados, ensure_ascii=True))
        elif opcao == "8":
            workflow_id = input("ID do workflow: ")
            workflow = fachada.consultar_workflow(token, workflow_id)
            print(json.dumps(_workflow_para_json(workflow), ensure_ascii=True))
        elif opcao == "9":
            workflow_id = input("ID do workflow: ")
            versao = _ler_versao()
            caminho = input("Arquivo JSON com definição atualizada: ")
            definicao = _ler_definicao_json(caminho)
            workflow = fachada.atualizar_workflow(
                token, workflow_id, AlteracaoWorkflow(versao, definicao)
            )
            print(f"Workflow atualizado: versão {workflow.versao}.")
        elif opcao == "10":
            workflow_id = input("ID do workflow: ")
            versao = _ler_versao()
            fachada.excluir_workflow(token, workflow_id, versao)
            print("Workflow excluído.")
        else:
            quantidade = fachada.contar_workflows(token)
            print(f"Workflows: {quantidade}")
    except (ValueError, TypeError, WorkflowIndisponivel) as erro:
        if isinstance(erro, ConflitoVersaoWorkflow):
            print("Conflito de versão; workflow não foi alterado.")
        elif isinstance(erro, WorkflowIndisponivel):
            print("Workflow indisponível.")
        elif isinstance(erro, WorkflowInvalido):
            print(f"Workflow inválido: {erro}.")
        else:
            print("Entrada inválida; operação de workflow não concluída.")


def _ler_versao():
    try:
        return int(input("Versão esperada: "))
    except ValueError:
        raise ValueError("versão inválida") from None
