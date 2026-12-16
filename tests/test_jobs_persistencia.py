import base64
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

import qorc.infra.jobs_sqlite as jobs_sqlite
from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.job import (
    Job,
    ResultadoTarefa,
    TarefaEmExecucao,
    estado_por_nome,
)
from qorc.business.model.usuario import Papel, Usuario
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow, Workflow
from qorc.business.repositorios import ConflitoRevisaoJob, JobIndisponivel
from qorc.infra.criptografia_workflow import CodificadorWorkflow
from qorc.infra.jobs_ram import ColecaoJobsRAM
from qorc.infra.jobs_sqlite import ColecaoJobsSQLite
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite
from qorc.infra.workflows_sqlite import ColecaoWorkflowsSQLite

CHAVE = base64.urlsafe_b64encode(b"j" * 32).decode()


def _job():
    wf = Workflow(
        "dono",
        DefinicaoWorkflow("segredo", [DefinicaoTarefa("t", "OPENQASM 3.0;", 2)]),
        "wf",
    )
    return Job(wf)


def test_ram_isola_owner_e_exige_revisao_sequencial():
    repo = ColecaoJobsRAM()
    job = _job()
    repo.adicionar(job)
    with pytest.raises(ValueError):
        repo.adicionar(job)
    with pytest.raises(JobIndisponivel):
        repo.buscar("outro", job.id)
    salvo = job.transicionar(estado_por_nome("EM_EXECUCAO"))
    repo.salvar(salvo)
    assert repo.listar("dono") == (salvo,)
    assert repo.listar("outro") == ()
    with pytest.raises(JobIndisponivel):
        repo.salvar(Job(job.workflow, id="ausente", revisao=1))
    with pytest.raises(ConflitoRevisaoJob):
        repo.salvar(salvo)


def test_sqlite_cifra_reabre_isola_e_detecta_tamper(tmp_path):
    caminho = tmp_path / "jobs.db"
    usuarios = ColecaoUsuariosSQLite(caminho)
    usuarios.adicionar(Usuario("dono", "dono", "hash", Papel.USER))
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    repo.adicionar(job)
    resultado = ResultadoTarefa("t", "local", "exec-1", 2, (("00", 2),))
    atualizado = job.transicionar(estado_por_nome("EM_EXECUCAO"), resultado=resultado)
    repo.salvar(atualizado)
    assert repo.listar("dono") == (atualizado,)
    assert repo.listar("outro") == ()
    assert (
        ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).buscar("dono", job.id)
        == atualizado
    )
    assert ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).listar("dono") == (
        atualizado,
    )
    with sqlite3.connect(caminho) as db:
        envelope = db.execute("SELECT envelope FROM jobs").fetchone()[0]
    assert b"segredo" not in envelope and b"exec-1" not in envelope
    with pytest.raises(JobIndisponivel):
        repo.buscar("outro", job.id)
    with sqlite3.connect(caminho) as db:
        db.execute(
            "UPDATE jobs SET envelope=?", (envelope[:-1] + bytes([envelope[-1] ^ 1]),)
        )
    with pytest.raises(Exception):
        repo.buscar("dono", job.id)


def test_sqlite_reabre_tarefa_ativa_com_revisao_e_estado(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    repo.adicionar(job)
    executando = job.transicionar(estado_por_nome("EM_EXECUCAO"))
    repo.salvar(executando)
    ativa = executando.atualizar_tarefa(
        TarefaEmExecucao("t", "backend-local", "external-42")
    )
    repo.salvar(ativa)

    reaberto = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).buscar(
        "dono", job.id
    )
    assert reaberto.revisao == ativa.revisao
    assert reaberto.tarefa_ativa == TarefaEmExecucao(
        "t", "backend-local", "external-42"
    )
    assert reaberto.estados_tarefas == {"t": "EM_EXECUCAO"}


def test_sqlite_chave_errada_ausencia_e_duplicidade(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    with pytest.raises(JobIndisponivel):
        repo.buscar("dono", "desconhecido")
    repo.adicionar(job)
    with pytest.raises(FalhaArmazenamento):
        ColecaoJobsSQLite(
            caminho, CodificadorWorkflow(base64.urlsafe_b64encode(b"x" * 32).decode())
        ).buscar("dono", job.id)
    with pytest.raises(FalhaArmazenamento):
        repo.adicionar(job)
    assert repo.buscar("dono", job.id) == job


def test_job_recusa_chave_divergente_antes_de_alterar_conteudo(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    job = _job()
    ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).adicionar(job)
    errada = CodificadorWorkflow(base64.urlsafe_b64encode(b"x" * 32).decode())
    with pytest.raises(FalhaArmazenamento):
        ColecaoJobsSQLite(caminho, errada).adicionar(_job())
    atualizado = job.transicionar(estado_por_nome("EM_EXECUCAO"))
    with pytest.raises(FalhaArmazenamento):
        ColecaoJobsSQLite(caminho, errada).salvar(atualizado)
    assert (
        ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).buscar("dono", job.id)
        == job
    )


def test_verificador_compartilhado_workflow_job_em_ambas_ordens(tmp_path):
    for ordem in ("workflow", "job"):
        caminho = tmp_path / f"{ordem}.db"
        ColecaoUsuariosSQLite(caminho).adicionar(
            Usuario("dono", "dono", "hash", Papel.USER)
        )
        codificador = CodificadorWorkflow(CHAVE)
        if ordem == "workflow":
            ColecaoWorkflowsSQLite(caminho, codificador).adicionar(_job().workflow)
            ColecaoJobsSQLite(caminho, codificador).adicionar(_job())
        else:
            ColecaoJobsSQLite(caminho, codificador).adicionar(_job())
            ColecaoWorkflowsSQLite(caminho, codificador).adicionar(_job().workflow)


def test_verificador_ausente_com_jobs_recusa_reconfiguracao(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).adicionar(_job())
    with sqlite3.connect(caminho) as db:
        db.execute("DELETE FROM verificador_workflows")
    with pytest.raises(FalhaArmazenamento):
        ColecaoJobsSQLite(
            caminho, CodificadorWorkflow(base64.urlsafe_b64encode(b"x" * 32).decode())
        ).adicionar(_job())


def test_salvar_job_autentica_revisao_anterior(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    repo.adicionar(job)
    with sqlite3.connect(caminho) as db:
        envelope = db.execute(
            "SELECT envelope FROM jobs WHERE id=?", (job.id,)
        ).fetchone()[0]
        db.execute(
            "UPDATE jobs SET envelope=? WHERE id=?",
            (envelope[:-1] + bytes([envelope[-1] ^ 1]), job.id),
        )
    with pytest.raises(FalhaArmazenamento):
        repo.salvar(job.transicionar(estado_por_nome("EM_EXECUCAO")))


def test_rollback_primeira_gravacao_job_quando_insert_ignorado(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_job BEFORE INSERT ON jobs BEGIN SELECT RAISE(IGNORE); END"
        )
    with pytest.raises(FalhaArmazenamento):
        ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE)).adicionar(_job())
    with sqlite3.connect(caminho) as db:
        assert (
            db.execute("SELECT count(*) FROM verificador_workflows").fetchone()[0] == 0
        )


def test_update_ignorado_job_falha_sem_alterar_revisao(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    repo.adicionar(job)
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_update BEFORE UPDATE ON jobs BEGIN SELECT RAISE(IGNORE); END"
        )
    with pytest.raises(FalhaArmazenamento):
        repo.salvar(job.transicionar(estado_por_nome("EM_EXECUCAO")))
    assert repo.buscar("dono", job.id) == job


def test_sqlite_cas_concorrente_e_rollback_nao_perde_job(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    repo.adicionar(job)
    atualizacao = job.transicionar(estado_por_nome("EM_EXECUCAO"))

    def salvar():
        try:
            repo.salvar(atualizacao)
            return "salvou"
        except ConflitoRevisaoJob:
            return "conflito"

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = tuple(pool.map(lambda _: salvar(), range(2)))
    assert sorted(resultados) == ["conflito", "salvou"]
    with pytest.raises(JobIndisponivel):
        repo.salvar(Job(_job().workflow, id="ausente", revisao=1))
    assert repo.buscar("dono", job.id).revisao == 1


def test_sqlite_converte_falhas_de_conexao_e_preserva_falha_de_codificacao(
    tmp_path, monkeypatch
):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    repo.adicionar(job)

    def falha_sql(*args, **kwargs):
        raise sqlite3.OperationalError("db indisponível")

    monkeypatch.setattr(jobs_sqlite.sqlite3, "connect", falha_sql)
    with pytest.raises(FalhaArmazenamento):
        ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    with pytest.raises(FalhaArmazenamento):
        repo.salvar(job.transicionar(estado_por_nome("EM_EXECUCAO")))
    monkeypatch.undo()

    def falha_codificador(*args, **kwargs):
        raise FalhaArmazenamento("falha de chave")

    repo._codificador._decifrar = falha_codificador
    with pytest.raises(FalhaArmazenamento, match="falha de chave"):
        repo.buscar("dono", job.id)


def test_trava_sqlite_exclusiva_entre_instancias_sem_bloquear_crud(tmp_path):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    primeira = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    segunda = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    job = _job()
    primeira.adicionar(job)
    with primeira.guardar_execucao() as adquirida:
        assert adquirida is True
        assert primeira.buscar("dono", job.id) == job
        with segunda.guardar_execucao(aguardar=False) as outra_adquiriu:
            assert outra_adquiriu is False
    with segunda.guardar_execucao(aguardar=False) as adquirida:
        assert adquirida is True


def test_trava_ram_nao_bloqueia_crud_e_suporta_tentativa_nao_bloqueante():
    repo = ColecaoJobsRAM()
    with repo.guardar_execucao() as adquirida:
        assert adquirida is True
        with repo.guardar_execucao(aguardar=False) as outra_adquiriu:
            assert outra_adquiriu is False


def test_leituras_sqlite_convertem_banco_removido_em_falha_armazenamento(
    tmp_path,
):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))
    caminho.unlink()
    for ler in (lambda: repo.buscar("dono", "ausente"), lambda: repo.listar("dono")):
        with pytest.raises(FalhaArmazenamento):
            ler()


def test_trava_sqlite_traduz_falha_que_nao_e_busy(tmp_path, monkeypatch):
    caminho = tmp_path / "jobs.db"
    ColecaoUsuariosSQLite(caminho).adicionar(
        Usuario("dono", "dono", "hash", Papel.USER)
    )
    repo = ColecaoJobsSQLite(caminho, CodificadorWorkflow(CHAVE))

    def falha_sql(*args, **kwargs):
        raise sqlite3.OperationalError("falha inesperada")

    monkeypatch.setattr(jobs_sqlite.sqlite3, "connect", falha_sql)
    with pytest.raises(FalhaArmazenamento):
        with repo.guardar_execucao(aguardar=False):
            pytest.fail("não deveria adquirir a trava")
