"""Compilação do subconjunto OpenQASM validado pelo analisador local."""

from qorc.infra.simuladores import _analisar


def circuito_qiskit(tarefa):
    from qiskit import QuantumCircuit

    n, gates, medidas = _analisar(tarefa)
    circuito = QuantumCircuit(n, n)
    for gate, indices in gates:
        getattr(circuito, gate)(*indices)
    for qubit, bit in medidas:
        circuito.measure(qubit, bit)
    return n, medidas, circuito
