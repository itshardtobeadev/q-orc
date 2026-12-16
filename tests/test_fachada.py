import pytest

from qorc.business.control.fachada import FacadeSingletonController
from qorc.business.control.workflows import ControleWorkflows
from qorc.business.model.usuario import IdentidadeAutenticada, Papel
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow
from qorc.infra.workflows_ram import ColecaoWorkflowsRAM


class Delegado:
    def __init__(self, resultados=None):
        self.resultados = resultados or {}
        self.chamadas = []

    def __getattr__(self, nome):
        def metodo(*args):
            self.chamadas.append((nome, args))
            return self.resultados.get(nome, nome)

        return metodo


@pytest.fixture
def dependencias():
    return Delegado(), Delegado(), Delegado()


def deve_ativar_e_desativar_fachada_em_contexto(dependencias):
    autenticacao, usuarios, workflows = dependencias
    with FacadeSingletonController.compor(autenticacao, usuarios, workflows) as fachada:
        assert fachada.abrir_sessao("ana", "segredo") == "abrir_sessao"
    with pytest.raises(RuntimeError, match="composição"):
        fachada.abrir_sessao("ana", "segredo")


def deve_rejeitar_composicao_concorrente_e_construcao_direta(dependencias):
    autenticacao, usuarios, workflows = dependencias
    with FacadeSingletonController.compor(autenticacao, usuarios, workflows):
        with pytest.raises(RuntimeError, match="ativa"):
            with FacadeSingletonController.compor(autenticacao, usuarios, workflows):
                pass
        with pytest.raises(RuntimeError, match="compor"):
            FacadeSingletonController(autenticacao, usuarios, workflows)


def deve_liberar_composicao_apos_excecao(dependencias):
    autenticacao, usuarios, workflows = dependencias
    with pytest.raises(ValueError):
        with FacadeSingletonController.compor(autenticacao, usuarios, workflows):
            raise ValueError("interrompido")

    with FacadeSingletonController.compor(autenticacao, usuarios, workflows):
        pass


def deve_delegar_operacoes_sem_guardar_token(dependencias):
    autenticacao, usuarios, workflows = dependencias
    with FacadeSingletonController.compor(autenticacao, usuarios, workflows) as fachada:
        chamadas_esperadas = [
            ("abrir_sessao", ("ana", "Senha1!a")),
            ("encerrar_sessao", ("token",)),
            ("exigir_identidade", ("token",)),
            ("exigir_administrador", ("token",)),
        ]
        assert fachada.abrir_sessao("ana", "Senha1!a") == "abrir_sessao"
        fachada.encerrar_sessao("token")
        fachada.exigir_identidade("token")
        fachada.exigir_administrador("token")
        assert fachada.inicializar_administrador("dados") == "inicializar_administrador"
        assert fachada.cadastrar("token", "dados") == "cadastrar"
        assert fachada.listar("token") == "listar"
        assert fachada.criar_workflow("token", "def") == "criar_workflow"
        assert fachada.listar_workflows("token") == "listar_workflows"
        assert fachada.consultar_workflow("token", "wf") == "consultar_workflow"
        assert (
            fachada.atualizar_workflow("token", "wf", "alteracao")
            == "atualizar_workflow"
        )
        assert fachada.excluir_workflow("token", "wf", 2) == "excluir_workflow"
        assert fachada.contar_workflows("token") == "contar_workflows"
        assert (
            fachada.desfazer_atualizacao_workflow("token", "wf", 3)
            == "desfazer_atualizacao_workflow"
        )

    assert autenticacao.chamadas == chamadas_esperadas
    assert usuarios.chamadas == [
        ("inicializar_administrador", ("dados",)),
        ("cadastrar", ("token", "dados")),
        ("listar", ("token",)),
    ]
    assert workflows.chamadas == [
        ("criar_workflow", ("token", "def")),
        ("listar_workflows", ("token",)),
        ("consultar_workflow", ("token", "wf")),
        ("atualizar_workflow", ("token", "wf", "alteracao")),
        ("excluir_workflow", ("token", "wf", 2)),
        ("contar_workflows", ("token",)),
        ("desfazer_atualizacao_workflow", ("token", "wf", 3)),
    ]
    assert not hasattr(fachada, "token")


def deve_contar_workflows_com_controle_ram_real():
    class Autenticacao:
        def exigir_identidade(self, _token):
            return IdentidadeAutenticada("usuario-1", "ana", Papel.USER)

    controles = ColecaoWorkflowsRAM()
    controle_workflows = ControleWorkflows(controles, Autenticacao().exigir_identidade)
    definicao = DefinicaoWorkflow(
        "Bell", [DefinicaoTarefa("medir", "OPENQASM 3.0;", 8)]
    )

    with FacadeSingletonController.compor(
        Autenticacao(), Delegado(), controle_workflows
    ) as fachada:
        assert fachada.contar_workflows("token") == 0
        criado = fachada.criar_workflow("token", definicao)
        assert fachada.contar_workflows("token") == 1
        assert fachada.consultar_workflow("token", criado.id) == criado


def deve_manter_argumentos_sensiveis_fora_do_repr_do_comando():
    from qorc.business.control.comandos import ComandoAplicacao

    class Receptor:
        def executar(self, *_args):
            return "ok"

    comando = ComandoAplicacao(Receptor().executar, ("token-secreto", "senha-secreta"))
    assert comando.executar() == "ok"
    assert "token-secreto" not in repr(comando)
    assert "senha-secreta" not in repr(comando)


def deve_recusar_relatorio_quando_composicao_antiga_nao_tem_receptor(dependencias):
    autenticacao, usuarios, workflows = dependencias
    with FacadeSingletonController.compor(autenticacao, usuarios, workflows) as fachada:
        with pytest.raises(RuntimeError, match="relatórios não configurados"):
            fachada.gerar_relatorio("token", None, "html")
