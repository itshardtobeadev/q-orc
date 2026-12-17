"""Integração HTTP com simuladores locais, sem cliente ASGI em memória."""

import json
import socket
import threading
import time
import uuid

import pytest
import uvicorn

from qorc_emulador import ClienteEmulador, ErroHTTPEmulador
from qorc_emulador.servico import criar_app

TOKEN = "integration-secret"
X = 'OPENQASM 3.0; include "stdgates.inc"; qubit[1] q; bit[1] c; x q[0]; c[0] = measure q[0];'
BELL = 'OPENQASM 3.0; include "stdgates.inc"; qubit[2] q; bit[2] c; h q[0]; cx q[0], q[1]; c[0] = measure q[0]; c[1] = measure q[1];'
CONFIG = [
    {
        "id": "aer",
        "simulador": "aer",
        "qubits": 4,
        "max_shots": 500,
        "disponivel": True,
    },
    {
        "id": "braket",
        "simulador": "braket",
        "qubits": 4,
        "max_shots": 500,
        "disponivel": True,
    },
    {
        "id": "offline",
        "simulador": "aer",
        "qubits": 1,
        "max_shots": 2,
        "disponivel": False,
    },
]


class Servidor:
    def __init__(self, db):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        self.app = criar_app(CONFIG, token=TOKEN, banco=str(db), workers=1)
        self.server = uvicorn.Server(
            uvicorn.Config(
                self.app, host="127.0.0.1", port=self.port, log_level="critical"
            )
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        for _ in range(200):
            if self.server.started:
                break
            time.sleep(0.01)
        assert self.server.started
        self.cliente = ClienteEmulador(f"http://127.0.0.1:{self.port}", TOKEN)

    def fechar(self):
        self.server.should_exit = True
        self.thread.join(timeout=10)
        assert not self.thread.is_alive()


@pytest.fixture
def servidor(tmp_path):
    s = Servidor(tmp_path / "emulador.db")
    yield s
    s.fechar()


def chave():
    return str(uuid.uuid4())


def test_auth_dispositivos_capacidade_e_disponibilidade(servidor):
    c = servidor.cliente
    assert {d["id"] for d in c.listar_dispositivos()} == {"aer", "braket", "offline"}
    assert c.consultar_dispositivo("aer")["portas"] == ["x", "h", "cx"]
    with pytest.raises(ErroHTTPEmulador) as e:
        ClienteEmulador(c.url, "errado").listar_dispositivos()
    assert e.value.status == 401
    with pytest.raises(ErroHTTPEmulador) as e:
        c.submeter("offline", X, 1, chave())
    assert e.value.status == 409
    with pytest.raises(ErroHTTPEmulador) as e:
        c.submeter("aer", X, 501, chave())
    assert e.value.status == 400
    c.definir_disponibilidade("offline", True)
    assert c.consultar_dispositivo("offline")["disponivel"] is True


@pytest.mark.parametrize(
    "device,program,expected", [("aer", X, {"1": 32}), ("braket", X, {"1": 32})]
)
def test_execucao_deterministica_simuladores_reais(servidor, device, program, expected):
    c = servidor.cliente
    eid = c.submeter(device, program, 32, chave())
    assert c.aguardar(eid, timeout=30)["estado"] == "CONCLUIDA"
    assert c.resultados(eid) == expected


@pytest.mark.parametrize("device", ["aer", "braket"])
def test_bell_mantem_correlacao_no_simulador_real(servidor, device):
    result = servidor.cliente.aguardar(
        servidor.cliente.submeter(device, BELL, 300, chave()), timeout=30
    )
    assert result["estado"] == "CONCLUIDA"
    assert set(result["contagens"]) <= {"00", "11"}
    assert sum(result["contagens"].values()) == 300


def test_idempotencia_payload_conflict_e_corrida_concorrente(servidor):
    from concurrent.futures import ThreadPoolExecutor

    c = servidor.cliente
    idem = chave()
    with ThreadPoolExecutor(8) as executor:
        ids = list(executor.map(lambda _: c.submeter("aer", X, 20, idem), range(8)))
    assert len(set(ids)) == 1
    with pytest.raises(ErroHTTPEmulador) as e:
        c.submeter("aer", BELL, 20, idem)
    assert e.value.status == 409
    assert c.aguardar(ids[0], timeout=30)["estado"] == "CONCLUIDA"


def test_persistencia_resultado_apos_reiniciar_servico(tmp_path):
    db = tmp_path / "persist.db"
    first = Servidor(db)
    eid = first.cliente.submeter("aer", X, 12, chave())
    final = first.cliente.aguardar(eid, timeout=30)
    first.fechar()
    second = Servidor(db)
    try:
        assert second.cliente.consultar(eid) == final
    finally:
        second.fechar()


def test_pendente_retoma_apos_reinicializacao(tmp_path):
    """Uma linha PENDENTE durável é retomada pelo startup do novo processo."""
    db = tmp_path / "pending.db"
    first = Servidor(db)
    first.fechar()
    # Cria uma tarefa persistida antes de iniciar o servidor que vai retomá-la.
    import sqlite3

    con = sqlite3.connect(db)
    eid = str(uuid.uuid4())
    con.execute(
        "INSERT INTO execucoes VALUES (?,?,?,?,?,NULL)",
        (
            eid,
            "aer",
            chave(),
            json.dumps({"programa_openqasm": X, "shots": 8}, sort_keys=True),
            "PENDENTE",
        ),
    )
    con.commit()
    con.close()
    second = Servidor(db)
    try:
        assert second.cliente.aguardar(eid, timeout=30)["contagens"] == {"1": 8}
    finally:
        second.fechar()


def test_pendencia_offline_persiste_ate_reativacao(tmp_path):
    db = tmp_path / "offline-pending.db"
    first = Servidor(db)
    first.fechar()
    import sqlite3

    con = sqlite3.connect(db)
    eid = str(uuid.uuid4())
    con.execute(
        "INSERT INTO execucoes VALUES (?,?,?,?,?,NULL)",
        (
            eid,
            "offline",
            chave(),
            json.dumps({"programa_openqasm": X, "shots": 2}, sort_keys=True),
            "PENDENTE",
        ),
    )
    con.commit()
    con.close()
    second = Servidor(db)
    try:
        assert second.cliente.consultar(eid)["estado"] == "PENDENTE"
        second.cliente.definir_disponibilidade("offline", True)
        assert second.cliente.aguardar(eid, timeout=30)["contagens"] == {"1": 2}
    finally:
        second.fechar()


def test_remover_dispositivo_falha_pendentes_e_oculta_disponibilidade(tmp_path):
    db = tmp_path / "removed.db"
    first = Servidor(db)
    first.fechar()
    import sqlite3

    con = sqlite3.connect(db)
    eid = str(uuid.uuid4())
    con.execute(
        "INSERT INTO execucoes VALUES (?,?,?,?,?,NULL)",
        (
            eid,
            "aer",
            chave(),
            json.dumps({"programa_openqasm": X, "shots": 2}, sort_keys=True),
            "PENDENTE",
        ),
    )
    con.commit()
    con.close()
    # Reiniciar sem o dispositivo aplica política terminal para a fila orphan.
    s = Servidor.__new__(Servidor)
    import socket

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    s.port = sock.getsockname()[1]
    sock.close()
    config = [d for d in CONFIG if d["id"] != "aer"]
    s.app = criar_app(config, token=TOKEN, banco=str(db), workers=1)
    s.server = uvicorn.Server(
        uvicorn.Config(s.app, host="127.0.0.1", port=s.port, log_level="critical")
    )
    s.thread = threading.Thread(target=s.server.run, daemon=True)
    s.thread.start()
    for _ in range(200):
        if s.server.started:
            break
        time.sleep(0.01)
    s.cliente = ClienteEmulador(f"http://127.0.0.1:{s.port}", TOKEN)
    try:
        assert s.cliente.consultar(eid)["estado"] == "FALHOU"
        removido = s.cliente.consultar_dispositivo("aer")
        assert removido["disponivel"] is False
    finally:
        s.fechar()
