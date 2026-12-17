"""Despacho assíncrono e retomável para provedores remotos."""

import hashlib
import json
import logging
import threading
import time
from dataclasses import asdict
from graphlib import TopologicalSorter
from uuid import NAMESPACE_URL, uuid5

from qorc.business.control.provedores import (
    ErroProvedor,
    EstadoExecucao,
    ExecucaoRecusada,
    FalhaComunicacao,
)
from qorc.business.model.job import EstadoJob, Job, ResultadoTarefa, TarefaEmExecucao
from qorc.business.repositorios import ConflitoIdempotenciaJob, JobIndisponivel

_LOG = logging.getLogger(__name__)


class _Alvo:
    def __init__(self, provedor, dispositivo):
        self.provedor, self.dispositivo = provedor, dispositivo
        self.nome = dispositivo.nome

    def compativel(self, tarefa):
        d = self.dispositivo
        return (
            d.disponivel
            and tarefa.shots <= d.max_shots
            and tarefa.shots >= getattr(d, "min_shots", 1)
            and self.provedor.compativel(d, tarefa)
        )


class ControleJobsRemotos:
    def __init__(self, repositorio, acesso, configuracao):
        self._repositorio, self._acesso, self._config = (
            repositorio,
            acesso,
            configuracao,
        )
        self._stop = threading.Event()
        self._thread = None

    def iniciar(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="qorc-jobs-remotos", daemon=True
        )
        self._thread.start()

    def parar(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=max(1.0, self._config.timeout + 1))
            if not self._thread.is_alive():
                self._thread = None

    def submeter_job(self, token, workflow_id, chave=None):
        identidade = self._acesso.exigir_identidade(token)
        workflow = self._acesso.consultar_workflow(token, workflow_id)
        payload = json.dumps(
            [workflow.id, workflow.versao, asdict(workflow.definicao)], sort_keys=True
        )
        fingerprint = hashlib.sha256(payload.encode()).hexdigest()
        job_id = (
            str(uuid5(NAMESPACE_URL, f"qorc:{identidade.id}:{chave}"))
            if chave
            else None
        )
        if job_id:
            try:
                existente = self._repositorio.buscar(identidade.id, job_id)
                if existente.fingerprint != fingerprint:
                    raise ConflitoIdempotenciaJob("chave idempotente conflitante")
                return existente
            except JobIndisponivel:
                pass
        job = Job(
            workflow,
            **(
                {
                    "id": job_id,
                    "chave_idempotencia": chave,
                    "fingerprint": fingerprint,
                    "remoto": True,
                }
                if job_id
                else {"remoto": True}
            ),
        )
        try:
            self._repositorio.adicionar(job)
        except Exception:
            if not job_id:
                raise
            existente = self._repositorio.buscar(identidade.id, job_id)
            if existente.fingerprint != fingerprint:
                raise ConflitoIdempotenciaJob("chave idempotente conflitante")
            return existente
        self._notificar("job_criado", job)
        return job

    def _alvos(self, tarefa):
        alvos = []
        falha_transitoria = False
        for p in self._config.provedores.listar():
            try:
                dispositivos = p.listar_dispositivos()
            except FalhaComunicacao:
                falha_transitoria = True
                continue
            except ErroProvedor:
                continue
            for d in dispositivos:
                if d.provedor_id != p.id:
                    continue
                if d.tipo.value == "FISICO" and not self._config.permitir_fisicos:
                    continue
                alvo = _Alvo(p, d)
                if alvo.compativel(tarefa):
                    alvos.append(alvo)
        if not alvos and falha_transitoria:
            raise FalhaComunicacao("catálogo de provedores indisponível")
        return tuple(alvos)

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.processar_pendentes()
            except Exception as erro:
                _LOG.warning("falha no tick de jobs remotos: %s", type(erro).__name__)
            self._stop.wait(self._config.intervalo)

    def processar_pendentes(self):
        listar = getattr(self._repositorio, "listar_pendentes", None)
        if listar is None:
            return
        for job in listar():
            if self._stop.is_set():
                return
            with self._repositorio.guardar_execucao(aguardar=False) as adquirido:
                if adquirido:
                    atual = self._repositorio.buscar(job.proprietario_id, job.id)
                    if atual.remoto and atual.estado.nome in (
                        "PENDENTE",
                        "EM_EXECUCAO",
                    ):
                        try:
                            self._processar(atual)
                        except FalhaComunicacao:
                            corrente = self._repositorio.buscar(
                                atual.proprietario_id, atual.id
                            )
                            if self._expirou(corrente):
                                self._interromper(
                                    corrente, "timeout de comunicação com provedor"
                                )
                            continue
                        except ExecucaoRecusada:
                            corrente = self._repositorio.buscar(
                                atual.proprietario_id, atual.id
                            )
                            self._falhar(corrente, "execução remota recusada")
                        except ErroProvedor:
                            corrente = self._repositorio.buscar(
                                atual.proprietario_id, atual.id
                            )
                            if self._expirou(corrente):
                                self._interromper(
                                    corrente, "timeout de comunicação com provedor"
                                )
                            continue
                        except (TypeError, ValueError):
                            corrente = self._repositorio.buscar(
                                atual.proprietario_id, atual.id
                            )
                            self._falhar(corrente, "resposta inválida do provedor")

    def _processar(self, job):
        tarefas = {t.id: t for t in job.workflow.definicao.tarefas}
        ordem = tuple(
            TopologicalSorter(
                {t.id: t.dependencias for t in tarefas.values()}
            ).static_order()
        )
        if job.estado.nome == "PENDENTE":
            job = self._salvar(job.transicionar(EstadoJob.EM_EXECUCAO))
            self._notificar("job_iniciado", job)
            return
        concluídas = {r.tarefa_id for r in job.resultados}
        tid = next((item for item in ordem if item not in concluídas), None)
        if tid is None:
            job = self._salvar(job.transicionar(EstadoJob.CONCLUIDO))
            self._notificar("job_concluido", job)
            return
        tarefa = tarefas[tid]
        ativa = job.tarefa_ativa
        if ativa is None or ativa.tarefa_id != tid:
            try:
                alvos = self._alvos(tarefa)
                dispositivos = tuple(a.dispositivo for a in alvos)
                escolhido = self._config.estrategia.escolher(tarefa, dispositivos)
                alvo = next((a for a in alvos if a.dispositivo is escolhido), None)
            except FalhaComunicacao:
                raise
            except Exception:
                return self._falhar(job, "Falha na seleção do dispositivo")
            if alvo is None:
                return self._falhar(job, "Nenhum dispositivo compatível")
            job = self._salvar(job.atualizar_tarefa(TarefaEmExecucao(tid, alvo.nome)))
            self._notificar("tarefa_iniciada", job, tarefa_id=tid)
            self._notificar(
                "backend_selecionado", job, tarefa_id=tid, backend=alvo.nome
            )
            return
        if ativa.execucao_id:
            provedor = self._config.provedores.obter(ativa.backend.split("/", 1)[0])
            remoto = provedor.consultar(ativa.execucao_id)
            if remoto.estado in (EstadoExecucao.PENDENTE, EstadoExecucao.EM_EXECUCAO):
                if self._expirou(job):
                    return self._interromper(job, "timeout aguardando execução remota")
                return
            if remoto.estado == EstadoExecucao.INTERROMPIDA:
                return self._interromper(job, "execução remota interrompida")
            if remoto.estado != EstadoExecucao.CONCLUIDA:
                return self._falhar(job, "Falha na execução remota")
            try:
                resultado = ResultadoTarefa(
                    tid,
                    ativa.backend,
                    ativa.execucao_id,
                    tarefa.shots,
                    remoto.contagens,
                )
            except ValueError:
                return self._falhar(job, "Resultado remoto inválido")
            job = self._salvar(
                job.transicionar(EstadoJob.EM_EXECUCAO, resultado=resultado)
            )
            self._notificar("tarefa_concluida", job, tarefa_id=tid)
            return
        if self._expirou(job):
            return self._interromper(job, "timeout aguardando execução remota")
        alvo = self._alvo_salvo(ativa.backend)
        provedor = self._config.provedores.obter(ativa.backend.split("/", 1)[0])
        if ativa.submissao_iniciada and not provedor.idempotente:
            if self._expirou(job):
                return self._interromper(
                    job, "submissão remota incerta; reenvio não seguro"
                )
            return
        if alvo is None:
            return
        key = hashlib.sha256(f"{job.id}:{tid}".encode()).hexdigest()
        if not ativa.submissao_iniciada:
            job = self._salvar(
                job.atualizar_tarefa(TarefaEmExecucao(tid, ativa.backend, None, True))
            )
            ativa = job.tarefa_ativa
        exec_id = provedor.submeter(alvo.dispositivo, tarefa, key)
        if not isinstance(exec_id, str) or not exec_id.strip():
            return self._falhar(job, "identificador remoto inválido")
        job = self._salvar(
            job.atualizar_tarefa(TarefaEmExecucao(tid, ativa.backend, exec_id))
        )
        self._notificar("tarefa_submetida", job, tarefa_id=tid, execucao_id=exec_id)

    def _alvo_salvo(self, nome):
        provedor_id, dispositivo_id = nome.split("/", 1)
        p = self._config.provedores.obter(provedor_id)
        d = next((d for d in p.listar_dispositivos() if d.id == dispositivo_id), None)
        if d is None or (
            d.tipo.value == "FISICO" and not self._config.permitir_fisicos
        ):
            return None
        return _Alvo(p, d)

    def _falhar(self, job, mensagem):
        _LOG.warning("job remoto %s falhou: %s", job.id, mensagem)
        job = self._salvar(job.transicionar(EstadoJob.FALHOU, falha=mensagem))
        self._notificar("job_falhou", job)
        return job

    def _interromper(self, job, mensagem):
        job = self._salvar(job.transicionar(EstadoJob.INTERROMPIDO, falha=mensagem))
        self._notificar("job_interrompido", job)
        return job

    def _expirou(self, job):
        return time.time() - job.atualizado_em.timestamp() > self._config.timeout

    def _salvar(self, job):
        return self._repositorio.salvar(job)

    def _notificar(self, tipo, job, **detalhes):
        evento = {"tipo": tipo, "job_id": job.id, "estado": job.estado.nome, **detalhes}
        for observador in self._config.observadores:
            try:
                observador(dict(evento))
            except Exception:
                continue
