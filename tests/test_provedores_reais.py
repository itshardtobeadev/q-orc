"""Testes locais dos adapters: sem credenciais e sem submissões de hardware."""

import base64
import json
from types import SimpleNamespace

import pytest
from qiskit.providers import JobStatus

from qorc.business.control.provedores import (
    Dispositivo,
    ErroProvedor,
    EstadoExecucao,
    ExecucaoRecusada,
    FalhaComunicacao,
    TipoDispositivo,
)
from qorc.business.model.workflow import DefinicaoTarefa
from qorc.infra.provedores.braket import ProvedorBraket, _ler_id
from qorc.infra.provedores.ibm import ProvedorIBM


def tarefa():
    return DefinicaoTarefa(
        "t1", "OPENQASM 3.0; qubit[1] q; bit[1] c; h q[0]; c[0] = measure q[0];", 100
    )


def test_recusa_submissao_fisica_sem_optin():
    device = Dispositivo(
        "ibm_test", "ibm", TipoDispositivo.FISICO, 5, 1000, portas=("x", "h", "cx")
    )
    with pytest.raises(ExecucaoRecusada):
        ProvedorIBM(service=object()).submeter(device, tarefa(), "chave")


def test_braket_id_persiste_arn_e_mapeamento():
    value = ProvedorBraket(
        {"device": "arn:aws:braket:us-east-1::device/qpu/test"}
    ).idempotente
    assert value is False
    task_id = (
        base64.urlsafe_b64encode(
            json.dumps(
                [
                    "arn:aws:braket:us-east-1:123:quantum-task/abc",
                    2,
                    [[1, 0], [0, 1]],
                ]
            ).encode()
        )
        .decode()
        .rstrip("=")
    )
    assert _ler_id(task_id) == (
        "arn:aws:braket:us-east-1:123:quantum-task/abc",
        2,
        [[1, 0], [0, 1]],
    )


def test_ibm_descobre_backend_com_sdk_injetado():
    backend = SimpleNamespace(
        name="ibm_test",
        num_qubits=5,
        configuration=lambda: SimpleNamespace(max_shots=4096, simulator=False),
        status=lambda: SimpleNamespace(operational=True, pending_jobs=2),
    )
    service = SimpleNamespace(backends=lambda: [backend])
    provider = ProvedorIBM(service=service)
    (device,) = provider.listar_dispositivos()
    assert device.nome == "ibm/ibm_test"
    assert device.pendentes == 2
    assert provider.compativel(device, tarefa())


def test_ibm_compila_isa_e_submete_pelo_sampler_injetado():
    backend = SimpleNamespace(
        name="ibm_test",
        num_qubits=5,
        configuration=lambda: SimpleNamespace(max_shots=4096, simulator=False),
        status=lambda: SimpleNamespace(operational=True, pending_jobs=0),
    )
    service = SimpleNamespace(backends=lambda: [backend], backend=lambda _name: backend)
    calls = {}

    class Job:
        def job_id(self):
            return "job-1"

    class Sampler:
        def __init__(self, **kwargs):
            calls["mode"] = kwargs["mode"]

        def run(self, circuits, *, shots):
            calls["circuit"] = circuits[0]
            calls["shots"] = shots
            return Job()

    provider = ProvedorIBM(
        service=service,
        permitir_execucao=True,
        sampler_factory=Sampler,
        compilador=lambda circuit, _backend: calls.update(compiled=True) or circuit,
    )
    (device,) = provider.listar_dispositivos()
    assert provider.submeter(device, tarefa(), "key") == "job-1"
    assert calls["compiled"] is True and calls["shots"] == 100


def test_braket_consulta_apos_recriar_adapter_e_normaliza_bits():
    arn = "arn:aws:braket:us-west-2:123:quantum-task/abc"
    task_id = (
        base64.urlsafe_b64encode(json.dumps([arn, 2, [[0, 1], [1, 0]]]).encode())
        .decode()
        .rstrip("=")
    )

    class Task:
        def __init__(self, task_arn, aws_session=None):
            assert task_arn == arn
            assert aws_session == "aws-session-us-west-2"

        def state(self):
            return "COMPLETED"

        def result(self):
            return SimpleNamespace(measured_qubits=[0, 1], measurement_counts={"10": 3})

    provider = ProvedorBraket(
        {}, session="aws-session-us-west-2", aws_task_factory=Task
    )
    result = provider.consultar(task_id)
    assert result.estado == "CONCLUIDA"
    assert result.contagens == (("10", 3),)


def test_rejeita_alias_braket_com_barra():
    with pytest.raises(ValueError):
        ProvedorBraket({"aws/device": "arn:example"})


def test_braket_lista_somente_qpu_e_capacidades_e_fila_reais():
    class FakeDevice:
        def __init__(self, arn, aws_session=None):
            self.arn = arn
            assert aws_session == "aws-session"
            self.type = "QPU" if arn.endswith("qpu") else "SIMULATOR"
            self.properties = SimpleNamespace(
                paradigm=SimpleNamespace(qubitCount=7, nativeGateSet=["rz"]),
                service=SimpleNamespace(shotsRange=[10, 2000]),
                action={
                    "braket.ir.openqasm.program": {
                        "supportedOperations": ["x", "h", "cx"]
                    }
                },
            )
            self.is_available = True

        def queue_depth(self):
            from braket.aws.aws_device import QueueType

            return SimpleNamespace(quantum_tasks={QueueType.NORMAL: "12"})

    provider = ProvedorBraket(
        {"hardware": "arn:qpu", "local": "arn:simulator"},
        session="aws-session",
        aws_device_factory=FakeDevice,
    )
    (device,) = provider.listar_dispositivos()
    assert device.id == "hardware"
    assert device.qubits == 7 and device.max_shots == 2000 and device.min_shots == 10
    assert device.pendentes == 12
    assert device.portas == ("x", "h", "cx")
    assert provider.compativel(device, tarefa())


def test_braket_submeter_recusa_simulador_mesmo_dispositivo_fabricado():
    class FakeDevice:
        type = "SIMULATOR"

        def __init__(self, arn, aws_session=None):
            pass

        @property
        def is_available(self):
            return True

    provider = ProvedorBraket(
        {"device": "arn:simulator"},
        aws_device_factory=FakeDevice,
        permitir_execucao=True,
    )
    fake_dispositivo = Dispositivo(
        "device", "braket", TipoDispositivo.FISICO, 4, 1000, portas=("x", "h", "cx")
    )
    with pytest.raises(ExecucaoRecusada):
        provider.submeter(fake_dispositivo, tarefa(), "key")


def test_ibm_submeter_recusa_backend_simulador_com_device_fabricado():
    backend = SimpleNamespace(
        configuration=lambda: SimpleNamespace(simulator=True),
    )
    provider = ProvedorIBM(
        service=SimpleNamespace(backend=lambda _name: backend), permitir_execucao=True
    )
    fake_dispositivo = Dispositivo(
        "ibm_test", "ibm", TipoDispositivo.FISICO, 4, 1000, portas=("x", "h", "cx")
    )
    with pytest.raises(ExecucaoRecusada):
        provider.submeter(fake_dispositivo, tarefa(), "key")


def test_compila_tarefa_com_circuit_sdk_real_sem_rede():
    from braket.circuits import Circuit

    from qorc.infra.provedores.braket import _analisar

    n, gates, measures = _analisar(tarefa())
    circuito = Circuit()
    for gate, indices in gates:
        getattr(circuito, "cnot" if gate == "cx" else gate)(*indices)
    circuito.measure([q for q, _ in sorted(measures)])
    assert isinstance(circuito, Circuit) and n == 1


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (JobStatus.QUEUED, EstadoExecucao.PENDENTE),
        (JobStatus.RUNNING, EstadoExecucao.EM_EXECUCAO),
        (JobStatus.CANCELLED, EstadoExecucao.INTERROMPIDA),
        (JobStatus.ERROR, EstadoExecucao.FALHOU),
    ],
)
def test_ibm_consulta_estados_job(status, expected):
    job = SimpleNamespace(status=lambda: status)
    provider = ProvedorIBM(service=SimpleNamespace(job=lambda _id: job))
    assert provider.consultar("job-1").estado == expected


def test_ibm_consulta_done_le_contagens_sampler_v2():
    counts = {"0": 21, "1": 79}
    job = SimpleNamespace(
        status=lambda: JobStatus.DONE,
        result=lambda: [
            SimpleNamespace(
                data=SimpleNamespace(c=SimpleNamespace(get_counts=lambda: counts))
            )
        ],
    )
    provider = ProvedorIBM(service=SimpleNamespace(job=lambda _id: job))
    result = provider.consultar("job-1")
    assert result.estado == EstadoExecucao.CONCLUIDA
    assert result.contagens == (("0", 21), ("1", 79))


def test_ibm_consulta_distingue_falha_de_transporte():
    def consultar_job(_id):
        raise ConnectionError("offline")

    provider = ProvedorIBM(service=SimpleNamespace(job=consultar_job))
    with pytest.raises(FalhaComunicacao):
        provider.consultar("job-1")


def test_ibm_credenciais_ausentes_ficam_na_fronteira_sdk(monkeypatch):
    import qiskit_ibm_runtime

    class SemCredenciais:
        def __init__(self):
            raise RuntimeError("credentials not found")

    monkeypatch.setattr(qiskit_ibm_runtime, "QiskitRuntimeService", SemCredenciais)
    with pytest.raises(FalhaComunicacao):
        ProvedorIBM().listar_dispositivos()


def test_braket_rejeita_execucao_id_sem_bijecao():
    valor = (
        base64.urlsafe_b64encode(
            json.dumps(
                ["arn:aws:braket:us-east-1:123:quantum-task/x", 2, [[0, 0]]]
            ).encode()
        )
        .decode()
        .rstrip("=")
    )
    with pytest.raises(ErroProvedor):
        _ler_id(valor)
