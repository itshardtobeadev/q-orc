import sys
import types

import pytest

from qorc.business.model.workflow import DefinicaoTarefa
from qorc.infra import simuladores
from qorc.infra.simuladores import BackendAer, BackendBraket


@pytest.mark.parametrize("backend", [BackendAer(), BackendBraket()])
@pytest.mark.parametrize(("gate", "esperado"), [("x q[0];", "01"), ("x q[1];", "10")])
def test_simuladores_devolvem_bits_canonicos_msb_lsb(backend, gate, esperado):
    tarefa = DefinicaoTarefa(
        "x",
        f'OPENQASM 3.0; include "stdgates.inc"; qubit[2] q; bit[2] c; '
        f"{gate} c[0] = measure q[0]; c[1] = measure q[1];",
        32,
    )

    submissao = backend.submeter(tarefa)

    assert backend.compativel(tarefa)
    assert submissao.id_externo
    assert submissao.aguardar_resultado() == ((esperado, 32),)


@pytest.mark.parametrize("backend", [BackendAer(), BackendBraket()])
def test_simuladores_preservam_invariantes_estatisticas_de_bell(backend):
    tarefa = DefinicaoTarefa(
        "bell",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; h q[0]; cx q[0], q[1]; "
        "c[0] = measure q[0]; c[1] = measure q[1];",
        256,
    )

    counts = dict(backend.submeter(tarefa).aguardar_resultado())

    assert set(counts) == {"00", "11"}
    assert sum(counts.values()) == 256
    assert all(90 <= count <= 166 for count in counts.values())


@pytest.mark.parametrize("backend", [BackendAer(), BackendBraket()])
@pytest.mark.parametrize(
    "programa",
    [
        'OPENQASM 3.0; include "arquivo.qasm"; qubit[1] q; bit[1] c; c[0] = measure q[0];',
        "OPENQASM 3.0; qubit[1] q; bit[1] c; z q[0]; c[0] = measure q[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = measure q[0]; x q[0];",
        'OPENQASM 3.0; include "./stdgates.inc"; qubit[1] q; bit[1] c; c = measure q;',
        "OPENQASM 3.0; qubit[2] q; bit[1] c; c = measure q;",
        "OPENQASM 3.0; qubit[2] q; bit[1] c;",
        "OPENQASM 3.0; qubit[17] q; bit[17] c; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[17] c; c = measure q;",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[2]; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = measure q[0]; c[0] = measure q[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c = measure q[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = measure q;",
        "OPENQASM 3.0; x q[0]; qubit[1] q; bit[1] c; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; qubit[1] r; bit[1] c; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; bit[1] d; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; z q[0]; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; inv @ x q[0]; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; x[100ns] q[0]; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] q; q = measure q;",
        "OPENQASM 3.0; qubit[1] q; int[1] c; c = measure q;",
        "OPENQASM 3.0; qubit[1+1] q; bit[2] c; c = measure q;",
        "OPENQASM 3.0; qubit[2] q; bit[1+1] c; c = measure q;",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[0], q[1]; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; reset q[0]; c = measure q;",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; measure q; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[1] = measure q[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = measure r[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; d[0] = measure q[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = 1;",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[1+0]; c = measure q;",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[0,1]; c = measure q;",
    ],
)
def test_recusa_programas_fora_do_subconjunto(backend, programa):
    tarefa = DefinicaoTarefa("ruim", programa, 10)

    assert not backend.compativel(tarefa)
    with pytest.raises(ValueError):
        backend.submeter(tarefa)


@pytest.mark.parametrize("backend", [BackendAer(), BackendBraket()])
def test_normaliza_mapeamento_cruzado_de_medicao(backend):
    tarefa = DefinicaoTarefa(
        "cruzado",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[0]; "
        "c[1] = measure q[0]; c[0] = measure q[1];",
        16,
    )

    assert backend.submeter(tarefa).aguardar_resultado() == (("10", 16),)


@pytest.mark.parametrize("backend", [BackendAer(), BackendBraket()])
def test_aceita_medicao_de_registros_inteiros(backend):
    tarefa = DefinicaoTarefa(
        "registro",
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[0]; c = measure q;",
        16,
    )

    assert backend.submeter(tarefa).aguardar_resultado() == (("01", 16),)


@pytest.mark.parametrize(
    "programa",
    [
        "OPENQASM 3.0; qubit[2] q; bit[2] c; cx q[0], q[0]; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c = 0; c = measure q;",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; x q[0] duration[1ns]; c = measure q;",
    ],
)
def test_rejeita_operacoes_que_nao_pode_traduzir_sem_perda(programa):
    tarefa = DefinicaoTarefa("inválida", programa, 4)
    backend = BackendAer()

    assert not backend.compativel(tarefa)
    with pytest.raises(ValueError):
        backend.submeter(tarefa)


@pytest.mark.parametrize("shots, tamanho", [(100_001, 1), (4, 17)])
def test_limites_locais_sao_validados_antes_de_criar_simulador(shots, tamanho):
    tarefa = DefinicaoTarefa(
        "limite",
        f"OPENQASM 3.0; qubit[{tamanho}] q; bit[{tamanho}] c; c = measure q;",
        shots,
    )

    assert not BackendAer().compativel(tarefa)
    assert not BackendBraket().compativel(tarefa)
    with pytest.raises(ValueError):
        BackendAer().submeter(tarefa)


@pytest.mark.parametrize(
    "programa",
    [
        "OPENQASM 3.0; qubit[2] q; bit[2] c; x q[0]; c[0] = measure q[0];",
        "OPENQASM 3.0; qubit[1] q; bit[1] c; c[0] = measure q[0]; c[0] = measure q[0];",
    ],
)
def test_rejeita_medicao_incompleta_ou_duplicada(programa):
    assert not BackendAer().compativel(DefinicaoTarefa("medida", programa, 4))


def test_openqasm_ausente_e_reportado_como_dependencia_opcional(monkeypatch):
    importar = __import__

    def sem_openqasm(nome, *args, **kwargs):
        if nome == "openqasm3" or nome.startswith("openqasm3."):
            raise ImportError("ausente no teste")
        return importar(nome, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", sem_openqasm)

    with pytest.raises(RuntimeError, match="openqasm3"):
        simuladores._analisar(DefinicaoTarefa("teste", "OPENQASM 3.0;", 1))


def test_parser_rejeita_sintaxe_invalida_sem_expor_programa(capsys):
    tarefa = DefinicaoTarefa("sintaxe", "OPENQASM 3.0; ???", 1)

    with pytest.raises(
        simuladores.ProgramaOpenQASMIncompativel, match="sintaxe"
    ) as erro:
        simuladores._analisar(tarefa)

    assert "???" not in str(erro.value)
    assert capsys.readouterr().err == ""


def test_parser_recusa_versao_openqasm_diferente():
    tarefa = DefinicaoTarefa(
        "versao", "OPENQASM 2.0; qreg q[1]; creg c[1]; measure q -> c;", 1
    )

    with pytest.raises(simuladores.ProgramaOpenQASMIncompativel):
        simuladores._analisar(tarefa)


def test_parser_exige_versao_30_exata():
    tarefa = DefinicaoTarefa(
        "versao", "OPENQASM 3.1; qubit[1] q; bit[1] c; c = measure q;", 1
    )

    with pytest.raises(simuladores.ProgramaOpenQASMIncompativel, match="3.0"):
        simuladores._analisar(tarefa)


@pytest.mark.parametrize(
    ("backend", "modulo"), [(BackendAer(), "qiskit"), (BackendBraket(), "braket")]
)
def test_dependencia_do_simulador_e_opcional(backend, modulo, monkeypatch):
    tarefa = DefinicaoTarefa(
        "opcional", "OPENQASM 3.0; qubit[1] q; bit[1] c; c = measure q;", 1
    )
    importar = __import__

    def sem_sdk(nome, *args, **kwargs):
        if nome == modulo or nome.startswith(f"{modulo}."):
            raise ImportError("ausente no teste")
        return importar(nome, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", sem_sdk)

    with pytest.raises(RuntimeError, match=modulo):
        backend.submeter(tarefa)


def _tarefa_simples():
    return DefinicaoTarefa(
        "falha", "OPENQASM 3.0; qubit[1] q; bit[1] c; c = measure q;", 2
    )


def _instalar_aer_falso(monkeypatch, *, falha_run=False, resultado=None):
    class Circuit:
        def __init__(self, *args):
            pass

        def measure(self, *args):
            pass

    class Job:
        def job_id(self):
            return "aer-local"

        def result(self):
            if isinstance(resultado, Exception):
                raise resultado
            return resultado or types.SimpleNamespace(
                success=True, get_counts=lambda: {"0": 2}
            )

    class Simulator:
        def __init__(self, **kwargs):
            pass

        def run(self, *args, **kwargs):
            if falha_run:
                raise ValueError("detalhe privado no erro nativo")
            return Job()

    qiskit = types.ModuleType("qiskit")
    qiskit.QuantumCircuit = Circuit
    aer = types.ModuleType("qiskit_aer")
    aer.AerSimulator = Simulator
    monkeypatch.setitem(sys.modules, "qiskit", qiskit)
    monkeypatch.setitem(sys.modules, "qiskit_aer", aer)


@pytest.mark.parametrize("modo", ["run", "result", "sem_sucesso"])
def test_normaliza_falhas_do_aer_na_fronteira_nativa(monkeypatch, modo):
    falha_run = modo == "run"
    resultado = ValueError("QASM privado") if modo == "result" else None
    if modo == "sem_sucesso":
        resultado = types.SimpleNamespace(success=False, get_counts=lambda: {})
    _instalar_aer_falso(monkeypatch, falha_run=falha_run, resultado=resultado)

    backend = BackendAer()
    if falha_run:
        with pytest.raises(RuntimeError, match="Aer") as erro:
            backend.submeter(_tarefa_simples())
        assert erro.value.__cause__ is None
    else:
        submissao = backend.submeter(_tarefa_simples())
        with pytest.raises(RuntimeError, match="Aer"):
            submissao.aguardar_resultado()


def _instalar_braket_falso(monkeypatch, *, falha_run=False, resultado=None):
    class Circuit:
        def __getattr__(self, _nome):
            return lambda *args: self

        def measure(self, *args):
            pass

    class Task:
        id = "braket-local"

        def result(self):
            if isinstance(resultado, Exception):
                raise resultado
            return resultado or types.SimpleNamespace(
                measurement_counts={"0": 2}, measured_qubits=[0]
            )

    class Simulator:
        def __init__(self, **kwargs):
            pass

        def run(self, *args, **kwargs):
            if falha_run:
                raise ValueError("detalhe privado no erro nativo")
            return Task()

    circuits = types.ModuleType("braket.circuits")
    circuits.Circuit = Circuit
    devices = types.ModuleType("braket.devices")
    devices.LocalSimulator = Simulator
    braket = types.ModuleType("braket")
    braket.__path__ = []
    monkeypatch.setitem(sys.modules, "braket", braket)
    monkeypatch.setitem(sys.modules, "braket.circuits", circuits)
    monkeypatch.setitem(sys.modules, "braket.devices", devices)


@pytest.mark.parametrize("modo", ["run", "result", "ordem"])
def test_normaliza_falhas_do_braket_na_fronteira_nativa(monkeypatch, modo):
    falha_run = modo == "run"
    resultado = ValueError("QASM privado") if modo == "result" else None
    if modo == "ordem":
        resultado = types.SimpleNamespace(
            measurement_counts={"0": 2}, measured_qubits=[1]
        )
    _instalar_braket_falso(monkeypatch, falha_run=falha_run, resultado=resultado)

    backend = BackendBraket()
    if falha_run:
        with pytest.raises(RuntimeError, match="Braket") as erro:
            backend.submeter(_tarefa_simples())
        assert erro.value.__cause__ is None
    else:
        submissao = backend.submeter(_tarefa_simples())
        with pytest.raises(RuntimeError, match="Braket"):
            submissao.aguardar_resultado()


def test_capacidades_sao_publicas_imutaveis_e_consultaveis():
    assert BackendAer().capacidades.max_qubits == 16
    assert BackendAer().capacidades.max_shots == 100_000
    assert BackendAer().capacidades.portas == ("x", "h", "cx")
    assert BackendBraket().capacidades is BackendAer().capacidades
    with pytest.raises((AttributeError, TypeError)):
        BackendAer().capacidades.max_qubits = 32
