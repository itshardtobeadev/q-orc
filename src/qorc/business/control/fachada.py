"""Fachada local para a composição ativa dos controles de negócio."""

from dataclasses import dataclass
from threading import Lock

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.comandos import ComandoAplicacao
from qorc.business.control.jobs import ControleJobs
from qorc.business.control.relatorios import ControleRelatorios
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.control.workflows import ControleWorkflows


@dataclass(frozen=True, slots=True)
class ControlesAplicacao:
    autenticacao: ControleAutenticacao
    usuarios: ControleUsuarios
    workflows: ControleWorkflows
    relatorios: ControleRelatorios | None = None
    jobs: ControleJobs | None = None


class FacadeSingletonController:
    _lock_composicao = Lock()

    def __init__(self, *_args, **_kwargs):
        raise RuntimeError("construa a fachada com compor")

    @classmethod
    def compor(cls, autenticacao, controle_usuarios, controle_workflows):
        return cls.compor_controles(
            ControlesAplicacao(autenticacao, controle_usuarios, controle_workflows)
        )

    @classmethod
    def compor_controles(cls, controles: ControlesAplicacao):
        fachada = object.__new__(cls)
        fachada._autenticacao = controles.autenticacao
        fachada._controle_usuarios = controles.usuarios
        fachada._controle_workflows = controles.workflows
        fachada._controle_relatorios = controles.relatorios
        fachada._controle_jobs = controles.jobs
        fachada._ativa = False
        return fachada

    def __enter__(self):
        if not self._lock_composicao.acquire(blocking=False):
            raise RuntimeError("já existe uma composição ativa")
        self._ativa = True
        try:
            iniciar = getattr(self._controle_jobs, "iniciar", None)
            if iniciar is not None:
                iniciar()
        except BaseException:
            self._ativa = False
            self._lock_composicao.release()
            raise
        return self

    def __exit__(self, *_args):
        parar = getattr(self._controle_jobs, "parar", None)
        try:
            if parar is not None:
                parar()
        finally:
            self._ativa = False
            self._lock_composicao.release()

    def _exigir_ativa(self):
        if not self._ativa:
            raise RuntimeError("fachada fora da composição ativa")

    def _despachar(self, receptor, operacao, *argumentos):
        self._exigir_ativa()
        return ComandoAplicacao(getattr(receptor, operacao), argumentos).executar()

    def abrir_sessao(self, login, senha):
        return self._despachar(self._autenticacao, "abrir_sessao", login, senha)

    def encerrar_sessao(self, token):
        return self._despachar(self._autenticacao, "encerrar_sessao", token)

    def exigir_identidade(self, token):
        return self._despachar(self._autenticacao, "exigir_identidade", token)

    def exigir_administrador(self, token):
        return self._despachar(self._autenticacao, "exigir_administrador", token)

    def inicializar_administrador(self, dados):
        return self._despachar(
            self._controle_usuarios, "inicializar_administrador", dados
        )

    def cadastrar(self, token, dados):
        return self._despachar(self._controle_usuarios, "cadastrar", token, dados)

    def listar(self, token):
        return self._despachar(self._controle_usuarios, "listar", token)

    def criar_workflow(self, token, definicao):
        return self._despachar(
            self._controle_workflows, "criar_workflow", token, definicao
        )

    def listar_workflows(self, token):
        return self._despachar(self._controle_workflows, "listar_workflows", token)

    def consultar_workflow(self, token, workflow_id):
        return self._despachar(
            self._controle_workflows, "consultar_workflow", token, workflow_id
        )

    def atualizar_workflow(self, token, workflow_id, alteracao):
        return self._despachar(
            self._controle_workflows,
            "atualizar_workflow",
            token,
            workflow_id,
            alteracao,
        )

    def desfazer_atualizacao_workflow(self, token, workflow_id, versao_esperada):
        return self._despachar(
            self._controle_workflows,
            "desfazer_atualizacao_workflow",
            token,
            workflow_id,
            versao_esperada,
        )

    def excluir_workflow(self, token, workflow_id, versao_esperada):
        return self._despachar(
            self._controle_workflows,
            "excluir_workflow",
            token,
            workflow_id,
            versao_esperada,
        )

    def contar_workflows(self, token):
        return self._despachar(self._controle_workflows, "contar_workflows", token)

    def gerar_relatorio(self, token, periodo, formato):
        self._exigir_ativa()
        if self._controle_relatorios is None:
            raise RuntimeError("relatórios não configurados")
        return self._despachar(
            self._controle_relatorios, "gerar_relatorio", token, periodo, formato
        )

    def _controle_de_jobs(self):
        self._exigir_ativa()
        if self._controle_jobs is None:
            raise RuntimeError("jobs não configurados")
        return self._controle_jobs

    def submeter_job(self, token, workflow_id, chave=None):
        return self._despachar(
            self._controle_de_jobs(), "submeter_job", token, workflow_id, chave
        )

    def listar_dispositivos(self, token):
        return self._despachar(self._controle_de_jobs(), "listar_dispositivos", token)

    def registrar_provedor(self, token, provedor):
        return self._despachar(
            self._controle_de_jobs(), "registrar_provedor", token, provedor
        )

    def consultar_job(self, token, job_id):
        return self._despachar(self._controle_de_jobs(), "consultar_job", token, job_id)

    def listar_jobs(self, token):
        return self._despachar(self._controle_de_jobs(), "listar_jobs", token)
