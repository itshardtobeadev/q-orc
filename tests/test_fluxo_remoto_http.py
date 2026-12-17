"""Orquestrador e provedor com HTTP real e bancos independentes."""

from contextlib import contextmanager
from secrets import token_urlsafe
from socket import socket
from threading import Thread
from time import monotonic, sleep

import httpx
import pytest
import uvicorn

from qorc.aplicacao import compor_orquestracao
from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.control.provedores import FalhaComunicacao, RegistroProvedores
from qorc.business.control.relatorios import ConfiguracaoRelatorios
from qorc.business.model.usuario import DadosCadastro
from qorc.cliente import ClienteQorc
from qorc.infra.fabrica_repositorios import FabricaRepositoriosSQLite
from qorc.infra.provedores.emulado import ProvedorEmulado
from qorc.ui.http import criar_app as criar_api
from qorc_emulador.cliente import ClienteEmulador
from qorc_emulador.servico import criar_app as criar_emulador

CABECALHO = 'OPENQASM 3.0; include "stdgates.inc"; qubit[2] q; bit[2] c; '
MEDIR = "c[0] = measure q[0]; c[1] = measure q[1];"
FROTA = [
    {
        "id": "aer",
        "simulador": "aer",
        "qubits": 4,
        "max_shots": 256,
        "disponivel": True,
    },
    {
        "id": "braket",
        "simulador": "braket",
        "qubits": 4,
        "max_shots": 256,
        "disponivel": True,
    },
]


@contextmanager
def servir(aplicacao):
    with socket() as servidor:
        servidor.bind(("127.0.0.1", 0))
        servidor.listen()
        porta = servidor.getsockname()[1]
        config = uvicorn.Config(aplicacao, log_level="error", lifespan="on")
        api = uvicorn.Server(config)
        thread = Thread(target=api.run, kwargs={"sockets": [servidor]}, daemon=True)
        thread.start()
        try:
            aguardar(lambda: api.started, timeout=10)
            yield f"http://127.0.0.1:{porta}"
        finally:
            api.should_exit = True
            thread.join(timeout=20)
            assert not thread.is_alive()


def aguardar(operacao, timeout=25):
    limite = monotonic() + timeout
    while monotonic() < limite:
        if resultado := operacao():
            return resultado
        sleep(0.04)
    raise AssertionError("condição não atingida no prazo")


class EscolherPelaTarefa:
    def escolher(self, tarefa, dispositivos):
        preferencia = "aer" if tarefa.id == "x" else "braket"
        return next(
            dispositivo for dispositivo in dispositivos if dispositivo.id == preferencia
        )


class PerderResposta(ProvedorEmulado):
    """Perde a primeira resposta de submissão e pausa a observação do Bell."""

    def __init__(self, url, token):
        super().__init__(url, token)
        self.envios = []
        self.bloqueada = None

    def submeter(self, dispositivo, tarefa, chave):
        execucao = super().submeter(dispositivo, tarefa, chave)
        self.envios.append((dispositivo.id, chave, execucao))
        if len(self.envios) == 1:
            raise FalhaComunicacao("resposta de teste perdida após aceitação")
        if dispositivo.id == "braket":
            self.bloqueada = execucao
        return execucao

    def consultar(self, execucao_id):
        if self.bloqueada == execucao_id:
            raise FalhaComunicacao("consulta de teste temporariamente indisponível")
        return super().consultar(execucao_id)


def compor(banco, chave, provedor, observador):
    configuracao = ConfiguracaoExecucao(
        provedores=RegistroProvedores((provedor,)),
        estrategia=EscolherPelaTarefa(),
        observadores=(observador,),
        intervalo=0.07,
        timeout=60,
    )
    return compor_orquestracao(
        FabricaRepositoriosSQLite(banco, chave),
        configuracao,
        ConfiguracaoRelatorios({}),
    )


def test_workflow_por_http_reaproveita_id_remoto_depois_de_reiniciar(tmp_path):
    token, chave = token_urlsafe(32), token_urlsafe(32)
    senha = token_urlsafe(20) + "Aa1!"
    banco = tmp_path / "qorc.sqlite3"
    eventos = []
    with servir(criar_emulador(FROTA, token, tmp_path / "emulador.sqlite3", 2)) as url:
        falha = PerderResposta(url, token)
        fachada = compor(banco, chave, falha, eventos.append)
        cadastro = DadosCadastro("admin", senha)
        with servir(criar_api(fachada, cadastro_inicial=cadastro)) as endereco:
            with ClienteQorc(endereco) as api:
                api.abrir_sessao("admin", senha)
                dispositivos = api.listar_dispositivos()
                assert {d["nome"] for d in dispositivos} == {
                    "emulado/aer",
                    "emulado/braket",
                }
                api.cadastrar_usuario("visitante", senha)
                workflow = api.criar_workflow(
                    {
                        "nome": "Circuitos em dois dispositivos",
                        "tarefas": [
                            {
                                "id": "x",
                                "programa_openqasm": CABECALHO + "x q[0]; " + MEDIR,
                                "shots": 16,
                            },
                            {
                                "id": "bell",
                                "programa_openqasm": CABECALHO
                                + "h q[0]; cx q[0], q[1]; "
                                + MEDIR,
                                "shots": 128,
                                "dependencias": ["x"],
                            },
                        ],
                    }
                )
                job = api.submeter_job(workflow["id"], chave="repetir-mesma-requisicao")
                assert job["estado"] == "PENDENTE"
                assert (
                    api.submeter_job(workflow["id"], chave="repetir-mesma-requisicao")[
                        "id"
                    ]
                    == job["id"]
                )

                def identificar_bell():
                    atual = api.consultar_job(job["id"])
                    ativa = atual["tarefa_ativa"]
                    if ativa and ativa["tarefa_id"] == "bell":
                        return ativa["execucao_id"]
                    return None

                execucao_bell = aguardar(identificar_bell)
                assert falha.envios[0] == falha.envios[1]
                assert len(falha.envios) == 3
                assert (
                    api.consultar_job(job["id"])["resultados"][0]["backend"]
                    == "emulado/aer"
                )

        sdk = ClienteEmulador(url, token)
        assert sdk.aguardar(execucao_bell)["estado"] == "CONCLUIDA"
        fachada = compor(banco, chave, ProvedorEmulado(url, token), eventos.append)
        with servir(criar_api(fachada)) as endereco:
            with ClienteQorc(endereco) as api:
                api.abrir_sessao("admin", senha)
                final = api.aguardar_job(job["id"], timeout=15, intervalo=0.07)
                assert final["estado"] == "CONCLUIDO"
                assert final["workflow_versao"] == 1
                x, bell = final["resultados"]
                assert dict(x["contagens"]) == {"01": 16}
                assert bell["execucao_id"] == execucao_bell
                assert bell["backend"] == "emulado/braket"
                assert set(dict(bell["contagens"])) == {"00", "11"}
                assert sum(dict(bell["contagens"]).values()) == 128
                api.abrir_sessao("visitante", senha)
                with pytest.raises(httpx.HTTPStatusError) as erro:
                    api.consultar_job(job["id"])
                assert erro.value.response.status_code == 404
    assert [evento["tipo"] for evento in eventos].count("tarefa_submetida") == 2
