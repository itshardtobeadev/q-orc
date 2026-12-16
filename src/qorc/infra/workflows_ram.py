"""Coleção RAM de workflows."""

from threading import Lock

from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    ConflitoVersaoWorkflow,
    SemMementoWorkflow,
    Workflow,
    WorkflowIndisponivel,
)


class ColecaoWorkflowsRAM:
    def __init__(self):
        self._workflows = {}
        self._mementos = {}
        self._lock = Lock()

    def adicionar(self, workflow: Workflow):
        with self._lock:
            if workflow.id in self._workflows:
                raise WorkflowIndisponivel("workflow indisponível")
            self._workflows[workflow.id] = workflow

    def buscar(self, proprietario_id: str, workflow_id: str):
        if not isinstance(workflow_id, str):
            raise WorkflowIndisponivel("workflow indisponível")
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if workflow is None or workflow.proprietario_id != proprietario_id:
                raise WorkflowIndisponivel("workflow indisponível")
            return workflow

    def listar(self, proprietario_id: str):
        with self._lock:
            return tuple(
                workflow
                for workflow in self._workflows.values()
                if workflow.proprietario_id == proprietario_id
            )

    def contar(self, proprietario_id: str):
        with self._lock:
            return sum(
                workflow.proprietario_id == proprietario_id
                for workflow in self._workflows.values()
            )

    def atualizar(
        self,
        proprietario_id: str,
        workflow_id: str,
        alteracao: AlteracaoWorkflow,
    ):
        if not isinstance(workflow_id, str):
            raise WorkflowIndisponivel("workflow indisponível")
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if workflow is None or workflow.proprietario_id != proprietario_id:
                raise WorkflowIndisponivel("workflow indisponível")
            if (
                type(alteracao.versao_esperada) is not int
                or workflow.versao != alteracao.versao_esperada
            ):
                raise ConflitoVersaoWorkflow("versão do workflow em conflito")
            atualizado = Workflow(
                proprietario_id,
                alteracao.definicao,
                id=workflow.id,
                versao=workflow.versao + 1,
            )
            self._mementos[workflow_id] = workflow.criar_memento()
            self._workflows[workflow_id] = atualizado
            return atualizado

    def desfazer(self, proprietario_id: str, workflow_id: str, versao_esperada: int):
        if not isinstance(workflow_id, str):
            raise WorkflowIndisponivel("workflow indisponível")
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if workflow is None or workflow.proprietario_id != proprietario_id:
                raise WorkflowIndisponivel("workflow indisponível")
            if type(versao_esperada) is not int or workflow.versao != versao_esperada:
                raise ConflitoVersaoWorkflow("versão do workflow em conflito")
            memento = self._mementos.get(workflow_id)
            if memento is None:
                raise SemMementoWorkflow("não há atualização para desfazer")
            restaurado = workflow.restaurar(memento)
            del self._mementos[workflow_id]
            self._workflows[workflow_id] = restaurado
            return restaurado

    def excluir(self, proprietario_id: str, workflow_id: str, versao_esperada: int):
        if not isinstance(workflow_id, str):
            raise WorkflowIndisponivel("workflow indisponível")
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if workflow is None or workflow.proprietario_id != proprietario_id:
                raise WorkflowIndisponivel("workflow indisponível")
            if type(versao_esperada) is not int or workflow.versao != versao_esperada:
                raise ConflitoVersaoWorkflow("versão do workflow em conflito")
            del self._workflows[workflow_id]
            self._mementos.pop(workflow_id, None)
