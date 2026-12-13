# Prototipação exploratória

## Ambiente e preparação

Experimento executado em 13/12/2026 (UTC), em Linux x86-64 com CPython 3.12.14, em ambiente virtual isolado. Foram usados Qiskit 2.6.3, Qiskit Aer 0.18.4, Amazon Braket SDK 1.128.2 e Amazon Braket Default Simulator 1.43.2. A execução em CPU foi local, sem credenciais ou submissão para serviços de nuvem.

Para reproduzir a instalação em um terminal com Python 3.12 e pip:

```sh
python3.12 -m venv .venv-quantum
. .venv-quantum/bin/activate
python -m pip install 'qiskit==2.6.3' 'qiskit-aer==0.18.4' \
  'amazon-braket-sdk==1.128.2' 'amazon-braket-default-simulator==1.43.2'
```

Os trechos abaixo podem ser copiados para arquivos temporários e executados com o Python do ambiente virtual. Em ambos os programas, primeiro é aplicado X ao qubit 0 e depois ao qubit 1, em circuitos independentes. Os dois qubits são medidos em cada circuito. Como o estado final é determinístico, as 128 amostras de cada circuito devem cair na mesma chave.

## Qiskit Aer

Execute este trecho com `python aer.py`.

```python
from qiskit import QuantumCircuit
from qiskit.circuit.exceptions import CircuitError
from qiskit_aer import AerSimulator

shots = 128
simulator = AerSimulator(method="statevector", device="CPU")

for qubit in (0, 1):
    circuit = QuantumCircuit(2, 2)
    circuit.x(qubit)
    circuit.measure([0, 1], [0, 1])
    job = simulator.run(circuit, shots=shots, seed_simulator=2026)
    result = job.result()
    counts = dict(result.get_counts())
    expected = {format(1 << qubit, "02b"): shots}
    assert result.success and counts == expected
    print(f"X({qubit}): {type(job).__name__} / {type(result).__name__} / {counts}")

try:
    QuantumCircuit(2).x(2)
except CircuitError as error:
    print(f"Entrada inválida: {type(error).__name__}: {error}")
else:
    raise AssertionError("O circuito aceitou um qubit fora do registrador.")
```

## Amazon Braket Local Simulator

Execute este trecho com `python braket_local.py`. As operações identidade incluem explicitamente os dois qubits no circuito.

```python
from braket.circuits import Circuit
from braket.devices import LocalSimulator

shots = 128
simulator = LocalSimulator(backend="default")

for qubit in (0, 1):
    circuit = Circuit().i(0).i(1).x(qubit).measure([0, 1])
    task = simulator.run(circuit, shots=shots)
    result = task.result()
    measured_qubits = list(result.measured_qubits)
    counts = dict(result.measurement_counts)
    expected = {"10" if qubit == 0 else "01": shots}
    assert measured_qubits == [0, 1] and counts == expected
    print(
        f"X({qubit}): {type(task).__name__} / {type(result).__name__} / "
        f"{counts} / qubits {measured_qubits}"
    )

try:
    Circuit().x(-1)
except ValueError as error:
    print(f"Entrada inválida: {type(error).__name__}: {error}")
else:
    raise AssertionError("O circuito aceitou um índice negativo de qubit.")
```

## Resultados observados

| Observação | Qiskit Aer | Amazon Braket |
|---|---|---|
| Configuração | `AerSimulator(method="statevector", device="CPU")` | `LocalSimulator(backend="default")` |
| Submissão e leitura | `AerJob`, depois `Result` por `result()` | `LocalQuantumTask`, depois `GateModelQuantumTaskResult` por `result()` |
| X aplicado ao qubit 0 | `{'01': 128}` | `{'10': 128}` |
| X aplicado ao qubit 1 | `{'10': 128}` | `{'01': 128}` |
| Associação da chave | Na medição de qubit para bit clássico com o mesmo índice, as chaves seguem `c1 c0`. | `measured_qubits` retornou `[0, 1]`, e as chaves seguiram `q0 q1`. |
| Construção com índice inválido | `CircuitError` ao selecionar o índice 2 de um circuito de dois qubits. | `ValueError` ao selecionar o índice −1. |

## Implicações para o q-orc

O contrato do backend deve fornecer uma forma consistente de acompanhar a execução e informar quais qubits foram medidos, em que ordem e com quantos shots. A camada de integração precisará usar esses dados ao transformar contagens para um formato comum. Erros na construção do circuito devem aparecer de modo distinguível de falhas ao submeter ou acompanhar a tarefa.

O experimento cobre apenas circuitos determinísticos de dois qubits, nessas versões e configurações. Ele confirma a ordem observada nessas interfaces e deixa em aberto outros formatos, medições parciais, ruído, desempenho e execução em QPUs. A aceitação acadêmica da técnica permanece pendente de confirmação do professor.
