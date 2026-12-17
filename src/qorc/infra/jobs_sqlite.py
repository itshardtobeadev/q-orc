"""Jobs em SQLite, com snapshot e resultados cifrados autenticadamente."""

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.job import (
    Job,
    ResultadoTarefa,
    TarefaEmExecucao,
    estado_por_nome,
)
from qorc.business.model.workflow import Workflow
from qorc.business.repositorios import ConflitoRevisaoJob, JobIndisponivel
from qorc.infra.chave_sqlite import validar_verificador
from qorc.infra.criptografia_workflow import _definicao_de_json, _json_definicao

_AAD = b"q-orc/job/v1\0"


class ColecaoJobsSQLite:
    def __init__(self, caminho, codificador):
        try:
            self._caminho = Path(caminho).resolve()
            self._codificador = codificador
            with closing(sqlite3.connect(self._caminho)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, proprietario_id TEXT NOT NULL REFERENCES usuarios(id), revisao INTEGER NOT NULL, envelope BLOB NOT NULL, remoto INTEGER NOT NULL DEFAULT 0, pendente_remoto INTEGER NOT NULL DEFAULT 0)"
                )
                db.execute("BEGIN IMMEDIATE")
                colunas = {r[1] for r in db.execute("PRAGMA table_info(jobs)")}
                if "remoto" not in colunas:
                    db.execute(
                        "ALTER TABLE jobs ADD COLUMN remoto INTEGER NOT NULL DEFAULT 0"
                    )
                if "pendente_remoto" not in colunas:
                    db.execute(
                        "ALTER TABLE jobs ADD COLUMN pendente_remoto INTEGER NOT NULL DEFAULT 0"
                    )
                db.execute(
                    "CREATE INDEX IF NOT EXISTS idx_jobs_remotos_pendentes ON jobs(pendente_remoto, id)"
                )
                db.commit()
                db.execute(
                    "CREATE TABLE IF NOT EXISTS verificador_workflows (singleton INTEGER PRIMARY KEY CHECK (singleton = 1), valor BLOB NOT NULL)"
                )
                db.commit()
        except (OSError, TypeError, ValueError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    @contextmanager
    def guardar_execucao(self, aguardar: bool = True):
        """Adquire exclusão entre processos sem bloquear consultas ao banco principal."""
        caminho_trava = self._caminho.with_name(
            self._caminho.name + ".execucao.sqlite3"
        )
        conexao = None
        try:
            conexao = sqlite3.connect(caminho_trava, timeout=30 if aguardar else 0)
            conexao.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as erro:
            if conexao is not None:
                conexao.close()
            if not aguardar and _sqlite_ocupado(erro):
                yield False
                return
            raise FalhaArmazenamento("falha no armazenamento") from erro
        try:
            yield True
        finally:
            conexao.rollback()
            conexao.close()

    def _aad(self, owner, job_id, rev):
        return _AAD + json.dumps([owner, job_id, rev], separators=(",", ":")).encode()

    def _conectar_existente(self):
        uri = f"{self._caminho.absolute().as_uri()}?mode=rw"
        return sqlite3.connect(uri, uri=True, timeout=30)

    def _encode(self, job):
        obj = {
            "definicao": json.loads(_json_definicao(job.workflow.definicao)),
            "estado": job.estado.nome,
            "resultados": [
                {
                    "tarefa_id": r.tarefa_id,
                    "backend": r.backend,
                    "execucao_id": r.execucao_id,
                    "shots": r.shots,
                    "contagens": r.contagens,
                }
                for r in job.resultados
            ],
            "falha": job.falha,
            "criado_em": job.criado_em.isoformat(),
            "atualizado_em": job.atualizado_em.isoformat(),
            "workflow_id": job.workflow.id,
            "workflow_versao": job.workflow.versao,
            "tarefa_ativa": (
                {
                    "tarefa_id": job.tarefa_ativa.tarefa_id,
                    "backend": job.tarefa_ativa.backend,
                    "execucao_id": job.tarefa_ativa.execucao_id,
                    "submissao_iniciada": job.tarefa_ativa.submissao_iniciada,
                }
                if job.tarefa_ativa is not None
                else None
            ),
            "chave_idempotencia": job.chave_idempotencia,
            "fingerprint": job.fingerprint,
            "remoto": job.remoto,
        }
        return self._codificador._cifrar(
            json.dumps(obj, separators=(",", ":")).encode(),
            self._aad(job.proprietario_id, job.id, job.revisao),
        )

    def _decode(self, owner, job_id, rev, envelope):
        try:
            obj = json.loads(
                self._codificador._decifrar(envelope, self._aad(owner, job_id, rev))
            )
            wf = Workflow(
                owner,
                _definicao_de_json(
                    json.dumps(obj["definicao"], separators=(",", ":")).encode()
                ),
                id=obj["workflow_id"],
                versao=obj["workflow_versao"],
            )
            res = tuple(
                ResultadoTarefa(
                    x["tarefa_id"],
                    x["backend"],
                    x["execucao_id"],
                    x["shots"],
                    tuple(tuple(y) for y in x["contagens"]),
                )
                for x in obj["resultados"]
            )
            ativa_json = obj.get("tarefa_ativa")
            tarefa_ativa = (
                TarefaEmExecucao(
                    ativa_json["tarefa_id"],
                    ativa_json.get("backend"),
                    ativa_json.get("execucao_id"),
                    ativa_json.get("submissao_iniciada", False),
                )
                if ativa_json is not None
                else None
            )
            return Job(
                wf,
                id=job_id,
                estado=estado_por_nome(obj["estado"]),
                resultados=res,
                falha=obj["falha"],
                criado_em=datetime.fromisoformat(obj["criado_em"]),
                atualizado_em=datetime.fromisoformat(obj["atualizado_em"]),
                revisao=rev,
                tarefa_ativa=tarefa_ativa,
                chave_idempotencia=obj.get("chave_idempotencia"),
                fingerprint=obj.get("fingerprint"),
                remoto=obj.get("remoto", False),
            )
        except Exception as erro:
            if isinstance(erro, FalhaArmazenamento):
                raise
            raise FalhaArmazenamento("job indisponível") from None

    def adicionar(self, job):
        self._codificador.exigir_chave()
        try:
            with closing(self._conectar_existente()) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                validar_verificador(db, self._codificador, criar=True)
                cur = db.execute(
                    "INSERT INTO jobs(id,proprietario_id,revisao,envelope,remoto,pendente_remoto) VALUES(?,?,?,?,?,?)",
                    (
                        job.id,
                        job.proprietario_id,
                        job.revisao,
                        self._encode(job),
                        int(job.remoto),
                        int(
                            job.remoto
                            and job.estado.nome in ("PENDENTE", "EM_EXECUCAO")
                        ),
                    ),
                )
                if cur.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                db.commit()
        except sqlite3.Error as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def salvar(self, job):
        self._codificador.exigir_chave()
        try:
            with closing(self._conectar_existente()) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                validar_verificador(db, self._codificador)
                linha = db.execute(
                    "SELECT revisao,envelope FROM jobs WHERE id=? AND proprietario_id=?",
                    (job.id, job.proprietario_id),
                ).fetchone()
                if linha is None:
                    raise JobIndisponivel("job indisponível")
                if linha[0] != job.revisao - 1:
                    raise ConflitoRevisaoJob("revisão do job desatualizada")
                self._decode(job.proprietario_id, job.id, *linha)
                cur = db.execute(
                    "UPDATE jobs SET revisao=?, envelope=?, pendente_remoto=? WHERE id=? AND proprietario_id=? AND revisao=?",
                    (
                        job.revisao,
                        self._encode(job),
                        int(
                            job.remoto
                            and job.estado.nome in ("PENDENTE", "EM_EXECUCAO")
                        ),
                        job.id,
                        job.proprietario_id,
                        job.revisao - 1,
                    ),
                )
                if cur.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                db.commit()
                return job
        except sqlite3.Error as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def buscar(self, proprietario_id, job_id):
        self._codificador.exigir_chave()
        try:
            with closing(self._conectar_existente()) as db:
                row = db.execute(
                    "SELECT revisao,envelope FROM jobs WHERE id=? AND proprietario_id=?",
                    (job_id, proprietario_id),
                ).fetchone()
        except sqlite3.Error as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro
        if row is None:
            raise JobIndisponivel("job indisponível")
        return self._decode(proprietario_id, job_id, *row)

    def listar(self, proprietario_id):
        self._codificador.exigir_chave()
        try:
            with closing(self._conectar_existente()) as db:
                rows = db.execute(
                    "SELECT id,revisao,envelope FROM jobs WHERE proprietario_id=? ORDER BY rowid",
                    (proprietario_id,),
                ).fetchall()
        except sqlite3.Error as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro
        return tuple(self._decode(proprietario_id, *row) for row in rows)

    def listar_pendentes(self):
        self._codificador.exigir_chave()
        try:
            with closing(self._conectar_existente()) as db:
                rows = db.execute(
                    "SELECT id,proprietario_id,revisao,envelope FROM jobs WHERE pendente_remoto=1 ORDER BY rowid"
                ).fetchall()
        except sqlite3.Error as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro
        jobs = []
        for job_id, owner, rev, envelope in rows:
            try:
                job = self._decode(owner, job_id, rev, envelope)
            except FalhaArmazenamento:
                # Registros legados ou terminais corrompidos não bloqueiam a fila.
                continue
            if job.estado.nome in ("PENDENTE", "EM_EXECUCAO"):
                jobs.append(job)
        return tuple(jobs)


def _sqlite_ocupado(erro):
    codigo = getattr(erro, "sqlite_errorcode", None)
    return codigo in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or any(
        termo in str(erro).lower()
        for termo in ("database is locked", "database is busy")
    )
