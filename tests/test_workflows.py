from concurrent.futures import ThreadPoolExecutor

import pytest

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.control.workflows import ControleWorkflows
from qorc.business.model.erros import SessaoNecessaria
from qorc.business.model.usuario import DadosCadastro
from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    ConflitoVersaoWorkflow,
    DefinicaoTarefa,
    DefinicaoWorkflow,
    SemMementoWorkflow,
    Workflow,
    WorkflowIndisponivel,
)
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.workflows_ram import ColecaoWorkflowsRAM

QASM = "OPENQASM 3.0;\nqubit q;\nbit c;\nh q;\nc = measure q;\n"


def preparar_controles():
    contas = ColecaoUsuariosRAM()
    autenticacao = ControleAutenticacao(
        contas.buscar_por_login, contas.registrar_evento
    )
    controle_usuarios = ControleUsuarios(contas, autenticacao.exigir_administrador)
    controle_usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))
    token_admin = autenticacao.abrir_sessao("admin", "AdminSegura1!")
    controle_usuarios.cadastrar(token_admin, DadosCadastro("ana", "SenhaSegura1!"))
    token_ana = autenticacao.abrir_sessao("ana", "SenhaSegura1!")
    controle_workflows = ControleWorkflows(
        ColecaoWorkflowsRAM(), autenticacao.exigir_identidade
    )
    return autenticacao, controle_workflows, token_admin, token_ana


def definicao(nome, shots=128):
    return DefinicaoWorkflow(nome, [DefinicaoTarefa("bell", QASM, shots)])


def deve_criar_workflow_titular_e_versao_inicial():
    _, controle, _, token = preparar_controles()

    workflow = controle.criar_workflow(token, definicao("Bell"))

    assert workflow.proprietario_id
    assert workflow.id
    assert workflow.versao == 1
    assert workflow.definicao.nome == "Bell"


def deve_manter_identificador_unico_globalmente():
    colecao = ColecaoWorkflowsRAM()
    workflow = Workflow("titular-1", definicao("Bell"), id="id-global")
    colecao.adicionar(workflow)

    with pytest.raises(WorkflowIndisponivel):
        colecao.adicionar(Workflow("titular-2", definicao("Outro"), id="id-global"))


def deve_recusar_id_nao_textual_na_colecao():
    colecao = ColecaoWorkflowsRAM()

    with pytest.raises(WorkflowIndisponivel):
        colecao.buscar("titular", [])
    with pytest.raises(WorkflowIndisponivel):
        colecao.atualizar("titular", [], AlteracaoWorkflow(1, definicao("B")))
    with pytest.raises(WorkflowIndisponivel):
        colecao.excluir("titular", [], 1)


def deve_rejeitar_criacao_sem_sessao():
    _, controle, _, _ = preparar_controles()

    with pytest.raises(SessaoNecessaria):
        controle.criar_workflow("token-forjado", definicao("Bell"))


def deve_listar_contar_e_consultar_apenas_workflows_proprios():
    _, controle, token_admin, token_ana = preparar_controles()
    admin_workflow = controle.criar_workflow(token_admin, definicao("Admin Bell"))
    ana_workflow = controle.criar_workflow(token_ana, definicao("Ana Bell"))

    resumos = controle.listar_workflows(token_admin)

    assert [(resumo.id, resumo.nome, resumo.versao) for resumo in resumos] == [
        (admin_workflow.id, "Admin Bell", 1)
    ]
    assert controle.contar_workflows(token_admin) == 1
    assert controle.consultar_workflow(token_ana, ana_workflow.id) == ana_workflow
    assert not hasattr(resumos[0], "programa_openqasm")


def deve_devolver_mesma_indisponibilidade_para_alheio_e_ausente():
    _, controle, token_admin, token_ana = preparar_controles()
    workflow = controle.criar_workflow(token_admin, definicao("Privado"))

    with pytest.raises(WorkflowIndisponivel) as alheio:
        controle.consultar_workflow(token_ana, workflow.id)
    with pytest.raises(WorkflowIndisponivel) as ausente:
        controle.consultar_workflow(token_ana, "id-ausente")

    assert str(alheio.value) == str(ausente.value)


def deve_tratar_id_malformado_com_indisponibilidade():
    _, controle, _, token = preparar_controles()

    with pytest.raises(WorkflowIndisponivel):
        controle.consultar_workflow(token, [])
    with pytest.raises(WorkflowIndisponivel):
        controle.atualizar_workflow(token, [], None)
    with pytest.raises(WorkflowIndisponivel):
        controle.excluir_workflow(token, [], 1)


def deve_uniformizar_surrogate_no_id_consultado_atualizado_ou_excluido():
    _, controle, _, token = preparar_controles()

    with pytest.raises(WorkflowIndisponivel):
        controle.consultar_workflow(token, "wf\ud800")
    with pytest.raises(WorkflowIndisponivel):
        controle.atualizar_workflow(token, "wf\ud800", None)
    with pytest.raises(WorkflowIndisponivel):
        controle.excluir_workflow(token, "wf\ud800", 1)


def deve_recusar_objeto_de_alteracao_invalido():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))

    with pytest.raises(ValueError, match="alteração"):
        controle.atualizar_workflow(token, workflow.id, None)


def deve_atualizar_definicao_incrementando_versao():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))

    atualizado = controle.atualizar_workflow(
        token, workflow.id, AlteracaoWorkflow(1, definicao("Bell 2", 256))
    )

    assert atualizado.id == workflow.id
    assert atualizado.proprietario_id == workflow.proprietario_id
    assert atualizado.versao == 2
    assert atualizado.definicao.nome == "Bell 2"


def deve_desfazer_uma_atualizacao_com_identidade_e_versao_novas():
    _, controle, _, token = preparar_controles()
    original = controle.criar_workflow(token, definicao("Original"))
    atualizado = controle.atualizar_workflow(
        token, original.id, AlteracaoWorkflow(1, definicao("Nova"))
    )

    restaurado = controle.desfazer_atualizacao_workflow(
        token, original.id, atualizado.versao
    )

    assert restaurado.id == original.id
    assert restaurado.proprietario_id == original.proprietario_id
    assert restaurado.versao == 3
    assert restaurado.definicao == original.definicao
    with pytest.raises(SemMementoWorkflow):
        controle.desfazer_atualizacao_workflow(token, original.id, restaurado.versao)


def deve_recusar_desfazer_workflow_de_outro_titular():
    _, controle, token_admin, token_ana = preparar_controles()
    workflow = controle.criar_workflow(token_admin, definicao("Privado"))
    atualizado = controle.atualizar_workflow(
        token_admin, workflow.id, AlteracaoWorkflow(1, definicao("Nova"))
    )
    with pytest.raises(WorkflowIndisponivel):
        controle.desfazer_atualizacao_workflow(
            token_ana, workflow.id, atualizado.versao
        )


def deve_serializar_desfazeres_concorrentes_e_consumir_memento_uma_vez():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Original"))
    atualizado = controle.atualizar_workflow(
        token, workflow.id, AlteracaoWorkflow(1, definicao("Nova"))
    )

    def desfazer():
        try:
            return controle.desfazer_atualizacao_workflow(
                token, workflow.id, atualizado.versao
            ).versao
        except ConflitoVersaoWorkflow:
            return "conflito"

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(lambda _: desfazer(), range(2)))
    assert sorted(str(resultado) for resultado in resultados) == ["3", "conflito"]


def deve_validar_id_e_versao_ao_desfazer():
    _, controle, _, token = preparar_controles()
    with pytest.raises(WorkflowIndisponivel):
        controle.desfazer_atualizacao_workflow(token, [], 1)
    workflow = controle.criar_workflow(token, definicao("Bell"))
    with pytest.raises(ValueError, match="versão esperada"):
        controle.desfazer_atualizacao_workflow(token, workflow.id, True)
    with pytest.raises(WorkflowIndisponivel):
        controle._colecao.desfazer("titular", [], 1)


def deve_preservar_workflow_em_conflito_de_versao():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))
    controle.atualizar_workflow(
        token, workflow.id, AlteracaoWorkflow(1, definicao("Novo"))
    )

    with pytest.raises(ConflitoVersaoWorkflow):
        controle.atualizar_workflow(
            token, workflow.id, AlteracaoWorkflow(1, definicao("Perdido"))
        )

    assert controle.consultar_workflow(token, workflow.id).definicao.nome == "Novo"


def deve_impedir_atualizar_ou_excluir_workflow_alheio():
    _, controle, token_admin, token_ana = preparar_controles()
    workflow = controle.criar_workflow(token_admin, definicao("Privado"))

    with pytest.raises(WorkflowIndisponivel):
        controle.atualizar_workflow(
            token_ana, workflow.id, AlteracaoWorkflow(1, definicao("Alterado"))
        )
    with pytest.raises(WorkflowIndisponivel):
        controle.excluir_workflow(token_ana, workflow.id, 1)

    assert controle.consultar_workflow(token_admin, workflow.id) == workflow


def deve_excluir_apenas_com_versao_corrente():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))

    with pytest.raises(ConflitoVersaoWorkflow):
        controle.excluir_workflow(token, workflow.id, 2)
    controle.excluir_workflow(token, workflow.id, 1)

    assert controle.contar_workflows(token) == 0
    with pytest.raises(WorkflowIndisponivel):
        controle.consultar_workflow(token, workflow.id)


def deve_rejeitar_versao_de_exclusao_invalida():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))

    with pytest.raises(ValueError, match="versão esperada"):
        controle.excluir_workflow(token, workflow.id, True)

    assert controle.consultar_workflow(token, workflow.id) == workflow


def deve_resolver_atualizacoes_concorrentes_atomicamente():
    _, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))

    def atualizar(nome):
        try:
            controle.atualizar_workflow(
                token, workflow.id, AlteracaoWorkflow(1, definicao(nome))
            )
            return "atualizado"
        except ConflitoVersaoWorkflow:
            return "conflito"

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(atualizar, ["A", "B"]))

    assert sorted(resultados) == ["atualizado", "conflito"]
    assert controle.consultar_workflow(token, workflow.id).versao == 2


def deve_impedir_acesso_com_sessao_revogada():
    autenticacao, controle, _, token = preparar_controles()
    workflow = controle.criar_workflow(token, definicao("Bell"))
    autenticacao.encerrar_sessao(token)

    with pytest.raises(SessaoNecessaria):
        controle.consultar_workflow(token, workflow.id)


def deve_rejeitar_versao_esperada_booleana():
    with pytest.raises(ValueError, match="versão esperada"):
        AlteracaoWorkflow(True, definicao("Bell"))


def deve_rejeitar_definicao_ausente_em_alteracao():
    with pytest.raises(ValueError, match="definição"):
        AlteracaoWorkflow(1, None)


def deve_contar_zero_workflows():
    _, controle, _, token = preparar_controles()

    assert controle.contar_workflows(token) == 0
