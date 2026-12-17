"""API HTTP da aplicação Q-ORC, delegando regras à fachada."""

from contextlib import asynccontextmanager
from dataclasses import asdict, is_dataclass
from enum import Enum

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictInt

from qorc.business.control.provedores import Dispositivo
from qorc.business.model.erros import (
    CredenciaisInvalidas,
    FalhaArmazenamento,
    InicializacaoRecusada,
    LoginDuplicado,
    PermissaoNegada,
    SessaoNecessaria,
)
from qorc.business.model.job import Job
from qorc.business.model.usuario import DadosCadastro
from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    ConflitoVersaoWorkflow,
    DefinicaoTarefa,
    DefinicaoWorkflow,
    SemMementoWorkflow,
    Workflow,
    WorkflowIndisponivel,
    WorkflowInvalido,
)
from qorc.business.repositorios import (
    ConflitoIdempotenciaJob,
    ConflitoRevisaoJob,
    JobIndisponivel,
)


class Credenciais(BaseModel):
    login: str
    senha: str


class Cadastro(BaseModel):
    login: str
    senha: str
    papel: str | None = None


class Tarefa(BaseModel):
    id: str
    programa_openqasm: str
    shots: StrictInt
    dependencias: list[str] = Field(default_factory=list)


class WorkflowEntrada(BaseModel):
    nome: str
    tarefas: list[Tarefa]
    descricao: str | None = None


class AlteracaoEntrada(WorkflowEntrada):
    versao_esperada: StrictInt


class VersaoEntrada(BaseModel):
    versao_esperada: StrictInt


class RelatorioEntrada(BaseModel):
    inicio: str
    fim: str
    formato: str = "html"


def _json(valor):
    # Modelos com campos repr=False podem conter snapshots ou fontes privadas.
    if isinstance(valor, Workflow):
        return {
            "id": valor.id,
            "versao": valor.versao,
            "definicao": _json(valor.definicao),
        }
    if isinstance(valor, Dispositivo):
        return {**asdict(valor), "nome": valor.nome}
    if isinstance(valor, Job):
        return {
            "id": valor.id,
            "estado": valor.estado.nome,
            "criado_em": valor.criado_em.isoformat(),
            "atualizado_em": valor.atualizado_em.isoformat(),
            "revisao": valor.revisao,
            "workflow_id": valor.workflow.id,
            "workflow_versao": valor.workflow.versao,
            "estados_tarefas": dict(valor.estados_tarefas),
            "tarefa_ativa": _json(valor.tarefa_ativa) if valor.tarefa_ativa else None,
            "resultados": _json(valor.resultados),
            "falha": valor.falha,
        }
    if is_dataclass(valor):
        return {k: _json(v) for k, v in asdict(valor).items()}
    if isinstance(valor, Enum):
        return valor.value
    if isinstance(valor, (list, tuple)):
        return [_json(v) for v in valor]
    if isinstance(valor, dict):
        return {str(k): _json(v) for k, v in valor.items()}
    return valor


def _definicao(d):
    return DefinicaoWorkflow(
        d.nome,
        [
            DefinicaoTarefa(t.id, t.programa_openqasm, t.shots, t.dependencias)
            for t in d.tarefas
        ],
        d.descricao,
    )


def criar_app(fachada, *, cadastro_inicial=None):
    @asynccontextmanager
    async def lifespan(_app):
        with fachada:
            if cadastro_inicial is not None:
                try:
                    fachada.inicializar_administrador(cadastro_inicial)
                except InicializacaoRecusada:
                    pass
            yield

    app = FastAPI(title="Q-ORC", version="1", lifespan=lifespan)

    async def resposta_erro(exc):
        if isinstance(exc, (SessaoNecessaria, CredenciaisInvalidas)):
            status, detalhe = 401, "autenticação necessária"
        elif isinstance(exc, PermissaoNegada):
            status, detalhe = 403, "permissão insuficiente"
        elif isinstance(exc, (WorkflowIndisponivel, JobIndisponivel)):
            status, detalhe = 404, "recurso indisponível"
        elif isinstance(
            exc,
            (
                LoginDuplicado,
                ConflitoVersaoWorkflow,
                ConflitoRevisaoJob,
                ConflitoIdempotenciaJob,
                SemMementoWorkflow,
            ),
        ):
            status, detalhe = 409, "conflito com o estado atual"
        elif isinstance(exc, (WorkflowInvalido, ValueError, InicializacaoRecusada)):
            status, detalhe = 422, "dados inválidos"
        elif isinstance(exc, (FalhaArmazenamento, RuntimeError)):
            status, detalhe = 503, "serviço temporariamente indisponível"
        else:
            status, detalhe = 500, "erro interno"
        return JSONResponse(status_code=status, content={"detail": detalhe})

    async def handler(_request, exc):
        return await resposta_erro(exc)

    for erro in (
        SessaoNecessaria,
        CredenciaisInvalidas,
        PermissaoNegada,
        WorkflowIndisponivel,
        JobIndisponivel,
        LoginDuplicado,
        ConflitoVersaoWorkflow,
        ConflitoRevisaoJob,
        ConflitoIdempotenciaJob,
        SemMementoWorkflow,
        WorkflowInvalido,
        FalhaArmazenamento,
        InicializacaoRecusada,
    ):
        app.add_exception_handler(erro, handler)
    app.add_exception_handler(ValueError, handler)
    app.add_exception_handler(RuntimeError, handler)

    @app.exception_handler(RequestValidationError)
    async def validacao(_request, _exc):
        return JSONResponse(status_code=422, content={"detail": "dados inválidos"})

    def bearer(auth):
        esquema, _, token = (auth or "").partition(" ")
        if esquema.lower() != "bearer" or not token:
            raise HTTPException(401, "autenticação necessária")
        return token

    @app.get("/health", include_in_schema=False)
    @app.get("/v1/health")
    def health():
        return {"status": "ok"}

    @app.post("/v1/sessoes", status_code=201)
    def abrir(d: Credenciais):
        return {"token": fachada.abrir_sessao(d.login, d.senha), "tipo": "Bearer"}

    @app.delete("/v1/sessoes", status_code=204)
    def fechar(authorization: str | None = Header(default=None)):
        fachada.encerrar_sessao(bearer(authorization))
        return Response(status_code=204)

    @app.post("/v1/usuarios", status_code=201)
    def cadastrar(d: Cadastro, authorization: str | None = Header(default=None)):
        fachada.cadastrar(
            bearer(authorization), DadosCadastro(d.login, d.senha, d.papel)
        )
        return Response(status_code=201)

    @app.get("/v1/usuarios")
    def listar_usuarios(authorization: str | None = Header(default=None)):
        return _json(fachada.listar(bearer(authorization)))

    @app.post("/v1/workflows", status_code=201)
    def criar(d: WorkflowEntrada, authorization: str | None = Header(default=None)):
        return _json(fachada.criar_workflow(bearer(authorization), _definicao(d)))

    @app.get("/v1/workflows")
    def listar(authorization: str | None = Header(default=None)):
        return _json(fachada.listar_workflows(bearer(authorization)))

    @app.get("/v1/workflows/{workflow_id}")
    def consultar(workflow_id: str, authorization: str | None = Header(default=None)):
        return _json(fachada.consultar_workflow(bearer(authorization), workflow_id))

    @app.put("/v1/workflows/{workflow_id}")
    def atualizar(
        workflow_id: str,
        d: AlteracaoEntrada,
        authorization: str | None = Header(default=None),
    ):
        alt = AlteracaoWorkflow(d.versao_esperada, _definicao(d))
        return _json(
            fachada.atualizar_workflow(bearer(authorization), workflow_id, alt)
        )

    @app.post("/v1/workflows/{workflow_id}/desfazer")
    def desfazer(
        workflow_id: str,
        d: VersaoEntrada,
        authorization: str | None = Header(default=None),
    ):
        return _json(
            fachada.desfazer_atualizacao_workflow(
                bearer(authorization), workflow_id, d.versao_esperada
            )
        )

    @app.delete("/v1/workflows/{workflow_id}", status_code=204)
    def excluir(
        workflow_id: str,
        versao_esperada: int,
        authorization: str | None = Header(default=None),
    ):
        fachada.excluir_workflow(bearer(authorization), workflow_id, versao_esperada)
        return Response(status_code=204)

    @app.post("/v1/workflows/{workflow_id}/jobs", status_code=202)
    def submeter(
        workflow_id: str,
        response: Response,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        job = fachada.submeter_job(
            bearer(authorization), workflow_id, chave=idempotency_key
        )
        response.headers["Location"] = f"/v1/jobs/{job.id}"
        return _json(job)

    @app.get("/v1/jobs")
    def listar_jobs(authorization: str | None = Header(default=None)):
        return _json(fachada.listar_jobs(bearer(authorization)))

    @app.get("/v1/jobs/{job_id}")
    def consultar_job(job_id: str, authorization: str | None = Header(default=None)):
        return _json(fachada.consultar_job(bearer(authorization), job_id))

    @app.get("/v1/dispositivos")
    def dispositivos(authorization: str | None = Header(default=None)):
        return _json(fachada.listar_dispositivos(bearer(authorization)))

    @app.post("/v1/relatorios/acessos")
    def relatorio(
        dados: RelatorioEntrada, authorization: str | None = Header(default=None)
    ):
        from datetime import date

        from fastapi.responses import Response as HttpResponse

        from qorc.business.model.relatorio_acesso import PeriodoAcessos

        corpo = fachada.gerar_relatorio(
            bearer(authorization),
            PeriodoAcessos(
                date.fromisoformat(dados.inicio), date.fromisoformat(dados.fim)
            ),
            dados.formato,
        )
        tipo = {"html": "text/html; charset=utf-8", "pdf": "application/pdf"}.get(
            dados.formato, "application/octet-stream"
        )
        return HttpResponse(content=corpo, media_type=tipo)

    return app


def main():
    """Inicializa a composição local a partir das variáveis QORC_* e serve HTTP."""
    import os

    import uvicorn

    from qorc.aplicacao import compor_orquestracao
    from qorc.business.control.execucao import ConfiguracaoExecucao
    from qorc.business.control.relatorios import ConfiguracaoRelatorios
    from qorc.infra.fabrica_repositorios import (
        FabricaRepositoriosRAM,
        FabricaRepositoriosSQLite,
    )
    from qorc.infra.formatos_relatorio import RelatorioHTML, RelatorioPDF
    from qorc.infra.provedores.configuracao import (
        fisicos_habilitados,
        provedores_do_ambiente,
    )

    caminho = os.getenv("QORC_SQLITE")
    if caminho:
        chave = os.getenv("QORC_CHAVE_WORKFLOW")
        if not chave:
            raise RuntimeError("QORC_CHAVE_WORKFLOW é necessária com QORC_SQLITE")
        fabrica = FabricaRepositoriosSQLite(caminho, chave)
    else:
        fabrica = FabricaRepositoriosRAM()
    execucao = ConfiguracaoExecucao(
        provedores=provedores_do_ambiente(),
        permitir_fisicos=fisicos_habilitados(),
        intervalo=float(os.getenv("QORC_INTERVALO_POLL", "1")),
        timeout=float(os.getenv("QORC_TIMEOUT_EXECUCAO", "900")),
    )
    fachada = compor_orquestracao(
        fabrica,
        execucao,
        ConfiguracaoRelatorios({"html": RelatorioHTML(), "pdf": RelatorioPDF()}),
    )
    login, senha = os.getenv("QORC_ADMIN_LOGIN"), os.getenv("QORC_ADMIN_SENHA")
    if bool(login) != bool(senha):
        raise RuntimeError("configure QORC_ADMIN_LOGIN e QORC_ADMIN_SENHA juntos")
    cadastro = DadosCadastro(login, senha) if login else None
    uvicorn.run(
        criar_app(fachada, cadastro_inicial=cadastro),
        host=os.getenv("QORC_HOST", "127.0.0.1"),
        port=int(os.getenv("QORC_PORTA", "8765")),
    )


if __name__ == "__main__":
    main()
