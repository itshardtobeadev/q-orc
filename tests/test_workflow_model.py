from collections import UserDict
from dataclasses import FrozenInstanceError

import pytest

from qorc.business.model.workflow import (
    DefinicaoTarefa,
    DefinicaoWorkflow,
    MementoWorkflow,
    Workflow,
    WorkflowInvalido,
)

QASM_BELL = (
    'OPENQASM 3.0;\ninclude "stdgates.inc";\nqubit[2] q;\nbit[2] c;\n'
    "h q[0];\ncx q[0], q[1];\nc = measure q;\n"
)


def deve_aceitar_workflow_bell_com_tarefa_dependente():
    preparar = DefinicaoTarefa("preparar", QASM_BELL, 128)
    analisar = DefinicaoTarefa(
        "analisar", "OPENQASM 3.0;\nqubit q;\n", 64, ["preparar"]
    )

    definicao = DefinicaoWorkflow(
        "Experimento Bell", [preparar, analisar], "Teste de correlação"
    )
    workflow = Workflow("conta-01", definicao)

    assert workflow.proprietario_id == "conta-01"
    assert workflow.id
    assert workflow.versao == 1
    assert workflow.definicao.tarefas[0].programa_openqasm == QASM_BELL
    assert workflow.definicao.tarefas[1].dependencias == ("preparar",)


def deve_preservar_id_e_versao_fornecidos():
    definicao = DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)])
    workflow = Workflow("conta-01", definicao, "workflow-estavel", 4)

    assert workflow.id == "workflow-estavel"
    assert workflow.versao == 4


def deve_recusar_versao_sem_id():
    definicao = DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)])
    with pytest.raises(WorkflowInvalido, match="versão exige"):
        Workflow("conta-01", definicao, versao=2)


@pytest.mark.parametrize("valor", ["bell", {"bell": 1}, {"bell"}, UserDict()])
def deve_recusar_tarefas_que_nao_sejam_lista_ou_tupla(valor):
    with pytest.raises(WorkflowInvalido, match="tarefas"):
        DefinicaoWorkflow("Bell", valor)


@pytest.mark.parametrize("valor", ["bell", {"bell"}, {"bell"}, UserDict()])
def deve_recusar_dependencias_que_nao_sejam_lista_ou_tupla(valor):
    with pytest.raises(WorkflowInvalido, match="dependências"):
        DefinicaoTarefa("bell", QASM_BELL, 32, valor)


def deve_ocultar_dados_protegidos_de_todas_representacoes():
    segredos = [
        "NOME_SECRETO",
        "DESC_SECRETA",
        "ID_LOCAL",
        "DEP_SECRETA",
        "QASM_SECRETO",
        "43197",
    ]
    tarefa = DefinicaoTarefa("ID_LOCAL", "QASM_SECRETO", 43197)
    dependente = DefinicaoTarefa("ID_DEP", "QASM_SECRETO", 32, ["ID_LOCAL"])
    definicao = DefinicaoWorkflow("NOME_SECRETO", [tarefa, dependente], "DESC_SECRETA")
    workflow = Workflow("owner-42", definicao, "workflow-42", 3)

    for valor in (repr(tarefa), repr(definicao), repr(workflow)):
        assert not any(segredo in valor for segredo in segredos)
    assert "workflow-42" in repr(workflow)
    assert "versao=3" in repr(workflow)


def deve_recusar_nome_ausente():
    with pytest.raises(WorkflowInvalido, match="nome"):
        DefinicaoWorkflow("  ", [DefinicaoTarefa("bell", QASM_BELL, 32)])


def deve_recusar_lista_de_tarefas_vazia():
    with pytest.raises(WorkflowInvalido, match="tarefas"):
        DefinicaoWorkflow("Bell", [])


def deve_recusar_fonte_openqasm_vazia():
    with pytest.raises(WorkflowInvalido, match="OpenQASM"):
        DefinicaoTarefa("bell", " \n ", 32)


@pytest.mark.parametrize("valor", [None, " ", 1])
def deve_recusar_identificador_de_tarefa_invalido(valor):
    with pytest.raises(WorkflowInvalido, match="identificador de tarefa"):
        DefinicaoTarefa(valor, QASM_BELL, 32)


def deve_recusar_descricao_nao_textual():
    with pytest.raises(WorkflowInvalido, match="descrição"):
        DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)], 42)


@pytest.mark.parametrize(
    "tarefas", [[object()], [DefinicaoTarefa("bell", QASM_BELL, 32), object()]]
)
def deve_recusar_item_de_tarefa_invalido(tarefas):
    with pytest.raises(WorkflowInvalido, match="tarefa inválida"):
        DefinicaoWorkflow("Bell", tarefas)


def deve_recusar_identificador_de_dependencia_em_branco():
    with pytest.raises(WorkflowInvalido, match="dependência inválido"):
        DefinicaoTarefa("bell", QASM_BELL, 32, [" "])


def deve_recusar_proprietario_ausente():
    definicao = DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)])
    with pytest.raises(WorkflowInvalido, match="proprietário"):
        Workflow(" ", definicao)


def deve_recusar_definicao_ausente():
    with pytest.raises(WorkflowInvalido, match="definição"):
        Workflow("conta-01", None)


@pytest.mark.parametrize("versao", [0, -1, True, 1.5])
def deve_recusar_versao_invalida(versao):
    definicao = DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)])
    with pytest.raises(WorkflowInvalido, match="versão"):
        Workflow("conta-01", definicao, versao=versao)


@pytest.mark.parametrize("identificador", [" ", 1])
def deve_recusar_id_explicito_invalido(identificador):
    definicao = DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)])
    with pytest.raises(WorkflowInvalido, match="identificador de workflow"):
        Workflow("conta-01", definicao, identificador)


@pytest.mark.parametrize("shots", [0, -1, True, False, 1.5])
def deve_recusar_shots_nao_positivo_inteiro(shots):
    with pytest.raises(WorkflowInvalido, match="shots"):
        DefinicaoTarefa("bell", QASM_BELL, shots)


def deve_recusar_ids_de_tarefa_duplicados():
    with pytest.raises(WorkflowInvalido, match="identificadores"):
        DefinicaoWorkflow(
            "Bell",
            [
                DefinicaoTarefa("bell", QASM_BELL, 32),
                DefinicaoTarefa("bell", QASM_BELL, 64),
            ],
        )


def deve_recusar_dependencia_inexistente():
    with pytest.raises(WorkflowInvalido, match="dependência"):
        DefinicaoWorkflow(
            "Bell", [DefinicaoTarefa("medir", QASM_BELL, 32, ["ausente"])]
        )


def deve_recusar_dependencia_repetida():
    with pytest.raises(WorkflowInvalido, match="dependência"):
        DefinicaoWorkflow(
            "Bell",
            [
                DefinicaoTarefa("preparar", QASM_BELL, 32),
                DefinicaoTarefa("medir", QASM_BELL, 32, ["preparar", "preparar"]),
            ],
        )


def deve_recusar_autorreferencia():
    with pytest.raises(WorkflowInvalido, match="dependência"):
        DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32, ["bell"])])


def deve_recusar_ciclo_em_componente_desconectado():
    with pytest.raises(WorkflowInvalido, match="ciclo"):
        DefinicaoWorkflow(
            "Bell",
            [
                DefinicaoTarefa("independente", QASM_BELL, 32),
                DefinicaoTarefa("a", QASM_BELL, 32, ["b"]),
                DefinicaoTarefa("b", QASM_BELL, 32, ["a"]),
            ],
        )


def deve_copiar_entradas_mutaveis():
    dependencias = ["preparar"]
    tarefas = [
        DefinicaoTarefa("preparar", QASM_BELL, 32),
        DefinicaoTarefa("medir", QASM_BELL, 32, dependencias),
    ]
    definicao = DefinicaoWorkflow("Bell", tarefas)

    dependencias.append("inexistente")
    tarefas.clear()

    assert len(definicao.tarefas) == 2
    assert definicao.tarefas[1].dependencias == ("preparar",)


def deve_impedir_mutacao_dos_valores():
    tarefa = DefinicaoTarefa("bell", QASM_BELL, 32)
    definicao = DefinicaoWorkflow("Bell", [tarefa])

    with pytest.raises(FrozenInstanceError):
        tarefa.shots = 64
    with pytest.raises(FrozenInstanceError):
        definicao.nome = "Outro"


def deve_ocultar_programa_da_representacao_publica():
    tarefa = DefinicaoTarefa("bell", QASM_BELL, 32)
    definicao = DefinicaoWorkflow("Bell", [tarefa])
    workflow = Workflow("conta-01", definicao)

    assert QASM_BELL not in repr(tarefa)
    assert QASM_BELL not in repr(definicao)
    assert QASM_BELL not in repr(workflow)


def deve_criar_memento_immutavel_e_restaurar_nova_versao():
    definicao = DefinicaoWorkflow("Experimento", [DefinicaoTarefa("q", QASM_BELL, 8)])
    workflow = Workflow("conta", definicao, id="wf", versao=4)
    memento = workflow.criar_memento()
    restaurado = Workflow(
        "conta",
        DefinicaoWorkflow("Nova", [DefinicaoTarefa("q", QASM_BELL, 9)]),
        id="wf",
        versao=5,
    ).restaurar(memento)
    assert restaurado.definicao == definicao
    assert (restaurado.id, restaurado.proprietario_id, restaurado.versao) == (
        "wf",
        "conta",
        6,
    )
    assert QASM_BELL not in repr(memento)
    with pytest.raises(FrozenInstanceError):
        memento.definicao = definicao


def deve_rejeitar_memento_ou_restauracao_invalidos():
    with pytest.raises(WorkflowInvalido, match="memento"):
        MementoWorkflow(None)
    workflow = Workflow(
        "conta", DefinicaoWorkflow("Experimento", [DefinicaoTarefa("q", QASM_BELL, 8)])
    )
    with pytest.raises(WorkflowInvalido, match="memento"):
        workflow.restaurar(None)


@pytest.mark.parametrize(
    "construir",
    [
        lambda: DefinicaoTarefa("\ud800\udc00", QASM_BELL, 32),
        lambda: DefinicaoTarefa("bell", QASM_BELL + "\ud800\udc00", 32),
        lambda: DefinicaoTarefa("bell", QASM_BELL, 32, ["\ud800\udc00"]),
        lambda: DefinicaoWorkflow(
            "\ud800\udc00", [DefinicaoTarefa("bell", QASM_BELL, 32)]
        ),
        lambda: DefinicaoWorkflow(
            "Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)], "\ud800\udc00"
        ),
        lambda: Workflow(
            "\ud800\udc00",
            DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)]),
        ),
        lambda: Workflow(
            "owner",
            DefinicaoWorkflow("Bell", [DefinicaoTarefa("bell", QASM_BELL, 32)]),
            "\ud800\udc00",
        ),
    ],
)
def deve_recusar_surrogates_em_textos_do_modelo(construir):
    with pytest.raises(WorkflowInvalido, match="Unicode"):
        construir()
