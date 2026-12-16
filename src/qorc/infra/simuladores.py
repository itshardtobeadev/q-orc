"""Adapters locais Aer e Braket para o subconjunto seguro de OpenQASM 3.

Aceita um registro qubit e um registro bit do mesmo tamanho (até 16 qubits),
gates x/h/cx e medições terminais individuais ou pareadas por registro. Includes
são aceitos somente para stdgates.inc; o limite local é 100000 shots.
"""

from __future__ import annotations

from dataclasses import dataclass

from qorc.business.control.execucao import SubmissaoTarefa
from qorc.business.model.workflow import DefinicaoTarefa


class ProgramaOpenQASMIncompativel(ValueError):
    """O programa não pertence ao subconjunto suportado pelos simuladores."""


@dataclass(frozen=True, slots=True)
class CapacidadesSimulador:
    max_qubits: int
    max_shots: int
    portas: tuple[str, ...]


_CAPACIDADES = CapacidadesSimulador(16, 100_000, ("x", "h", "cx"))


def _indice_literal(ref):
    import openqasm3.ast as ast

    if len(ref.indices) != 1 or len(ref.indices[0]) != 1:
        raise ProgramaOpenQASMIncompativel("índice OpenQASM inválido")
    valor = ref.indices[0][0]
    if not isinstance(valor, ast.IntegerLiteral):
        raise ProgramaOpenQASMIncompativel("índice deve ser inteiro literal")
    return valor.value


def _analisar(tarefa: DefinicaoTarefa):
    if tarefa.shots > _CAPACIDADES.max_shots:
        raise ProgramaOpenQASMIncompativel("limite local de shots excedido")
    try:
        import openqasm3.ast as ast
        from openqasm3 import parser
    except ImportError as erro:
        raise RuntimeError("instale openqasm3 para executar programas") from erro
    try:
        programa = _parsear_sem_saida(parser, tarefa.programa_openqasm)
    except Exception:
        raise ProgramaOpenQASMIncompativel("sintaxe OpenQASM inválida") from None
    if programa.version != "3.0":
        raise ProgramaOpenQASMIncompativel("somente OpenQASM 3.0 é suportado")

    qubits = bits = None
    gates: list[tuple[str, tuple[int, ...]]] = []
    medidas: list[tuple[int, int]] = []
    medicao_iniciada = False
    for instrucao in programa.statements:
        if isinstance(instrucao, ast.Include):
            if instrucao.filename != "stdgates.inc":
                raise ProgramaOpenQASMIncompativel("include não permitido")
        elif isinstance(instrucao, ast.QubitDeclaration):
            if (
                qubits is not None
                or not isinstance(instrucao.size, ast.IntegerLiteral)
                or not 1 <= instrucao.size.value <= _CAPACIDADES.max_qubits
            ):
                raise ProgramaOpenQASMIncompativel("declare um único registro qubit")
            qubits = (instrucao.qubit.name, instrucao.size.value)
        elif isinstance(instrucao, ast.ClassicalDeclaration):
            if bits is not None or not isinstance(instrucao.type, ast.BitType):
                raise ProgramaOpenQASMIncompativel("declare um único registro bit")
            if instrucao.init_expression is not None:
                raise ProgramaOpenQASMIncompativel(
                    "inicialização clássica não é permitida"
                )
            if not isinstance(instrucao.type.size, ast.IntegerLiteral):
                raise ProgramaOpenQASMIncompativel("tamanho bit inválido")
            if not 1 <= instrucao.type.size.value <= _CAPACIDADES.max_qubits:
                raise ProgramaOpenQASMIncompativel("limite local de qubits excedido")
            bits = (instrucao.identifier.name, instrucao.type.size.value)
        elif isinstance(instrucao, ast.QuantumGate):
            if medicao_iniciada:
                raise ProgramaOpenQASMIncompativel(
                    "gates após medição não são permitidos"
                )
            if instrucao.duration is not None:
                raise ProgramaOpenQASMIncompativel("duração de gate não é suportada")
            gate = instrucao.name.name
            esperados = {gate: 1 for gate in _CAPACIDADES.portas[:2]}
            esperados["cx"] = 2
            if gate not in esperados or instrucao.arguments or instrucao.modifiers:
                raise ProgramaOpenQASMIncompativel("gate não suportado")
            if len(instrucao.qubits) != esperados[gate]:
                raise ProgramaOpenQASMIncompativel("operandos de gate inválidos")
            indices = tuple(_indice_qubit(item, qubits) for item in instrucao.qubits)
            if gate == "cx" and indices[0] == indices[1]:
                raise ProgramaOpenQASMIncompativel("cx exige qubits distintos")
            gates.append((gate, indices))
        elif isinstance(instrucao, ast.QuantumMeasurementStatement):
            medicao_iniciada = True
            q_ref, c_ref = instrucao.measure.qubit, instrucao.target
            if isinstance(q_ref, ast.Identifier) and isinstance(c_ref, ast.Identifier):
                if (
                    qubits is None
                    or bits is None
                    or q_ref.name != qubits[0]
                    or c_ref.name != bits[0]
                    or qubits[1] != bits[1]
                ):
                    raise ProgramaOpenQASMIncompativel(
                        "medições de registro exigem registros correspondentes"
                    )
                pares = list(zip(range(qubits[1]), range(bits[1])))
            elif isinstance(q_ref, ast.IndexedIdentifier) and isinstance(
                c_ref, ast.IndexedIdentifier
            ):
                pares = [(_indice_qubit(q_ref, qubits), _indice_bit(c_ref, bits))]
            else:
                raise ProgramaOpenQASMIncompativel(
                    "mistura de medição por índice e registro não permitida"
                )
            for q, c in pares:
                if q in (m[0] for m in medidas) or c in (m[1] for m in medidas):
                    raise ProgramaOpenQASMIncompativel(
                        "medições devem mapear cada índice uma vez"
                    )
                medidas.append((q, c))
        else:
            raise ProgramaOpenQASMIncompativel("instrução OpenQASM não suportada")

    if (
        qubits is None
        or bits is None
        or qubits[1] != bits[1]
        or not 1 <= qubits[1] <= _CAPACIDADES.max_qubits
    ):
        raise ProgramaOpenQASMIncompativel(
            "registros qubit e bit devem ter mesmo tamanho"
        )
    if qubits[0] == bits[0]:
        raise ProgramaOpenQASMIncompativel("os registros devem ter nomes distintos")
    n = qubits[1]
    if sorted(q for q, _ in medidas) != list(range(n)) or sorted(
        c for _, c in medidas
    ) != list(range(n)):
        raise ProgramaOpenQASMIncompativel("meça todos os qubits no registro bit")
    return n, gates, medidas


def _parsear_sem_saida(parser, source):
    """Usa o parser oficial, removendo listeners ANTLR que escrevem em stderr."""
    version = parser.parse_version(source)
    version = version or parser.MIN_SUPPORTED_VERSION
    if not parser.MIN_SUPPORTED_VERSION <= version <= parser.MAX_SUPPORTED_VERSION:
        raise ValueError("versão OpenQASM não suportada")
    lexer = parser.qasm3Lexer(parser.InputStream(source))
    stream = parser.CommonTokenStream(lexer)
    grammar = parser.qasm3Parser(stream)
    listener = parser._RaiseOnErrorListener()
    lexer.removeErrorListeners()
    lexer.addErrorListener(listener)
    grammar.removeErrorListeners()
    grammar.addErrorListener(listener)
    grammar._errHandler = parser.BailErrorStrategy()
    return parser.QASMNodeVisitor().visitProgram(grammar.program())


def _indice_qubit(ref, registro):
    import openqasm3.ast as ast

    if (
        registro is None
        or not isinstance(ref, ast.IndexedIdentifier)
        or ref.name.name != registro[0]
    ):
        raise ProgramaOpenQASMIncompativel("referência a qubit fora do registro")
    index = _indice_literal(ref)
    if not 0 <= index < registro[1]:
        raise ProgramaOpenQASMIncompativel("índice qubit fora do registro")
    return index


def _indice_bit(ref, registro):
    import openqasm3.ast as ast

    if (
        registro is None
        or not isinstance(ref, ast.IndexedIdentifier)
        or ref.name.name != registro[0]
    ):
        raise ProgramaOpenQASMIncompativel("referência a bit fora do registro")
    index = _indice_literal(ref)
    if not 0 <= index < registro[1]:
        raise ProgramaOpenQASMIncompativel("índice bit fora do registro")
    return index


class BackendAer:
    nome = "aer"
    capacidades = _CAPACIDADES

    def compativel(self, tarefa: DefinicaoTarefa) -> bool:
        try:
            _analisar(tarefa)
            return True
        except (ProgramaOpenQASMIncompativel, RuntimeError):
            return False

    def submeter(self, tarefa: DefinicaoTarefa) -> SubmissaoTarefa:
        n, gates, medidas = _analisar(tarefa)
        try:
            from qiskit import QuantumCircuit
            from qiskit_aer import AerSimulator
        except ImportError as erro:
            raise RuntimeError("instale qiskit-aer para usar BackendAer") from erro
        circuit = QuantumCircuit(n, n)
        for gate, indices in gates:
            getattr(circuit, gate)(*indices)
        for qubit, bit in medidas:
            circuit.measure(qubit, bit)
        try:
            job = AerSimulator(method="statevector", device="CPU").run(
                circuit, shots=tarefa.shots
            )
        except Exception:
            raise RuntimeError("falha ao submeter circuito ao Aer") from None

        def coletar():
            try:
                result = job.result()
                if not result.success:
                    raise RuntimeError("simulação Aer falhou")
                return tuple(
                    sorted(
                        (key.replace(" ", ""), int(value))
                        for key, value in result.get_counts().items()
                    )
                )
            except Exception:
                raise RuntimeError("falha ao coletar resultado Aer") from None

        return SubmissaoTarefa(str(job.job_id()), coletar)


class BackendBraket:
    nome = "braket"
    capacidades = _CAPACIDADES

    def compativel(self, tarefa: DefinicaoTarefa) -> bool:
        try:
            _analisar(tarefa)
            return True
        except (ProgramaOpenQASMIncompativel, RuntimeError):
            return False

    def submeter(self, tarefa: DefinicaoTarefa) -> SubmissaoTarefa:
        n, gates, medidas = _analisar(tarefa)
        try:
            from braket.circuits import Circuit
            from braket.devices import LocalSimulator
        except ImportError as erro:
            raise RuntimeError(
                "instale amazon-braket-sdk para usar BackendBraket"
            ) from erro
        circuit = Circuit()
        for gate, indices in gates:
            getattr(circuit, "cnot" if gate == "cx" else gate)(*indices)
        # O Braket emite strings na ordem dos qubits medidos; normalizar para MSB->LSB.
        circuit.measure([q for q, _ in sorted(medidas)])
        try:
            task = LocalSimulator(backend="default").run(circuit, shots=tarefa.shots)
        except Exception:
            raise RuntimeError("falha ao submeter circuito ao Braket") from None

        def coletar():
            try:
                resultado = task.result()
                raw = resultado.measurement_counts
                qubits_observados = list(resultado.measured_qubits)
                qubits_esperados = sorted(q for q, _ in medidas)
                if qubits_observados != qubits_esperados:
                    raise RuntimeError("ordem de qubits medida inesperada")
                qubit_para_bit = dict(medidas)
                counts_agregadas: dict[str, int] = {}
                for key, quantidade in raw.items():
                    bits = ["0"] * n
                    for posição, qubit in enumerate(qubits_observados):
                        bits[n - 1 - qubit_para_bit[qubit]] = key[posição]
                    normalizada = "".join(bits)
                    counts_agregadas[normalizada] = counts_agregadas.get(
                        normalizada, 0
                    ) + int(quantidade)
                return tuple(sorted(counts_agregadas.items()))
            except Exception:
                raise RuntimeError("falha ao coletar resultado Braket") from None

        return SubmissaoTarefa(str(task.id), coletar)
