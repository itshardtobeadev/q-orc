"""Exemplo de extensibilidade sem alterar o núcleo do Q-ORC.

Execute com o pacote instalado com ``.[http,simuladores]``. A estratégia
prefere um alias de dispositivo; o provedor acrescenta telemetria.
"""

import time
from secrets import token_urlsafe

from qorc.aplicacao import compor_orquestracao
from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.control.provedores import RegistroProvedores
from qorc.business.control.relatorios import ConfiguracaoRelatorios
from qorc.business.model.usuario import DadosCadastro
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM
from qorc.infra.formatos_relatorio import RelatorioHTML, RelatorioPDF
from qorc.infra.provedores.emulado import ProvedorEmulado


class ProvedorComTelemetria(ProvedorEmulado):
    """Extensão plugável que registra cada submissão sem mudar o motor."""

    def submeter(self, dispositivo, tarefa, chave):
        print(f"submeter {dispositivo.nome}: {tarefa.id} ({tarefa.shots} shots)")
        return super().submeter(dispositivo, tarefa, chave)


class PreferirDispositivo:
    """Prefere um dispositivo registrado e preserva a ordem do catálogo."""

    def __init__(self, preferido):
        self._preferido = preferido

    def escolher(self, tarefa, dispositivos):
        return next(
            (
                dispositivo
                for dispositivo in dispositivos
                if dispositivo.id == self._preferido
            ),
            dispositivos[0] if dispositivos else None,
        )


def criar_configuracao(url, token, preferido, observador):
    provedor = ProvedorComTelemetria(url, token)
    return ConfiguracaoExecucao(
        provedores=RegistroProvedores((provedor,)),
        estrategia=PreferirDispositivo(preferido),
        observadores=(observador,),
        intervalo=0.1,
        timeout=30,
    )


def executar_exemplo(url, token, preferido="braket-1"):
    """Roda uma composição local usando API do emulador em outro processo."""
    eventos = []

    def observar(evento):
        eventos.append(evento)
        print(f"evento {evento['tipo']} job={evento['job_id']}")

    login = "democliente"
    senha = token_urlsafe(24) + "Aa1!"
    fachada = compor_orquestracao(
        FabricaRepositoriosRAM(),
        criar_configuracao(url, token, preferido, observar),
        ConfiguracaoRelatorios({"html": RelatorioHTML(), "pdf": RelatorioPDF()}),
    )
    with fachada:
        fachada.inicializar_administrador(DadosCadastro(login, senha))
        sessao = fachada.abrir_sessao(login, senha)
        workflow = fachada.criar_workflow(
            sessao,
            DefinicaoWorkflow(
                "extensao externa",
                [
                    DefinicaoTarefa(
                        "ext-bell",
                        "OPENQASM 3.0; qubit[2] q; bit[2] c; h q[0]; cx q[0], q[1]; c[0] = measure q[0]; c[1] = measure q[1];",
                        64,
                    )
                ],
            ),
        )
        job = fachada.submeter_job(sessao, workflow.id, chave="exec-ext")
        limite = time.monotonic() + 60
        while time.monotonic() < limite:
            job = fachada.consultar_job(sessao, job.id)
            if job.estado.nome in ("CONCLUIDO", "FALHOU", "INTERROMPIDO"):
                break
            time.sleep(0.1)
        assert job.estado.nome == "CONCLUIDO", job
        assert any(evento["tipo"] == "backend_selecionado" for evento in eventos)
        assert any(e["tipo"] == "tarefa_concluida" for e in eventos)
        resultado = job.resultados[0]
        assert resultado.backend == f"emulado/{preferido}"
        assert set(dict(resultado.contagens)) == {"00", "11"}
        assert sum(dict(resultado.contagens).values()) == 64
        return job
