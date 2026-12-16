"""Operações de negócio sobre workflows do titular autenticado."""

from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    ResumoWorkflow,
    Workflow,
    WorkflowIndisponivel,
    WorkflowInvalido,
)


class ControleWorkflows:
    def __init__(self, colecao, exigir_identidade):
        self._colecao = colecao
        self._exigir_identidade = exigir_identidade

    def criar_workflow(self, token, definicao):
        identidade = self._exigir_identidade(token)
        workflow = Workflow(identidade.id, definicao)
        self._colecao.adicionar(workflow)
        return workflow

    def consultar_workflow(self, token, workflow_id):
        identidade = self._exigir_identidade(token)
        if not self._id_valido(workflow_id):
            raise WorkflowIndisponivel("workflow indisponível")
        return self._colecao.buscar(identidade.id, workflow_id)

    def listar_workflows(self, token):
        identidade = self._exigir_identidade(token)
        return tuple(
            ResumoWorkflow(workflow.id, workflow.definicao.nome, workflow.versao)
            for workflow in self._colecao.listar(identidade.id)
        )

    def contar_workflows(self, token):
        identidade = self._exigir_identidade(token)
        return self._colecao.contar(identidade.id)

    def atualizar_workflow(self, token, workflow_id, alteracao):
        identidade = self._exigir_identidade(token)
        if not self._id_valido(workflow_id):
            raise WorkflowIndisponivel("workflow indisponível")
        if not isinstance(alteracao, AlteracaoWorkflow):
            raise WorkflowInvalido("alteração de workflow inválida")
        return self._colecao.atualizar(identidade.id, workflow_id, alteracao)

    def excluir_workflow(self, token, workflow_id, versao_esperada):
        identidade = self._exigir_identidade(token)
        if not self._id_valido(workflow_id):
            raise WorkflowIndisponivel("workflow indisponível")
        if type(versao_esperada) is not int or versao_esperada < 1:
            raise WorkflowInvalido("versão esperada deve ser inteira positiva")
        self._colecao.excluir(identidade.id, workflow_id, versao_esperada)

    def desfazer_atualizacao_workflow(self, token, workflow_id, versao_esperada):
        identidade = self._exigir_identidade(token)
        if not self._id_valido(workflow_id):
            raise WorkflowIndisponivel("workflow indisponível")
        if type(versao_esperada) is not int or versao_esperada < 1:
            raise WorkflowInvalido("versão esperada deve ser inteira positiva")
        return self._colecao.desfazer(identidade.id, workflow_id, versao_esperada)

    @staticmethod
    def _id_valido(workflow_id):
        if not isinstance(workflow_id, str) or not workflow_id.strip():
            return False
        try:
            workflow_id.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return True
