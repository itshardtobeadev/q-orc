from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from qorc.business.control.execucao import (
    ConfiguracaoExecucao,
    PreferirBackend,
    SubmissaoTarefa,
)
from qorc.business.control.jobs import AcessoJobs, ControleJobs
from qorc.business.model.job import EstadoJob, Job
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow, Workflow


class Repo:
    def __init__(self):
        self.items = {}
        self.lock_acquired = True

    def adicionar(self, job):
        self.items[job.id] = job

    def salvar(self, job):
        self.items[job.id] = job
        return job

    def buscar(self, owner, job_id):
        job = self.items[job_id]
        if job.proprietario_id != owner:
            raise LookupError
        return job

    def listar(self, owner):
        return tuple(j for j in self.items.values() if j.proprietario_id == owner)

    @contextmanager
    def guardar_execucao(self, aguardar=True):
        yield self.lock_acquired


class Backend:
    def __init__(self, name="ok", compat=True, outcome=None):
        self.nome, self.compat, self.outcome, self.tasks = name, compat, outcome, []

    def compativel(self, task):
        return self.compat

    def submeter(self, task):
        self.tasks.append(task.id)
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return SubmissaoTarefa(
            task.id,
            lambda: self.outcome if self.outcome is not None else (("0", task.shots),),
        )


class Strategy:
    def __init__(self, chosen):
        self.chosen = chosen

    def escolher(self, task, backends):
        return self.chosen


def setup(backends=(), strategy=None, observers=(), tasks=None):
    workflow = Workflow(
        "owner",
        DefinicaoWorkflow(
            "flow",
            tasks
            or (
                DefinicaoTarefa("first", "OPENQASM 3;", 2),
                DefinicaoTarefa("second", "OPENQASM 3;", 2, ("first",)),
            ),
        ),
    )
    repo = Repo()
    access = AcessoJobs(
        lambda token, workflow_id: workflow, lambda token: SimpleNamespace(id="owner")
    )
    config = ConfiguracaoExecucao(
        tuple(backends), strategy or PreferirBackend("ok"), tuple(observers)
    )
    return ControleJobs(repo, access, config), repo


def test_dag_e_observer_com_falha_nao_cancela_e_getters_isolam_titular():
    backend = Backend()
    control, repo = setup(
        (backend,), observers=(lambda event: (_ for _ in ()).throw(RuntimeError()),)
    )
    result = control.submeter_job("token", "wf")
    assert backend.tasks == ["first", "second"]
    assert result.estado.nome == "CONCLUIDO" and result.revisao == 10
    assert control.consultar_job("token", result.id) == result
    assert control.listar_jobs("token") == (result,)


def test_strategy_nao_pode_escolher_backend_incompativel():
    bad = Backend("bad", compat=False)
    control, _ = setup((bad,), Strategy(bad))
    result = control.submeter_job("token", "wf")
    assert result.estado.nome == "FALHOU"
    assert result.falha == "Nenhum backend compatível"
    assert not bad.tasks


def deve_registrar_falha_quando_nao_ha_backend_compativel():
    controle, _ = setup()

    job = controle.submeter_job("token", "wf")

    assert job.falha == "Nenhum backend compatível"
    assert job.estados_tarefas["second"] == "PENDENTE"


def deve_isolar_detalhes_privados_de_falha_da_estrategia():
    class EstrategiaComFalha:
        def escolher(self, tarefa, backends):
            raise RuntimeError(tarefa.programa_openqasm)

    controle, _ = setup((Backend(),), EstrategiaComFalha())

    assert controle.submeter_job("token", "wf").falha == "Falha na execução da tarefa"


def test_contagens_invalidas_e_erro_privado_sao_sanitizados_sem_dependente():
    for outcome in ((("0", 1),), RuntimeError("segredo OpenQASM")):
        backend = Backend(outcome=outcome)
        control, _ = setup((backend,))
        result = control.submeter_job("token", "wf")
        assert result.estado.nome == "FALHOU"
        assert result.falha == "Falha na execução da tarefa"
        assert backend.tasks == ["first"]


def test_keyboard_interrupt_persistida_sem_retry():
    backend = Backend(outcome=KeyboardInterrupt())
    control, repo = setup((backend,))
    result = control.submeter_job("token", "wf")
    assert result.estado.nome == "INTERROMPIDO"
    assert repo.buscar("owner", result.id).estado == result.estado
    assert backend.tasks == ["first"]


@pytest.mark.parametrize("fase", ["job_criado", "job_iniciado"])
def test_keyboard_interrupt_no_observador_inicial_persiste_job_interrompido(fase):
    backend = Backend()

    def interromper(event):
        if event["tipo"] == fase:
            raise KeyboardInterrupt()

    control, repo = setup((backend,), observers=(interromper,))
    result = control.submeter_job("token", "wf")

    assert result.estado.nome == "INTERROMPIDO"
    assert repo.buscar("owner", result.id) == result
    assert backend.tasks == []


def test_keyboard_interrupt_no_observador_de_conclusao_preserva_sucesso():
    backend = Backend()

    def interromper(event):
        if event["tipo"] == "job_concluido":
            raise KeyboardInterrupt()

    control, repo = setup((backend,), observers=(interromper,))
    result = control.submeter_job("token", "wf")

    assert result.estado.nome == "CONCLUIDO"
    assert len(result.resultados) == 2
    assert repo.buscar("owner", result.id) == result


@pytest.mark.parametrize(
    ("outcome", "evento_terminal", "estado"),
    [
        (KeyboardInterrupt(), "job_interrompido", "INTERROMPIDO"),
        (RuntimeError(), "job_falhou", "FALHOU"),
    ],
)
def test_keyboard_interrupt_no_observador_terminal_preserva_estado_persistido(
    outcome, evento_terminal, estado
):
    backend = Backend(outcome=outcome)

    def interromper(event):
        if event["tipo"] == evento_terminal:
            raise KeyboardInterrupt()

    control, repo = setup((backend,), observers=(interromper,))
    result = control.submeter_job("token", "wf")

    assert result.estado.nome == estado
    assert repo.buscar("owner", result.id) == result


def test_consulta_recupera_job_nao_terminal_com_lock_e_rele_estado_vivo_sem_lock():
    control, repo = setup()
    workflow = control._acesso.consultar_workflow("token", "wf")
    stale = Job(workflow).transicionar(EstadoJob.EM_EXECUCAO)
    repo.adicionar(stale)
    recovered = control.consultar_job("token", stale.id)
    assert recovered.estado.nome == "INTERROMPIDO"
    assert control.consultar_job("token", stale.id).estado.nome == "INTERROMPIDO"
    live = Job(workflow).transicionar(EstadoJob.EM_EXECUCAO)
    repo.adicionar(live)
    repo.lock_acquired = False
    assert control.consultar_job("token", live.id).estado.nome == "EM_EXECUCAO"


def test_observadores_recebem_copias_e_estrategia_nao_revalida_compatibilidade():
    class SingleCheck(Backend):
        calls = set()

        def compativel(self, task):
            if task.id in self.calls:
                return False
            self.calls.add(task.id)
            return True

    backend = SingleCheck()
    observed = []

    def mutate(event):
        event["tipo"] = "corrompido"

    control, _ = setup((backend,), observers=(mutate, observed.append))
    result = control.submeter_job("token", "wf")
    assert result.estado.nome == "CONCLUIDO"
    assert backend.calls == {"first", "second"}
    assert observed[0]["tipo"] == "job_criado"


def test_backend_nome_invalido_e_ids_invalidos_sao_falhas_seguras():
    class InvalidName(Backend):
        def __init__(self):
            self.compat, self.outcome, self.tasks = True, None, []

        @property
        def nome(self):
            raise RuntimeError("QASM privado")

    control, _ = setup((InvalidName(),))
    assert control.submeter_job("token", "wf").falha == "Falha na execução da tarefa"
    for invalid in (None, "", "\ud800"):
        try:
            control.consultar_job("token", invalid)
        except LookupError:
            pass
        else:
            raise AssertionError("ID inválido foi aceito")


def test_falha_ao_obter_trava_nao_inicia_execucao():
    control, repo = setup()
    repo.lock_acquired = False
    try:
        control.submeter_job("token", "wf")
    except RuntimeError as error:
        assert "controle de execução" in str(error)
    else:
        raise AssertionError("trava ocupada foi ignorada")


@pytest.mark.parametrize("nome", [None, " ", "\ud800"])
def deve_recusar_backend_sem_nome_publicavel(nome):
    backend = Backend(nome)
    controle, _ = setup((backend,))

    job = controle.submeter_job("token", "wf")

    assert job.estado.nome == "FALHOU"
    assert not backend.tasks


class BackendComIdentificador(Backend):
    def __init__(self, identificador):
        super().__init__()
        self.identificador = identificador

    def submeter(self, task):
        return SubmissaoTarefa(self.identificador, lambda: (("0", task.shots),))


@pytest.mark.parametrize("identificador", [" ", {"segredo": "circuito"}, "\ud800"])
def deve_impedir_que_identificador_invalido_chegue_ao_observador(identificador):
    eventos = []
    controle, _ = setup(
        (BackendComIdentificador(identificador),), observers=(eventos.append,)
    )

    job = controle.submeter_job("token", "wf")

    assert job.estado.nome == "FALHOU"
    assert all(evento["tipo"] != "tarefa_submetida" for evento in eventos)


def deve_aceitar_backend_que_nao_fornece_identificador_externo():
    controle, _ = setup((BackendComIdentificador(None),))

    job = controle.submeter_job("token", "wf")

    assert job.estado.nome == "CONCLUIDO"
    assert all(resultado.execucao_id is None for resultado in job.resultados)


def deve_conservar_job_finalizado_enquanto_consulta_obtem_trava(monkeypatch):
    controle, repositorio = setup()
    workflow = controle._acesso.consultar_workflow("token", "wf")
    ativo = Job(workflow).transicionar(EstadoJob.EM_EXECUCAO)
    concluido = ativo.transicionar(EstadoJob.CONCLUIDO)
    leituras = iter((ativo, concluido))
    monkeypatch.setattr(repositorio, "buscar", lambda *_: next(leituras))

    assert controle.consultar_job("token", ativo.id) == concluido
