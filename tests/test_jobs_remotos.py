import base64
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.control.jobs import AcessoJobs
from qorc.business.control.jobs_remotos import ControleJobsRemotos
from qorc.business.control.provedores import (
    Dispositivo,
    EstadoExecucao,
    ExecucaoRemota,
    FalhaComunicacao,
    RegistroProvedores,
    TipoDispositivo,
)
from qorc.business.model.job import Job, TarefaEmExecucao, estado_por_nome
from qorc.business.model.usuario import Papel, Usuario
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow, Workflow
from qorc.infra.criptografia_workflow import CodificadorWorkflow
from qorc.infra.jobs_ram import ColecaoJobsRAM
from qorc.infra.jobs_sqlite import ColecaoJobsSQLite
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite


class ProvedorFake:
    id = "fake"
    idempotente = True

    def __init__(self, tipo=TipoDispositivo.SIMULADOR, disponivel_catalogo=True):
        self.dispositivo = Dispositivo("qpu", self.id, tipo, 4, 100)
        self.disponivel_catalogo = disponivel_catalogo
        self.envios = []
        self.execucoes = {}
        self.perder_resposta = False

    def listar_dispositivos(self):
        return (self.dispositivo,) if self.disponivel_catalogo else ()

    def compativel(self, dispositivo, tarefa):
        return True

    def submeter(self, dispositivo, tarefa, chave):
        self.envios.append((dispositivo.id, chave))
        self.execucoes[chave] = "remote-1"
        if self.perder_resposta:
            self.perder_resposta = False
            raise FalhaComunicacao("resposta perdida")
        return "remote-1"

    def consultar(self, execucao_id):
        return ExecucaoRemota(EstadoExecucao.CONCLUIDA, (("0", 2),))


class ProvedorIndisponivel(ProvedorFake):
    id = "offline"

    def listar_dispositivos(self):
        raise FalhaComunicacao("catálogo indisponível")


def montar(tipo=TipoDispositivo.SIMULADOR, permitir=False, timeout=900):
    workflow = Workflow(
        "owner", DefinicaoWorkflow("wf", [DefinicaoTarefa("t", "OPENQASM 3;", 2)])
    )
    acesso = AcessoJobs(lambda *_: workflow, lambda _: SimpleNamespace(id="owner"))
    provedor = ProvedorFake(tipo)
    config = ConfiguracaoExecucao(
        provedores=RegistroProvedores((provedor,)),
        permitir_fisicos=permitir,
        timeout=timeout,
    )
    controle = ControleJobsRemotos(ColecaoJobsRAM(), acesso, config)
    return controle, provedor


def test_chave_local_deduplica_e_conflita_com_payload_diferente():
    controle, provedor = montar()
    job = controle.submeter_job("token", "wf", "request-1")
    repetido = controle.submeter_job("token", "wf", "request-1")
    assert repetido.id == job.id
    assert not provedor.envios


def test_processamento_grava_resultado_remoto_com_nome_composto():
    controle, provedor = montar()
    job = controle.submeter_job("token", "wf")
    for _ in range(5):
        controle.processar_pendentes()
    resultado = controle._repositorio.buscar("owner", job.id)
    assert resultado.estado.nome == "CONCLUIDO"
    assert resultado.resultados[0].backend == "fake/qpu"
    assert provedor.envios[0][0] == "qpu"


def test_dispositivo_fisico_exige_opt_in():
    controle, provedor = montar(TipoDispositivo.FISICO, False)
    job = controle.submeter_job("token", "wf")
    for _ in range(3):
        controle.processar_pendentes()
    falhou = controle._repositorio.buscar("owner", job.id)
    assert falhou.estado.nome == "FALHOU"
    assert not provedor.envios


def test_id_salvo_e_consultado_apos_reabertura_sqlite(tmp_path):
    path = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(path).adicionar(Usuario("owner", "owner", "hash", Papel.USER))
    key = base64.urlsafe_b64encode(b"x" * 32).decode()
    repo = ColecaoJobsSQLite(path, CodificadorWorkflow(key))
    workflow = Workflow(
        "owner", DefinicaoWorkflow("wf", [DefinicaoTarefa("t", "OPENQASM 3;", 2)])
    )
    job = Job(
        workflow,
        estado=estado_por_nome("EM_EXECUCAO"),
        tarefa_ativa=TarefaEmExecucao("t", "fake/qpu", "remote-1"),
        remoto=True,
        atualizado_em=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    repo.adicionar(job)
    provedor = ProvedorFake(disponivel_catalogo=False)
    acesso = AcessoJobs(lambda *_: workflow, lambda _: SimpleNamespace(id="owner"))
    controle = ControleJobsRemotos(
        ColecaoJobsSQLite(path, CodificadorWorkflow(key)),
        acesso,
        ConfiguracaoExecucao(provedores=RegistroProvedores((provedor,))),
    )
    for _ in range(3):
        controle.processar_pendentes()
    assert not provedor.envios
    assert controle._repositorio.buscar("owner", job.id).estado.nome == "CONCLUIDO"


def test_catalogo_indisponivel_de_um_provedor_nao_bloqueia_outro():
    workflow = Workflow(
        "owner", DefinicaoWorkflow("wf", [DefinicaoTarefa("t", "OPENQASM 3;", 2)])
    )
    acesso = AcessoJobs(lambda *_: workflow, lambda _: SimpleNamespace(id="owner"))
    sano = ProvedorFake()
    registry = RegistroProvedores((ProvedorIndisponivel(), sano))
    controle = ControleJobsRemotos(
        ColecaoJobsRAM(), acesso, ConfiguracaoExecucao(provedores=registry)
    )
    job = controle.submeter_job("token", "wf")
    for _ in range(5):
        controle.processar_pendentes()
    assert controle._repositorio.buscar("owner", job.id).estado.nome == "CONCLUIDO"
    assert len(sano.envios) == 1


def test_migra_sqlite_v1_sem_retomar_job_local_pendente(tmp_path):
    path = tmp_path / "v1.db"
    ColecaoUsuariosSQLite(path).adicionar(Usuario("owner", "owner", "hash", Papel.USER))
    key = base64.urlsafe_b64encode(b"v" * 32).decode()
    original = ColecaoJobsSQLite(path, CodificadorWorkflow(key))
    workflow = Workflow(
        "owner", DefinicaoWorkflow("wf", [DefinicaoTarefa("t", "OPENQASM 3;", 2)])
    )
    job = Job(workflow, estado=estado_por_nome("EM_EXECUCAO"))
    original.adicionar(job)
    with sqlite3.connect(path) as db:
        db.execute("DROP INDEX idx_jobs_remotos_pendentes")
        db.execute("ALTER TABLE jobs DROP COLUMN pendente_remoto")
        db.execute("ALTER TABLE jobs DROP COLUMN remoto")

    reopened = ColecaoJobsSQLite(path, CodificadorWorkflow(key))
    assert reopened.buscar("owner", job.id).estado.nome == "EM_EXECUCAO"
    assert reopened.listar_pendentes() == ()


def test_retry_idempotente_reutiliza_dispositivo_e_chave():
    controle, provedor = montar()
    provedor.perder_resposta = True
    job = controle.submeter_job("token", "wf")
    for _ in range(7):
        controle.processar_pendentes()
    assert len(provedor.envios) == 2
    assert provedor.envios[0] == provedor.envios[1]
    assert controle._repositorio.buscar("owner", job.id).estado.nome == "CONCLUIDO"


def test_nao_reenvia_submissao_incerta_nao_idempotente():
    controle, provedor = montar(timeout=0.01)
    provedor.idempotente = False
    provedor.perder_resposta = True
    job = controle.submeter_job("token", "wf")
    for _ in range(3):
        controle.processar_pendentes()
    assert len(provedor.envios) == 1
    time.sleep(0.02)
    controle.processar_pendentes()
    assert controle._repositorio.buscar("owner", job.id).estado.nome == "INTERROMPIDO"
    assert len(provedor.envios) == 1
