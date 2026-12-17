"""Adapter oficial IBM Quantum Runtime usando SamplerV2."""

from __future__ import annotations

from qorc.business.control.provedores import (
    Dispositivo,
    ErroProvedor,
    EstadoExecucao,
    ExecucaoRecusada,
    ExecucaoRemota,
    FalhaComunicacao,
    TipoDispositivo,
)
from qorc.infra.provedores._compilacao import circuito_qiskit
from qorc.infra.simuladores import ProgramaOpenQASMIncompativel, _analisar


class ProvedorIBM:
    idempotente = False

    def __init__(
        self,
        service=None,
        *,
        instanciar_service=None,
        sampler_factory=None,
        compilador=None,
        id="ibm",
        permitir_execucao=False,
    ):
        self.id = id
        self.service = service
        self.instanciar_service = instanciar_service
        self.sampler_factory = sampler_factory
        self.compilador = compilador
        self.permitir_execucao = permitir_execucao

    def _service(self):
        if self.service is None:
            try:
                if self.instanciar_service:
                    self.service = self.instanciar_service()
                else:
                    from qiskit_ibm_runtime import QiskitRuntimeService

                    self.service = QiskitRuntimeService()
            except Exception as erro:
                raise FalhaComunicacao(
                    "não foi possível conectar à IBM Quantum"
                ) from erro
        return self.service

    def listar_dispositivos(self):
        try:
            backends = self._service().backends()
            dispositivos = []
            for b in backends:
                configuration = b.configuration()
                if getattr(configuration, "simulator", None) is not False:
                    continue
                status = b.status()
                dispositivos.append(
                    Dispositivo(
                        id=str(b.name),
                        provedor_id=self.id,
                        tipo=TipoDispositivo.FISICO,
                        qubits=int(b.num_qubits),
                        max_shots=int(getattr(configuration, "max_shots", 100000)),
                        disponivel=bool(getattr(status, "operational", True)),
                        pendentes=int(getattr(status, "pending_jobs", 0)),
                        portas=("x", "h", "cx"),
                    )
                )
            return tuple(dispositivos)
        except ErroProvedor:
            raise
        except Exception as erro:
            raise FalhaComunicacao("falha ao listar dispositivos IBM") from erro

    def compativel(self, dispositivo, tarefa):
        try:
            n, _, _ = _analisar(tarefa)
            return (
                dispositivo.provedor_id == self.id
                and dispositivo.disponivel
                and n <= dispositivo.qubits
                and tarefa.shots <= dispositivo.max_shots
                and set(("x", "h", "cx")).issubset(dispositivo.portas)
            )
        except (ProgramaOpenQASMIncompativel, RuntimeError):
            return False

    def submeter(self, dispositivo, tarefa, chave: str) -> str:
        if self.permitir_execucao is not True:
            raise ExecucaoRecusada("execução IBM física exige permitir_execucao=True")
        if not self.compativel(dispositivo, tarefa):
            raise ExecucaoRecusada("tarefa incompatível com dispositivo IBM")
        _, _, circuit = circuito_qiskit(tarefa)
        try:
            backend = self._service().backend(dispositivo.id)
            if getattr(backend.configuration(), "simulator", None) is not False:
                raise ExecucaoRecusada("backend IBM não é físico")
        except ExecucaoRecusada:
            raise
        except Exception as erro:
            raise FalhaComunicacao("falha ao buscar backend IBM") from erro
        try:
            if self.compilador:
                circuit = self.compilador(circuit, backend)
            else:
                from qiskit.transpiler.preset_passmanagers import (
                    generate_preset_pass_manager,
                )

                circuit = generate_preset_pass_manager(
                    backend=backend, optimization_level=1
                ).run(circuit)
        except Exception as erro:
            raise ExecucaoRecusada(
                "circuito não pôde ser compilado para o backend IBM"
            ) from erro
        try:
            if self.sampler_factory:
                sampler = self.sampler_factory(mode=backend)
            else:
                from qiskit_ibm_runtime import SamplerV2

                sampler = SamplerV2(mode=backend)
            job = sampler.run([circuit], shots=tarefa.shots)
            return str(job.job_id())
        except Exception as erro:
            # Não repetir: após timeout a submissão pode ter sido aceita pelo serviço.
            raise FalhaComunicacao("resultado da submissão IBM é incerto") from erro

    def consultar(self, execucao_id: str) -> ExecucaoRemota:
        try:
            job = self._service().job(execucao_id)
            status = str(job.status()).upper().split(".")[-1]
            if status in {"INITIALIZING", "QUEUED", "VALIDATING"}:
                return ExecucaoRemota(EstadoExecucao.PENDENTE)
            if status in {"RUNNING", "CANCELLING"}:
                return ExecucaoRemota(EstadoExecucao.EM_EXECUCAO)
            if status in {"DONE", "COMPLETED"}:
                result = job.result()
                pub = result[0]
                counts = pub.data.c.get_counts()
                return ExecucaoRemota(
                    EstadoExecucao.CONCLUIDA,
                    tuple(
                        sorted((k.replace(" ", ""), int(v)) for k, v in counts.items())
                    ),
                )
            if status in {"CANCELLED", "CANCELED"}:
                return ExecucaoRemota(EstadoExecucao.INTERROMPIDA)
            if status in {"ERROR", "FAILED"}:
                return ExecucaoRemota(EstadoExecucao.FALHOU)
            raise FalhaComunicacao("estado IBM desconhecido")
        except ErroProvedor:
            raise
        except Exception as erro:
            raise FalhaComunicacao("falha ao consultar execução IBM") from erro
