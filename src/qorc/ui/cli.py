"""Interface interativa local para inicialização e administração de contas."""

import argparse
import json
import logging
import os
import tempfile
import warnings
from datetime import date
from getpass import GetPassWarning, getpass
from pathlib import Path

from qorc.aplicacao import compor_orquestracao
from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.control.relatorios import ConfiguracaoRelatorios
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
    SemMementoWorkflow,
    WorkflowIndisponivel,
    WorkflowInvalido,
)
from qorc.business.repositorios import JobIndisponivel
from qorc.infra.diagnostico import AdapterLogging
from qorc.infra.fabrica_repositorios import (
    FabricaRepositoriosRAM,
    FabricaRepositoriosSQLite,
)
from qorc.infra.formatos_relatorio import RelatorioHTML, RelatorioPDF


def main(argv=None):
    argumentos = _analisar_argumentos(argv)
    diagnostico = None
    if argumentos.verbose:
        logger = logging.Logger("qorc.relatorio", level=logging.INFO)
        logger.addHandler(logging.StreamHandler())
        diagnostico = AdapterLogging(logger)
    try:
        fabrica = (
            FabricaRepositoriosSQLite(
                argumentos.sqlite, os.environ.get("QORC_CHAVE_WORKFLOW")
            )
            if argumentos.sqlite is not None
            else FabricaRepositoriosRAM()
        )
        backends = ()
        if argumentos.simuladores:
            try:
                import braket.circuits  # noqa: F401
                import openqasm3.parser  # noqa: F401
                import qiskit  # noqa: F401
                import qiskit_aer  # noqa: F401

                from qorc.infra.simuladores import BackendAer, BackendBraket

                backends = (BackendAer(), BackendBraket())
            except ImportError:
                print("Simuladores indisponíveis; instale as dependências opcionais.")
                return 1
        execucao = ConfiguracaoExecucao(backends=backends)
        relatorios = ConfiguracaoRelatorios(
            {"html": RelatorioHTML(), "pdf": RelatorioPDF()}, diagnostico
        )
        fachada = compor_orquestracao(fabrica, execucao, relatorios)
    except FalhaArmazenamento:
        print("Não foi possível iniciar o armazenamento selecionado.")
        return 1

    with fachada:
        try:
            _executar_menu(fachada)
        except (EOFError, KeyboardInterrupt):
            print("\nOperação encerrada.")
    return 0


def _analisar_argumentos(argv):
    parser = argparse.ArgumentParser(prog="q-orc")
    parser.add_argument("--sqlite", type=Path, metavar="CAMINHO")
    parser.add_argument("--verbose", action="store_true", help="exibe diagnósticos")
    parser.add_argument(
        "--simuladores",
        action="store_true",
        help="ativa os simuladores locais opcionais",
    )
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
                "11. Contar workflows\n12. Gerar relatório de acessos\n"
                "13. Desfazer atualização de workflow\n14. Submeter job\n"
                "15. Consultar job\n16. Listar jobs\n0. Sair"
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
                elif opcao in {"6", "7", "8", "9", "10", "11", "13"}:
                    _operar_workflow(fachada, token, opcao)
                elif opcao == "12":
                    _gerar_relatorio(fachada, token)
                elif opcao in {"14", "15", "16"}:
                    _operar_job(fachada, token, opcao)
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


def _gerar_relatorio(fachada, token):
    fachada.exigir_administrador(token)
    try:
        texto_inicio = input("Data inicial (AAAA-MM-DD, UTC): ")
        texto_fim = input("Data final exclusiva (AAAA-MM-DD, UTC): ")
        inicio = date.fromisoformat(texto_inicio)
        fim = date.fromisoformat(texto_fim)
        if inicio.isoformat() != texto_inicio or fim.isoformat() != texto_fim:
            raise ValueError
        if inicio >= fim:
            raise ValueError
        formato = input("Formato [html/pdf]: ").strip().lower()
        if formato not in {"html", "pdf"}:
            raise ValueError
        destino = Path(input("Caminho do arquivo: "))
        from qorc.business.model.relatorio_acesso import PeriodoAcessos

    except (ValueError, TypeError):
        print("Relatório não gerado; entrada inválida ou destino indisponível.")
        return
    conteudo = fachada.gerar_relatorio(token, PeriodoAcessos(inicio, fim), formato)
    try:
        _gravar_sem_sobrescrever(destino, conteudo)
    except OSError:
        print("Relatório não gerado; entrada inválida ou destino indisponível.")
    else:
        print(f"Relatório salvo em {destino}.")


def _gravar_sem_sobrescrever(destino, conteudo):
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destino.parent, prefix=f".{destino.name}.", delete=False
        ) as arquivo:
            temporario = Path(arquivo.name)
            arquivo.write(conteudo)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.link(temporario, destino)
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)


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
        elif opcao == "13":
            workflow_id = input("ID do workflow: ")
            versao = _ler_versao()
            workflow = fachada.desfazer_atualizacao_workflow(token, workflow_id, versao)
            print(f"Workflow restaurado: versão {workflow.versao}.")
        else:
            quantidade = fachada.contar_workflows(token)
            print(f"Workflows: {quantidade}")
    except SemMementoWorkflow:
        print("Não há definição anterior para este workflow.")
    except (ValueError, TypeError, WorkflowIndisponivel) as erro:
        if isinstance(erro, ConflitoVersaoWorkflow):
            print("Conflito de versão; workflow não foi alterado.")
        elif isinstance(erro, WorkflowIndisponivel):
            print("Workflow indisponível.")
        elif isinstance(erro, WorkflowInvalido):
            print(f"Workflow inválido: {erro}.")
        else:
            print("Entrada inválida; operação de workflow não concluída.")


def _operar_job(fachada, token, opcao):
    fachada.exigir_identidade(token)
    try:
        if opcao == "14":
            workflow_id = input("ID do workflow: ")
            job = fachada.submeter_job(token, workflow_id)
            print(json.dumps(_job_para_json(job), ensure_ascii=True))
        elif opcao == "15":
            job_id = input("ID do job: ")
            job = fachada.consultar_job(token, job_id)
            print(json.dumps(_job_para_json(job), ensure_ascii=True))
        else:
            jobs = fachada.listar_jobs(token)
            print(json.dumps([_job_para_json(job) for job in jobs], ensure_ascii=True))
    except FalhaArmazenamento:
        raise
    except (RuntimeError, WorkflowIndisponivel, JobIndisponivel):
        print("Job indisponível; operação não concluída.")


def _job_para_json(job):
    workflow = getattr(job, "workflow", None)
    falha = getattr(job, "falha", None)
    if falha is not None:
        falha = getattr(falha, "mensagem", str(falha))
    estado = getattr(job.estado, "nome", job.estado)
    estado = getattr(estado, "value", estado)
    return {
        "id": job.id,
        "estado": estado,
        "workflow_versao": getattr(workflow, "versao", None),
        "estados_tarefas": dict(getattr(job, "estados_tarefas", {})),
        "resultados": [
            {
                "tarefa_id": resultado.tarefa_id,
                "backend": resultado.backend,
                "execucao_id": resultado.execucao_id,
                "shots": resultado.shots,
                "contagens": dict(resultado.contagens),
            }
            for resultado in job.resultados
        ],
        "falha": falha,
    }


def _ler_versao():
    try:
        return int(input("Versão esperada: "))
    except ValueError:
        raise ValueError("versão inválida") from None
