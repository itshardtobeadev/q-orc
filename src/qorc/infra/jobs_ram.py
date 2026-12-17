"""Repositório em memória de jobs, isolado por titular."""

from contextlib import contextmanager
from threading import Lock, RLock

from qorc.business.model.job import Job
from qorc.business.repositorios import ConflitoRevisaoJob, JobIndisponivel


class ColecaoJobsRAM:
    def __init__(self):
        self._jobs = {}
        self._trava_execucao = Lock()
        self._trava_jobs = RLock()

    @contextmanager
    def guardar_execucao(self, aguardar: bool = True):
        adquirida = self._trava_execucao.acquire(blocking=aguardar)
        try:
            yield adquirida
        finally:
            if adquirida:
                self._trava_execucao.release()

    def adicionar(self, job: Job) -> None:
        chave = (job.proprietario_id, job.id)
        with self._trava_jobs:
            if chave in self._jobs:
                raise ValueError("job já existe")
            self._jobs[chave] = job

    def salvar(self, job: Job) -> Job:
        chave = (job.proprietario_id, job.id)
        with self._trava_jobs:
            atual = self._jobs.get(chave)
            if atual is None:
                raise JobIndisponivel("job indisponível")
            if job.revisao != atual.revisao + 1:
                raise ConflitoRevisaoJob("revisão do job desatualizada")
            self._jobs[chave] = job
            return job

    def buscar(self, proprietario_id, job_id):
        with self._trava_jobs:
            try:
                return self._jobs[(proprietario_id, job_id)]
            except KeyError:
                raise JobIndisponivel("job indisponível") from None

    def listar(self, proprietario_id):
        with self._trava_jobs:
            return tuple(
                job
                for (owner, _), job in self._jobs.items()
                if owner == proprietario_id
            )

    def listar_pendentes(self):
        with self._trava_jobs:
            return tuple(
                j
                for j in self._jobs.values()
                if j.remoto and j.estado.nome in ("PENDENTE", "EM_EXECUCAO")
            )
