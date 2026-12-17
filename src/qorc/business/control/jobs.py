"""Orquestração local dos jobs de workflows autenticados."""

from dataclasses import dataclass
from graphlib import TopologicalSorter

from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.model.job import EstadoJob, Job, ResultadoTarefa, TarefaEmExecucao
from qorc.business.repositorios import JobIndisponivel


class _FalhaBackend(RuntimeError):
    def __init__(self, mensagem="Falha na execução da tarefa"):
        super().__init__(mensagem)


@dataclass(frozen=True, slots=True)
class AcessoJobs:
    consultar_workflow: object
    exigir_identidade: object
    exigir_administrador: object | None = None


class ControleJobs:
    def __init__(self, repositorio, acesso, configuracao: ConfiguracaoExecucao):
        self._repositorio = repositorio
        self._acesso = acesso
        self._configuracao = configuracao
        self._controle_remoto = None
        if configuracao.provedores is not None:
            from qorc.business.control.jobs_remotos import ControleJobsRemotos

            self._controle_remoto = ControleJobsRemotos(
                repositorio, acesso, configuracao
            )

    def iniciar(self):
        if self._controle_remoto is not None:
            self._controle_remoto.iniciar()

    def parar(self):
        if self._controle_remoto is not None:
            self._controle_remoto.parar()

    def submeter_job(self, token, workflow_id, chave=None):
        if self._configuracao.provedores is not None:
            return self._controle_remoto.submeter_job(token, workflow_id, chave)
        self._acesso.exigir_identidade(token)
        workflow = self._acesso.consultar_workflow(token, workflow_id)
        with self._repositorio.guardar_execucao(aguardar=True) as adquirido:
            if not adquirido:
                raise RuntimeError("não foi possível obter o controle de execução")
            return self._submeter_job_com_trava(workflow)

    def _submeter_job_com_trava(self, workflow):
        job = Job(workflow=workflow)
        self._repositorio.adicionar(job)
        try:
            self._notificar("job_criado", job)
            job = self._salvar(job.transicionar(EstadoJob.EM_EXECUCAO))
            self._notificar("job_iniciado", job)
            tarefas = {t.id: t for t in workflow.definicao.tarefas}
            ordem = TopologicalSorter(
                {t.id: t.dependencias for t in workflow.definicao.tarefas}
            ).static_order()
            for tarefa_id in ordem:
                tarefa = tarefas[tarefa_id]
                job = self._salvar(job.atualizar_tarefa(TarefaEmExecucao(tarefa.id)))
                self._notificar("tarefa_iniciada", job, tarefa_id=tarefa.id)
                try:
                    compativeis = tuple(
                        b for b in self._configuracao.backends if b.compativel(tarefa)
                    )
                    backend = self._configuracao.estrategia.escolher(
                        tarefa, compativeis
                    )
                except Exception:
                    raise _FalhaBackend() from None
                if backend is None or not any(backend is item for item in compativeis):
                    raise _FalhaBackend("Nenhum backend compatível")
                try:
                    nome_backend = backend.nome
                    if not isinstance(nome_backend, str) or not nome_backend.strip():
                        raise _FalhaBackend()
                    nome_backend.encode("utf-8")
                except Exception:
                    raise _FalhaBackend() from None
                job = self._salvar(
                    job.atualizar_tarefa(TarefaEmExecucao(tarefa.id, nome_backend))
                )
                self._notificar(
                    "backend_selecionado",
                    job,
                    tarefa_id=tarefa.id,
                    backend=nome_backend,
                )
                try:
                    submissao = backend.submeter(tarefa)
                    execucao_id = submissao.id_externo
                    if execucao_id is not None:
                        if not isinstance(execucao_id, str) or not execucao_id.strip():
                            raise ValueError("identificador externo inválido")
                        execucao_id.encode("utf-8")
                except Exception:
                    raise _FalhaBackend() from None
                job = self._salvar(
                    job.atualizar_tarefa(
                        TarefaEmExecucao(tarefa.id, nome_backend, execucao_id)
                    )
                )
                self._notificar(
                    "tarefa_submetida",
                    job,
                    tarefa_id=tarefa.id,
                    execucao_id=execucao_id,
                )
                try:
                    contagens = submissao.aguardar_resultado()
                    resultado = ResultadoTarefa(
                        tarefa.id, nome_backend, execucao_id, tarefa.shots, contagens
                    )
                except Exception:
                    raise _FalhaBackend() from None
                job = self._salvar(
                    job.transicionar(EstadoJob.EM_EXECUCAO, resultado=resultado)
                )
                self._notificar("tarefa_concluida", job, tarefa_id=tarefa.id)
            job = self._salvar(job.transicionar(EstadoJob.CONCLUIDO))
            self._notificar_terminal("job_concluido", job)
            return job

        except KeyboardInterrupt:
            job = self._salvar(
                job.transicionar(EstadoJob.INTERROMPIDO, falha="execução interrompida")
            )
            self._notificar_terminal("job_interrompido", job)
            return job
        except _FalhaBackend as erro:
            job = self._salvar(job.transicionar(EstadoJob.FALHOU, falha=str(erro)))
            self._notificar_terminal("job_falhou", job)
            return job

    def listar_dispositivos(self, token):
        self._acesso.exigir_identidade(token)
        if self._configuracao.provedores is None:
            return ()
        dispositivos = self._configuracao.provedores.descobrir()
        if not self._configuracao.permitir_fisicos:
            dispositivos = tuple(d for d in dispositivos if d.tipo.value != "FISICO")
        return dispositivos

    def registrar_provedor(self, token, provedor):
        if self._acesso.exigir_administrador is None:
            raise RuntimeError("controle administrativo não configurado")
        self._acesso.exigir_administrador(token)
        if self._configuracao.provedores is None:
            raise RuntimeError("provedores remotos não configurados")
        return self._configuracao.provedores.registrar(provedor)

    def consultar_job(self, token, job_id):
        identidade = self._acesso.exigir_identidade(token)
        if not isinstance(job_id, str) or not job_id.strip():
            raise JobIndisponivel("job indisponível")
        try:
            job_id.encode("utf-8")
        except UnicodeEncodeError:
            raise JobIndisponivel("job indisponível") from None
        job = self._repositorio.buscar(identidade.id, job_id)
        if self._controle_remoto is not None:
            return job
        return self._recuperar_se_necessario(identidade.id, job)

    def listar_jobs(self, token):
        identidade = self._acesso.exigir_identidade(token)
        if self._controle_remoto is not None:
            return self._repositorio.listar(identidade.id)
        return tuple(
            self._recuperar_se_necessario(identidade.id, job)
            for job in self._repositorio.listar(identidade.id)
        )

    def _recuperar_se_necessario(self, proprietario_id, job):
        if job.estado.rotulo in (
            EstadoJob.CONCLUIDO,
            EstadoJob.FALHOU,
            EstadoJob.INTERROMPIDO,
        ):
            return job
        with self._repositorio.guardar_execucao(aguardar=False) as adquirido:
            if not adquirido:
                return job
            atual = self._repositorio.buscar(proprietario_id, job.id)
            if atual.estado.rotulo in (EstadoJob.PENDENTE, EstadoJob.EM_EXECUCAO):
                return self._salvar(
                    atual.transicionar(
                        EstadoJob.INTERROMPIDO,
                        falha="interrupção recuperada após reinício",
                    )
                )
            return atual

    def _salvar(self, job):
        return self._repositorio.salvar(job)

    def _notificar(self, tipo, job, **detalhes):
        evento = {"tipo": tipo, "job_id": job.id, "estado": job.estado.nome, **detalhes}
        for observador in self._configuracao.observadores:
            try:
                observador(dict(evento))
            except Exception:
                continue

    def _notificar_terminal(self, tipo, job):
        try:
            self._notificar(tipo, job)
        except KeyboardInterrupt:
            pass
