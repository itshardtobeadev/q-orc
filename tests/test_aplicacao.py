from datetime import date

from qorc.aplicacao import compor_aplicacao
from qorc.business.control.relatorios import GeradorRelatorioAcessos
from qorc.business.model.relatorio_acesso import PeriodoAcessos
from qorc.business.model.usuario import DadosCadastro, Papel
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM


class RelatorioTexto(GeradorRelatorioAcessos):
    def renderizar(self, resumo):
        return f"{resumo.aceitas}/{resumo.rejeitadas}".encode()


class Diagnostico:
    def relatorio_gerado(self):
        self.chamadas += 1

    def __init__(self):
        self.chamadas = 0


def deve_compor_terceiro_gerador_pela_api_publica_com_conta_real():
    diagnostico = Diagnostico()
    fachada = compor_aplicacao(
        FabricaRepositoriosRAM(), {"txt": RelatorioTexto()}, diagnostico
    )
    with fachada:
        fachada.inicializar_administrador(
            DadosCadastro("admin", "SenhaSegura1!", Papel.ADMIN)
        )
        token = fachada.abrir_sessao("admin", "SenhaSegura1!")
        documento = fachada.gerar_relatorio(
            token, PeriodoAcessos(date(2000, 1, 1), date(2100, 1, 1)), "txt"
        )
        assert documento == b"1/0"
        assert diagnostico.chamadas == 1


def deve_manter_fachada_original_sem_controle_de_relatorio():
    from qorc.business.control.autenticacao import ControleAutenticacao
    from qorc.business.control.fachada import FacadeSingletonController
    from qorc.business.control.usuarios import ControleUsuarios
    from qorc.business.control.workflows import ControleWorkflows
    from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
    from qorc.infra.workflows_ram import ColecaoWorkflowsRAM

    usuarios = ColecaoUsuariosRAM()
    autenticacao = ControleAutenticacao(
        usuarios.buscar_por_login, usuarios.registrar_evento
    )
    fachada = FacadeSingletonController.compor(
        autenticacao,
        ControleUsuarios(usuarios, autenticacao.exigir_administrador),
        ControleWorkflows(ColecaoWorkflowsRAM(), autenticacao.exigir_identidade),
    )
    with fachada:
        try:
            fachada.gerar_relatorio(None, None, "html")
        except RuntimeError as erro:
            assert str(erro) == "relatórios não configurados"
        else:
            raise AssertionError("esperava ausência explícita de relatórios")
