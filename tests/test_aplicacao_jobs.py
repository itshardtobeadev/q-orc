import json
from types import MappingProxyType, SimpleNamespace

import pytest

from qorc.aplicacao import compor_aplicacao, compor_orquestracao
from qorc.business.control.execucao import ConfiguracaoExecucao, SubmissaoTarefa
from qorc.business.control.relatorios import ConfiguracaoRelatorios
from qorc.business.model.erros import FalhaArmazenamento, SessaoNecessaria
from qorc.business.model.job import EstadoJob, ResultadoTarefa
from qorc.business.model.usuario import DadosCadastro, Papel
from qorc.business.model.workflow import (
    DefinicaoTarefa,
    DefinicaoWorkflow,
    WorkflowIndisponivel,
)
from qorc.business.repositorios import JobIndisponivel
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM
from qorc.ui.cli import _executar_menu, _operar_job
from qorc.ui.cli import main as cli_main


class BackendFalso:
    nome = "falso"

    def compativel(self, _tarefa):
        return True

    def submeter(self, tarefa):
        return SubmissaoTarefa(tarefa.id, lambda: (("0", tarefa.shots),))


def deve_compor_orquestracao_e_executar_job_pela_fachada():
    fachada = compor_orquestracao(
        FabricaRepositoriosRAM(),
        ConfiguracaoExecucao(backends=(BackendFalso(),)),
        ConfiguracaoRelatorios({}),
    )
    with fachada:
        fachada.inicializar_administrador(
            DadosCadastro("ana", "SenhaSegura1!", Papel.ADMIN)
        )
        token = fachada.abrir_sessao("ana", "SenhaSegura1!")
        workflow = fachada.criar_workflow(
            token,
            DefinicaoWorkflow("demo", [DefinicaoTarefa("medir", "OPENQASM 3.0;", 4)]),
        )
        job = fachada.submeter_job(token, workflow.id)
        assert job.estado.nome == "CONCLUIDO"
        assert job.workflow.versao == workflow.versao
        assert fachada.consultar_job(token, job.id).id == job.id
        assert [item.id for item in fachada.listar_jobs(token)] == [job.id]


def deve_preservar_composicao_anterior_sem_repositorio_de_jobs():
    fachada = compor_aplicacao(FabricaRepositoriosRAM(), {})
    with fachada:
        try:
            fachada.listar_jobs("token")
        except RuntimeError as erro:
            assert str(erro) == "jobs não configurados"
        else:
            raise AssertionError("esperava ausência explícita de jobs")


def deve_proteger_opcao_de_submissao_antes_de_pedir_identificador(monkeypatch):
    class Fachada:
        def exigir_identidade(self, _token):
            raise PermissionError("negado")

    monkeypatch.setattr("builtins.input", lambda _prompt: pytest.fail("prompt exposto"))
    try:
        _operar_job(Fachada(), "token", "14")
    except PermissionError:
        pass
    else:
        raise AssertionError("esperava proteção antes do prompt")


def deve_impedir_consulta_job_sem_sessao_antes_do_prompt(monkeypatch, capsys):
    class Fachada:
        def exigir_identidade(self, _token):
            raise SessaoNecessaria("sessão necessária")

    respostas = iter(["15", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(respostas))
    _executar_menu(Fachada())
    saida = capsys.readouterr().out
    assert "Autenticação necessária." in saida
    assert "ID do job:" not in saida


@pytest.mark.parametrize(
    ("opcao", "erro"),
    [("14", WorkflowIndisponivel), ("15", JobIndisponivel)],
)
def deve_responder_de_forma_igual_a_ids_ausentes_ou_alheios(
    monkeypatch, capsys, opcao, erro
):
    class Fachada:
        def exigir_identidade(self, _token):
            pass

        def submeter_job(self, _token, _workflow_id):
            raise erro("ausente")

        def consultar_job(self, _token, _job_id):
            raise erro("ausente")

    monkeypatch.setattr("builtins.input", lambda _prompt: "id-secreto")
    _operar_job(Fachada(), "token", opcao)
    assert (
        capsys.readouterr().out.strip() == "Job indisponível; operação não concluída."
    )


@pytest.mark.parametrize("opcao", ["14", "15", "16"])
def deve_exibir_job_estruturado_sem_programa_openqasm(monkeypatch, capsys, opcao):
    job = SimpleNamespace(
        id="job-1",
        estado=EstadoJob.CONCLUIDO,
        workflow=SimpleNamespace(versao=3),
        resultados=(ResultadoTarefa("t1", "sim", "exec-1", 2, (("0", 2),)),),
        falha=(SimpleNamespace(mensagem="falha segura") if opcao == "15" else None),
        estados_tarefas=MappingProxyType({"t1": "CONCLUIDO"}),
    )

    class Fachada:
        def exigir_identidade(self, _token):
            pass

        def submeter_job(self, _token, _workflow_id):
            return job

        def consultar_job(self, _token, _job_id):
            return job

        def listar_jobs(self, _token):
            return [job]

    monkeypatch.setattr("builtins.input", lambda _prompt: "id-1")
    _operar_job(Fachada(), "token", opcao)
    payload = json.loads(capsys.readouterr().out)
    job_payload = payload[0] if isinstance(payload, list) else payload
    assert job_payload["id"] == "job-1"
    assert job_payload["estado"] == "CONCLUIDO"
    assert job_payload["workflow_versao"] == 3
    assert job_payload["estados_tarefas"] == {"t1": "CONCLUIDO"}
    assert job_payload["falha"] == ("falha segura" if opcao == "15" else None)
    assert "programa_openqasm" not in json.dumps(job_payload)


def deve_recusar_simuladores_quando_extras_nao_estao_instalados(monkeypatch, capsys):
    import builtins

    importar_original = builtins.__import__

    def importar(nome, *args, **kwargs):
        if nome == "braket.circuits":
            raise ModuleNotFoundError("sem extras")
        return importar_original(nome, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importar)
    assert cli_main(["--simuladores"]) == 1
    assert "Simuladores indisponíveis" in capsys.readouterr().out


def deve_ativar_adapters_reais_com_flag_simuladores(monkeypatch):
    pytest.importorskip("openqasm3.parser")
    pytest.importorskip("qiskit")
    pytest.importorskip("qiskit_aer")
    pytest.importorskip("braket.circuits")

    class Fachada:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    argumentos_composicao = []
    monkeypatch.setattr(
        "qorc.ui.cli.compor_orquestracao",
        lambda *args: argumentos_composicao.extend(args) or Fachada(),
    )
    monkeypatch.setattr("qorc.ui.cli._executar_menu", lambda _fachada: None)
    assert cli_main(["--simuladores"]) == 0
    backends = argumentos_composicao[1].backends
    assert [backend.nome for backend in backends] == ["aer", "braket"]


def deve_mostrar_falha_segura_de_armazenamento_na_rota_de_job(monkeypatch, capsys):
    class Fachada:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def exigir_identidade(self, _token):
            pass

        def listar_jobs(self, _token):
            raise FalhaArmazenamento("detalhe interno")

        def encerrar_sessao(self, _token):
            pass

    monkeypatch.setattr("qorc.ui.cli.compor_orquestracao", lambda *_args: Fachada())
    respostas = iter(["2", "ana", "16", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(respostas))
    monkeypatch.setattr("qorc.ui.cli.getpass", lambda *_args: "SenhaSegura1!")
    monkeypatch.setattr("qorc.ui.cli.FabricaRepositoriosRAM", lambda: object())
    monkeypatch.setattr("qorc.ui.cli.FalhaArmazenamento", FalhaArmazenamento)
    # The fake facade can authenticate the login by returning its token.
    Fachada.abrir_sessao = lambda *_args: "token"

    assert cli_main([]) == 0
    saida = capsys.readouterr().out
    assert "Falha no armazenamento; operação não concluída." in saida
    assert "detalhe interno" not in saida
