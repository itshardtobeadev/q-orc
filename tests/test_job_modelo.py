import pytest

from qorc.business.model.job import (
    Estado,
    EstadoJob,
    Job,
    ResultadoTarefa,
    estado_por_nome,
)
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow, Workflow


def job():
    workflow = Workflow(
        "titular", DefinicaoWorkflow("wf", (DefinicaoTarefa("t", "OPENQASM 3;", 2),))
    )
    return Job(workflow)


def test_estado_e_polimorfico_e_serializavel():
    inicial = job()
    ativo = inicial.transicionar(EstadoJob.EM_EXECUCAO)
    final = ativo.transicionar(EstadoJob.CONCLUIDO)
    assert inicial.estado.nome == "PENDENTE"
    assert estado_por_nome(final.estado.nome) == final.estado
    assert final.estado.nome == "CONCLUIDO"
    assert inicial.proprietario_id == "titular"


def test_transicao_terminal_nao_permite_reexecucao():
    final = job().transicionar(EstadoJob.EM_EXECUCAO).transicionar(EstadoJob.CONCLUIDO)
    with pytest.raises(ValueError):
        final.transicionar(EstadoJob.EM_EXECUCAO)


def test_resultado_exige_contagens_consistentes():
    with pytest.raises(ValueError):
        ResultadoTarefa("t", "backend", "id", 2, (("0", 1),))


@pytest.mark.parametrize(
    "args",
    [
        ("", "backend", "id", 1, (("0", 1),)),
        ("t", "", "id", 1, (("0", 1),)),
        ("t", "backend", 3, 1, (("0", 1),)),
        ("t", "backend", "id", True, (("0", 1),)),
        ("t", "backend", "id", 1, (("2", 1),)),
        ("t", "backend", "id", 1, (("0", True),)),
        ("t", "backend", "id", 1, (("0", 1), ("0", 0))),
        ("t", "backend", "id", 1, (("0", 1, 8),)),
        ("t", "backend", "id", 1, (1,)),
        ("t", "backend", "id", 1, "bad"),
    ],
)
def test_resultado_recusa_estruturas_e_valores_invalidos(args):
    with pytest.raises(ValueError):
        ResultadoTarefa(*args)


def test_job_recusa_estado_nao_concreto_e_estado_terminal_sem_reabertura():
    item = job()
    ativo = item.transicionar(estado_por_nome("EM_EXECUCAO"))
    final = ativo.transicionar(EstadoJob.CONCLUIDO)
    with pytest.raises(ValueError):
        final.transicionar(EstadoJob.FALHOU)


def test_job_copia_resultados_de_sequencia_para_snapshot_imutavel():
    resultado = ResultadoTarefa("t", "aer", "run-1", 2, (("0", 2),))
    fonte = [resultado]
    item = Job(job().workflow, resultados=fonte)

    fonte.clear()

    assert item.resultados == (resultado,)
    assert isinstance(item.resultados, tuple)


def test_job_recusa_estado_base():
    with pytest.raises(ValueError, match="estado de job inválido"):
        Job(job().workflow, estado=Estado())


@pytest.mark.parametrize("resultados", ["bad", (object(),)])
def test_job_recusa_resultados_invalidos(resultados):
    with pytest.raises(ValueError, match="resultados de job inválidos"):
        Job(job().workflow, resultados=resultados)


def test_job_propriedades_de_tarefa_ativa_e_estados_de_snapshot():
    from qorc.business.model.job import TarefaEmExecucao

    item = job()
    assert item.tarefa_id is item.backend is item.execucao_id is None
    assert item.estados_tarefas["t"] == "PENDENTE"
    ativo = item.transicionar(EstadoJob.EM_EXECUCAO).atualizar_tarefa(
        TarefaEmExecucao("t", "aer", "run-1")
    )
    assert (ativo.tarefa_id, ativo.backend, ativo.execucao_id) == ("t", "aer", "run-1")
    assert ativo.estados_tarefas["t"] == "EM_EXECUCAO"
    resultado = ResultadoTarefa("t", "aer", "run-1", 2, (("0", 2),))
    completado = ativo.transicionar(EstadoJob.EM_EXECUCAO, resultado=resultado)
    assert completado.estados_tarefas["t"] == "CONCLUIDA"
    assert (
        ativo.transicionar(EstadoJob.INTERROMPIDO).estados_tarefas["t"]
        == "INTERROMPIDA"
    )
    with pytest.raises(TypeError):
        ativo.estados_tarefas["t"] = "FALHOU"
    with pytest.raises(ValueError):
        item.atualizar_tarefa(TarefaEmExecucao("t"))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"workflow": None},
        {"id": ""},
        {"id": "\ud800"},
        {"revisao": -1},
        {"estado": "PENDENTE"},
    ],
)
def test_job_recusa_campos_invalidos(kwargs):
    with pytest.raises(ValueError):
        campos = {"workflow": job().workflow, **kwargs}
        Job(**campos)
