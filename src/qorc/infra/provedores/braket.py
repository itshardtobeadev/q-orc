"""Adapter para dispositivos físicos Amazon Braket (SDK oficial)."""

from __future__ import annotations

import base64
import json

from qorc.business.control.provedores import (
    Dispositivo,
    ErroProvedor,
    EstadoExecucao,
    ExecucaoRecusada,
    ExecucaoRemota,
    FalhaComunicacao,
    TipoDispositivo,
)
from qorc.infra.simuladores import ProgramaOpenQASMIncompativel, _analisar


def _shots_range(valor):
    if isinstance(valor, dict):
        minimo, maximo = valor.get("min"), valor.get("max")
    elif isinstance(valor, (list, tuple)) and len(valor) == 2:
        minimo, maximo = valor
    else:
        minimo, maximo = getattr(valor, "min", None), getattr(valor, "max", None)
    if (
        type(minimo) is not int
        or type(maximo) is not int
        or minimo < 1
        or maximo < minimo
    ):
        raise ValueError("shotsRange Braket inválido")
    return minimo, maximo


def _qasm_operations(properties):
    from braket.device_schema import DeviceActionType

    actions = properties.action
    action = actions.get(DeviceActionType.OPENQASM)
    if action is None:
        action = actions.get(DeviceActionType.OPENQASM.value)
    if action is None:
        return set()
    if isinstance(action, dict):
        operations = action.get("supportedOperations", ())
    else:
        operations = getattr(action, "supportedOperations", ())
        if not operations:
            operations = getattr(action, "__dict__", {}).get("supportedOperations", ())
    normalized = {str(operation).lower() for operation in operations}
    if "cx" in normalized:
        normalized.add("cnot")
    if "cnot" in normalized:
        normalized.add("cx")
    return normalized


def _id_task(arn, n, medidas):
    payload = json.dumps([arn, n, medidas], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _ler_id(value):
    try:
        raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        arn, n, medidas = json.loads(raw)
        if (
            not isinstance(arn, str)
            or not arn.startswith("arn:")
            or type(n) is not int
            or n < 1
            or not isinstance(medidas, list)
        ):
            raise ValueError
        if any(
            type(q) is not int or type(b) is not int or not 0 <= q < n or not 0 <= b < n
            for q, b in medidas
        ):
            raise ValueError
        if sorted(q for q, _ in medidas) != list(range(n)) or sorted(
            b for _, b in medidas
        ) != list(range(n)):
            raise ValueError
        return arn, n, medidas
    except Exception as erro:
        raise ErroProvedor("identificador de execução Braket inválido") from erro


class ProvedorBraket:
    idempotente = False

    def __init__(
        self,
        dispositivos: dict[str, str],
        *,
        session=None,
        aws_device_factory=None,
        aws_task_factory=None,
        id="braket",
        permitir_execucao=False,
    ):
        self.id = id
        self.dispositivos = dict(dispositivos)
        if any("/" in alias or not alias for alias in self.dispositivos):
            raise ValueError("aliases Braket devem ser não vazios e sem barra")
        self.session = session
        self.aws_device_factory = aws_device_factory
        self.aws_task_factory = aws_task_factory
        self.permitir_execucao = permitir_execucao

    def _device(self, arn):
        from braket.aws import AwsDevice

        factory = self.aws_device_factory or AwsDevice
        return factory(arn, aws_session=self.session)

    def _task(self, arn):
        from braket.aws import AwsQuantumTask

        factory = self.aws_task_factory or AwsQuantumTask
        return factory(arn, aws_session=self.session)

    def listar_dispositivos(self):
        try:
            resultado = []
            for alias, arn in self.dispositivos.items():
                device = self._device(arn)
                if str(device.type).upper().split(".")[-1] != "QPU":
                    continue
                props = device.properties
                n = int(props.paradigm.qubitCount)
                shots_min, shots_max = _shots_range(props.service.shotsRange)
                supported = _qasm_operations(props)
                portas = tuple(gate for gate in ("x", "h", "cx") if gate in supported)
                availability = device.is_available
                disponivel = availability() if callable(availability) else availability
                try:
                    from braket.aws.aws_device import QueueType

                    queue = device.queue_depth().quantum_tasks[QueueType.NORMAL]
                    pendentes = int(str(queue).lstrip(">"))
                except (AttributeError, KeyError, TypeError, ValueError):
                    pendentes = 0
                resultado.append(
                    Dispositivo(
                        id=alias,
                        provedor_id=self.id,
                        tipo=TipoDispositivo.FISICO,
                        qubits=n,
                        max_shots=shots_max,
                        min_shots=shots_min,
                        disponivel=bool(disponivel),
                        pendentes=pendentes,
                        portas=portas,
                    )
                )
            return tuple(resultado)
        except ErroProvedor:
            raise
        except Exception as erro:
            raise FalhaComunicacao("falha ao listar dispositivos Braket") from erro

    def compativel(self, dispositivo, tarefa):
        try:
            n, gates, _ = _analisar(tarefa)
        except (ProgramaOpenQASMIncompativel, RuntimeError):
            return False
        return (
            dispositivo.provedor_id == self.id
            and dispositivo.id in self.dispositivos
            and dispositivo.tipo == TipoDispositivo.FISICO
            and dispositivo.disponivel
            and n <= dispositivo.qubits
            and dispositivo.min_shots <= tarefa.shots <= dispositivo.max_shots
            and all(gate in dispositivo.portas for gate, _ in gates)
        )

    def submeter(self, dispositivo, tarefa, chave: str) -> str:
        if self.permitir_execucao is not True:
            raise ExecucaoRecusada(
                "execução Braket física exige permitir_execucao=True"
            )
        if not self.compativel(dispositivo, tarefa):
            raise ExecucaoRecusada("tarefa incompatível com dispositivo Braket")
        n, gates, medidas = _analisar(tarefa)
        from braket.circuits import Circuit

        circuito = Circuit()
        for gate, indices in gates:
            if gate == "cx":
                circuito.cnot(*indices)
            else:
                getattr(circuito, gate)(*indices)
        circuito.measure([q for q, _ in sorted(medidas)])
        try:
            device = self._device(self.dispositivos[dispositivo.id])
            if str(device.type).upper().split(".")[-1] != "QPU":
                raise ExecucaoRecusada("dispositivo Braket configurado não é QPU")
            minimo, maximo = _shots_range(device.properties.service.shotsRange)
            if (
                not minimo <= tarefa.shots <= maximo
                or n > device.properties.paradigm.qubitCount
            ):
                raise ExecucaoRecusada(
                    "capacidade atual do dispositivo Braket incompatível"
                )
            task = device.run(circuito, shots=tarefa.shots)
            return _id_task(str(task.id), n, medidas)
        except ExecucaoRecusada:
            raise
        except Exception as erro:
            raise FalhaComunicacao("resultado da submissão Braket é incerto") from erro

    def consultar(self, execucao_id: str) -> ExecucaoRemota:
        arn, n, medidas = _ler_id(execucao_id)
        try:
            task = self._task(arn)
            status = str(task.state()).upper()
            if status in {"CREATED", "QUEUED", "RUNNING"}:
                state = (
                    EstadoExecucao.PENDENTE
                    if status != "RUNNING"
                    else EstadoExecucao.EM_EXECUCAO
                )
                return ExecucaoRemota(state)
            if status in {"CANCELED", "CANCELLED"}:
                return ExecucaoRemota(EstadoExecucao.INTERROMPIDA)
            if status in {"FAILED"}:
                return ExecucaoRemota(EstadoExecucao.FALHOU)
            if status != "COMPLETED":
                raise FalhaComunicacao("estado Braket desconhecido")
            result = task.result()
            observed = list(result.measured_qubits)
            if len(observed) != len(medidas):
                raise ErroProvedor("metadados de medição Braket incompatíveis")
            counts = {}
            for raw, count in result.measurement_counts.items():
                bits = ["0"] * n
                for pos, q in enumerate(observed):
                    target = next((b for qubit, b in medidas if qubit == q), None)
                    if target is None:
                        raise ErroProvedor("mapeamento de medição Braket incompatível")
                    bits[n - 1 - target] = raw[pos]
                key = "".join(bits)
                counts[key] = counts.get(key, 0) + int(count)
            return ExecucaoRemota(
                EstadoExecucao.CONCLUIDA, tuple(sorted(counts.items()))
            )
        except ErroProvedor:
            raise
        except Exception as erro:
            raise FalhaComunicacao("falha ao consultar execução Braket") from erro
