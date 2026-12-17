"""Demonstração ponta a ponta contra API e emulador em processos separados."""

import os
import time
import uuid

import httpx

from examples.extensoes import executar_exemplo
from qorc.cliente import ClienteQorc
from qorc_emulador.cliente import ClienteEmulador, ErroHTTPEmulador


def esperar_health(url, timeout=60):
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        try:
            if httpx.get(url.rstrip("/") + "/health", timeout=2).is_success:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise TimeoutError(f"serviço não iniciou: {url}")


def main():
    api = os.getenv("QORC_API_URL", "http://127.0.0.1:8765")
    emu_url = os.getenv("QORC_EMULADOR_URL", "http://127.0.0.1:8766")
    emu_token = os.environ["QORC_EMULADOR_TOKEN"]
    esperar_health(api)
    emu = ClienteEmulador(emu_url, emu_token)
    devices = emu.listar_dispositivos()
    assert len(devices) >= 2, "demonstração requer dois dispositivos"

    # Prova que o emulador rejeita ausência/erro de autenticação.
    try:
        ClienteEmulador(emu_url, "token-incorreto").listar_dispositivos()
    except ErroHTTPEmulador as erro:
        assert erro.status == 401, erro.status
        print("autenticação do emulador: token inválido rejeitado")
    else:
        raise AssertionError("emulador aceitou token inválido")

    # Exercita estado indisponível e o restaura antes de submeter o workflow.
    device_id = devices[0]["id"]
    emu.definir_disponibilidade(device_id, False)
    try:
        assert not emu.consultar_dispositivo(device_id)["disponivel"]
        try:
            emu.submeter(
                device_id,
                "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = measure q[0];",
                8,
            )
        except ErroHTTPEmulador as erro:
            assert erro.status == 409
        else:
            raise AssertionError("dispositivo offline aceitou uma submissão nova")
    finally:
        emu.definir_disponibilidade(device_id, True)

    # Exercita ambos os circuitos diretamente pelo SDK do emulador.
    aer_id = next(d["id"] for d in devices if d["simulador"] == "aer")
    braket_id = next(d["id"] for d in devices if d["simulador"] == "braket")
    programa_x = "OPENQASM 3.0; qubit[1] q; bit[1] c; x q[0]; c[0] = measure q[0];"
    x_id = emu.submeter(aer_id, programa_x, 32)
    segundo_x_id = emu.submeter(aer_id, programa_x, 32)
    bell_id = emu.submeter(
        braket_id,
        "OPENQASM 3.0; qubit[2] q; bit[2] c; h q[0]; cx q[0], q[1]; c[0] = measure q[0]; c[1] = measure q[1];",
        128,
    )
    deterministic = emu.aguardar(x_id, timeout=60, intervalo=0.1)
    segundo_x = emu.aguardar(segundo_x_id, timeout=60, intervalo=0.1)
    bell = emu.aguardar(bell_id, timeout=60, intervalo=0.1)
    assert deterministic["estado"] == "CONCLUIDA" and deterministic["contagens"] == {
        "1": 32
    }
    assert segundo_x["contagens"] == deterministic["contagens"]
    assert bell["estado"] == "CONCLUIDA", bell
    assert set(bell["contagens"]) == {"00", "11"}, bell
    assert sum(bell["contagens"].values()) == 128
    print("SDK do emulador: X determinístico e Bell concluídos; fila aceita dois jobs")

    with ClienteQorc(api) as qorc:
        assert (
            httpx.get(api.rstrip("/") + "/v1/workflows", timeout=5).status_code == 401
        )
        qorc.abrir_sessao(
            os.environ["QORC_ADMIN_LOGIN"], os.environ["QORC_ADMIN_SENHA"]
        )
        assert qorc.listar_dispositivos()
        workflow = qorc.criar_workflow(
            {
                "nome": "demo DAG " + uuid.uuid4().hex[:8],
                "tarefas": [
                    {
                        "id": "deterministico",
                        "programa_openqasm": "OPENQASM 3.0; qubit[1] q; bit[1] c; x q[0]; c[0] = measure q[0];",
                        "shots": 32,
                    },
                    {
                        "id": "bell",
                        "programa_openqasm": "OPENQASM 3.0; qubit[2] q; bit[2] c; h q[0]; cx q[0], q[1]; c[0] = measure q[0]; c[1] = measure q[1];",
                        "shots": 128,
                        "dependencias": ["deterministico"],
                    },
                ],
            }
        )
        job = qorc.submeter_job(workflow["id"], chave=uuid.uuid4().hex)
        assert job["estado"] == "PENDENTE", job
        print(f"job enfileirado: {job['id']}")
        atual = qorc.aguardar_job(job["id"], timeout=90, intervalo=0.25)
        assert atual["estado"] == "CONCLUIDO", atual
        assert len(atual["resultados"]) == 2, atual
        assert dict(atual["resultados"][0]["contagens"]) == {"1": 32}, atual
        assert set(dict(atual["resultados"][1]["contagens"])) == {"00", "11"}
        assert {j["id"] for j in qorc.listar_jobs()} >= {job["id"]}
        print("resultados determinístico + Bell:", atual["resultados"])

    # Executa aplicação externa com composição, strategy, observer e provider próprios.
    job_extensao = executar_exemplo(emu_url, emu_token, braket_id)
    print("composição externa concluída:", job_extensao.id)


if __name__ == "__main__":
    main()
