"""API FastAPI para uma frota local de simuladores Q-ORC."""

import fcntl
import hmac
import json
import multiprocessing
import os
import sqlite3
import threading
import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from qorc.business.model.workflow import DefinicaoTarefa
from qorc.infra.simuladores import BackendAer, BackendBraket


def executar_programa(simulador, identificador, programa_openqasm, shots):
    """Executa circuito num processo filho isolado dos runtimes nativos do servidor."""
    tarefa = DefinicaoTarefa(identificador, programa_openqasm, shots)
    backend = BackendAer() if simulador == "aer" else BackendBraket()
    return dict(backend.submeter(tarefa).coletar())


def criar_app(dispositivos=None, token=None, banco=None, workers=None):
    token = token if token is not None else os.getenv("QORC_EMULADOR_TOKEN")
    if not token:
        raise ValueError("QORC_EMULADOR_TOKEN é obrigatório")
    configurados = (
        dispositivos
        if dispositivos is not None
        else json.loads(os.getenv("QORC_EMULADOR_DISPOSITIVOS", "[]"))
    )
    banco = banco or os.getenv("QORC_EMULADOR_BANCO", "qorc-emulador.sqlite3")
    lockfile = open(str(banco) + ".lock", "a+")
    try:
        fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lockfile.close()
        raise RuntimeError("já existe serviço usando este banco") from None
    workers = workers or int(os.getenv("QORC_EMULADOR_WORKERS", "2"))
    conexao = sqlite3.connect(banco, check_same_thread=False, timeout=30)
    conexao.execute("PRAGMA journal_mode=WAL")
    conexao.execute(
        "CREATE TABLE IF NOT EXISTS dispositivos (id TEXT PRIMARY KEY, simulador TEXT, qubits INTEGER, max_shots INTEGER, disponivel INTEGER)"
    )
    conexao.execute(
        "CREATE TABLE IF NOT EXISTS execucoes (id TEXT PRIMARY KEY, dispositivo_id TEXT, chave TEXT, payload TEXT, estado TEXT, contagens TEXT, UNIQUE(dispositivo_id,chave))"
    )
    conexao.commit()
    lock = threading.RLock()
    pool = ThreadPoolExecutor(max_workers=workers)
    simulador_pool = ProcessPoolExecutor(
        max_workers=workers, mp_context=multiprocessing.get_context("spawn")
    )
    reservados = set()
    encerrando = False
    adapters = {"aer": BackendAer, "braket": BackendBraket}
    for d in configurados:
        if d.get("simulador") not in adapters:
            raise ValueError("simulador deve ser aer ou braket")
        conexao.execute(
            "INSERT INTO dispositivos VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET simulador=excluded.simulador,qubits=excluded.qubits,max_shots=excluded.max_shots",
            (
                d["id"],
                d["simulador"],
                d["qubits"],
                d["max_shots"],
                int(d["disponivel"]),
            ),
        )
    configurados_ids = [d["id"] for d in configurados]
    with lock:
        if configurados_ids:
            placeholders = ",".join("?" for _ in configurados_ids)
            conexao.execute(
                f"UPDATE dispositivos SET disponivel=0 WHERE id NOT IN ({placeholders})",
                configurados_ids,
            )
            # Filas sem dispositivo configurado são encerradas ao detectar a remoção.
            conexao.execute(
                f"UPDATE execucoes SET estado='FALHOU' WHERE estado='PENDENTE' AND dispositivo_id NOT IN ({placeholders})",
                configurados_ids,
            )
        else:
            conexao.execute("UPDATE dispositivos SET disponivel=0")
            conexao.execute(
                "UPDATE execucoes SET estado='FALHOU' WHERE estado='PENDENTE'"
            )
    conexao.execute(
        "UPDATE execucoes SET estado='INTERROMPIDA' WHERE estado='EM_EXECUCAO'"
    )
    conexao.commit()

    @asynccontextmanager
    async def lifespan(app):
        nonlocal encerrando
        agendar()
        try:
            yield
        finally:
            encerrando = True
            # A execução ativa termina; coordenadores não devem drenar pendências novas.
            pool.shutdown(wait=True, cancel_futures=True)
            simulador_pool.shutdown(wait=True, cancel_futures=True)
            with lock:
                conexao.close()
                fcntl.flock(lockfile, fcntl.LOCK_UN)
                lockfile.close()

    app = FastAPI(lifespan=lifespan)
    app.state.db, app.state.lock, app.state.pool = conexao, lock, pool

    def auth(authorization):
        if authorization != f"Bearer {token}":
            raise HTTPException(401, "não autorizado")

    def row_device(i):
        r = conexao.execute(
            "SELECT id,simulador,qubits,max_shots,disponivel FROM dispositivos WHERE id=?",
            (i,),
        ).fetchone()
        if not r:
            raise HTTPException(404, "dispositivo não encontrado")
        p = conexao.execute(
            "SELECT count(*) FROM execucoes WHERE dispositivo_id=? AND estado IN ('PENDENTE','EM_EXECUCAO')",
            (i,),
        ).fetchone()[0]
        return dict(
            id=r[0],
            simulador=r[1],
            qubits=r[2],
            max_shots=r[3],
            disponivel=bool(r[4]),
            pendentes=p,
            portas=["x", "h", "cx"],
        )

    def executar(eid):
        with lock:
            e = conexao.execute(
                "SELECT dispositivo_id,payload FROM execucoes WHERE id=? AND estado='PENDENTE'",
                (eid,),
            ).fetchone()
            if not e:
                reservados.discard(eid)
                agendar()
                return
            did, payload = e
            if conexao.execute(
                "SELECT count(*) FROM execucoes WHERE dispositivo_id=? AND estado='EM_EXECUCAO'",
                (did,),
            ).fetchone()[0]:
                reservados.discard(eid)
                agendar()
                return
            d = conexao.execute(
                "SELECT simulador,disponivel FROM dispositivos WHERE id=?", (did,)
            ).fetchone()
            if not d or not d[1]:
                conexao.execute(
                    "UPDATE execucoes SET estado='PENDENTE' WHERE id=?", (eid,)
                )
                conexao.commit()
                reservados.discard(eid)
                return
            conexao.execute(
                "UPDATE execucoes SET estado='EM_EXECUCAO' WHERE id=?", (eid,)
            )
            conexao.commit()
        try:
            p = json.loads(payload)
            resultado = simulador_pool.submit(
                executar_programa, d[0], eid, p["programa_openqasm"], p["shots"]
            ).result()
            with lock:
                conexao.execute(
                    "UPDATE execucoes SET estado='CONCLUIDA',contagens=? WHERE id=?",
                    (json.dumps(dict(resultado)), eid),
                )
                conexao.commit()
        except Exception:
            with lock:
                conexao.execute(
                    "UPDATE execucoes SET estado='FALHOU' WHERE id=?", (eid,)
                )
                conexao.commit()
        finally:
            with lock:
                reservados.discard(eid)
        if not encerrando:
            agendar()

    def agendar():
        with lock:
            if encerrando:
                return
            emcurso = len(reservados)
            livres = max(0, workers - emcurso)
            if livres == 0:
                return
            pendentes = conexao.execute(
                "SELECT e.id FROM execucoes e JOIN dispositivos d ON d.id=e.dispositivo_id WHERE e.estado='PENDENTE' AND d.disponivel=1 ORDER BY e.rowid"
            ).fetchall()
            # Transição atômica impede dois agendadores locais de escolherem a mesma fila.
            dispositivos_em_curso = {
                x[0]
                for x in conexao.execute(
                    "SELECT dispositivo_id FROM execucoes WHERE estado='EM_EXECUCAO'"
                )
            }
            selecionados = []
            for (eid,) in pendentes:
                if eid in reservados:
                    continue
                dev = conexao.execute(
                    "SELECT dispositivo_id FROM execucoes WHERE id=?", (eid,)
                ).fetchone()[0]
                if dev not in dispositivos_em_curso:
                    selecionados.append(eid)
                    dispositivos_em_curso.add(dev)
                if len(selecionados) >= livres:
                    break
            for eid in selecionados:
                reservados.add(eid)
                pool.submit(executar, eid)

    app.state.agendar = agendar

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.middleware("http")
    async def autenticar(request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        credencial = request.headers.get("authorization") or ""
        if not hmac.compare_digest(credencial, f"Bearer {token}"):
            return JSONResponse({"detail": "não autorizado"}, status_code=401)
        return await call_next(request)

    @app.get("/v1/dispositivos")
    def listar():
        with lock:
            return [
                row_device(x[0])
                for x in conexao.execute(
                    "SELECT id FROM dispositivos ORDER BY id"
                ).fetchall()
            ]

    @app.get("/v1/dispositivos/{ident}")
    def consultar_disp(ident):
        with lock:
            return row_device(ident)

    @app.patch("/v1/dispositivos/{ident}")
    def disponibilidade(ident, body: dict):
        with lock:
            row_device(ident)
            if type(body.get("disponivel")) is not bool:
                raise HTTPException(400, "disponivel deve ser booleano")
            conexao.execute(
                "UPDATE dispositivos SET disponivel=? WHERE id=?",
                (int(body["disponivel"]), ident),
            )
            conexao.commit()
            result = row_device(ident)
            if body["disponivel"]:
                agendar()
            return result

    @app.post("/v1/dispositivos/{ident}/execucoes")
    def submeter(
        ident,
        body: dict,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        if not idempotency_key:
            raise HTTPException(400, "Idempotency-Key obrigatório")
        p = {
            "programa_openqasm": body.get("programa_openqasm"),
            "shots": body.get("shots"),
        }
        if (
            not isinstance(p["programa_openqasm"], str)
            or type(p["shots"]) is not int
            or p["shots"] <= 0
        ):
            raise HTTPException(400, "programa/shots inválidos")
        with lock:
            d = row_device(ident)
            old = conexao.execute(
                "SELECT id,payload FROM execucoes WHERE dispositivo_id=? AND chave=?",
                (ident, idempotency_key),
            ).fetchone()
            payload = json.dumps(p, sort_keys=True)
            if old:
                if old[1] != payload:
                    raise HTTPException(409, "chave reutilizada com payload diferente")
                return {"id": old[0]}
            if not d["disponivel"]:
                raise HTTPException(409, "dispositivo indisponível")
            if p["shots"] > d["max_shots"]:
                raise HTTPException(400, "shots fora dos limites")
            try:
                from qorc.infra.simuladores import _analisar

                if (
                    _analisar(
                        DefinicaoTarefa("validacao", p["programa_openqasm"], p["shots"])
                    )[0]
                    > d["qubits"]
                ):
                    raise HTTPException(400, "programa excede qubits do dispositivo")
            except ValueError as erro:
                raise HTTPException(400, str(erro)) from None
            eid = str(uuid.uuid4())
            conexao.execute(
                "INSERT INTO execucoes VALUES (?,?,?,?,?,NULL)",
                (eid, ident, idempotency_key, payload, "PENDENTE"),
            )
            conexao.commit()
            agendar()
            return {"id": eid}

    @app.get("/v1/execucoes/{ident}")
    def consultar_exec(ident):
        with lock:
            r = conexao.execute(
                "SELECT id,dispositivo_id,estado,contagens FROM execucoes WHERE id=?",
                (ident,),
            ).fetchone()
            if not r:
                raise HTTPException(404, "execução não encontrada")
            return dict(
                id=r[0],
                dispositivo_id=r[1],
                estado=r[2],
                contagens=json.loads(r[3]) if r[3] else None,
            )

    return app


def main():
    import uvicorn

    uvicorn.run(
        criar_app(),
        host=os.getenv("QORC_EMULADOR_HOST", "127.0.0.1"),
        port=int(os.getenv("QORC_EMULADOR_PORTA", "8766")),
    )


if __name__ == "__main__":
    main()
