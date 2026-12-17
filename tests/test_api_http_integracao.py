import socket
import time
from contextlib import contextmanager
from datetime import date, timedelta
from threading import Thread

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from qorc.aplicacao import compor_orquestracao
from qorc.business.control.execucao import ConfiguracaoExecucao
from qorc.business.control.provedores import RegistroProvedores
from qorc.business.control.relatorios import ConfiguracaoRelatorios
from qorc.business.model.usuario import DadosCadastro
from qorc.cliente import ClienteQorc
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM
from qorc.infra.formatos_relatorio import RelatorioHTML, RelatorioPDF
from qorc.ui.http import criar_app


@contextmanager
def servidor_http(fachada):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host, porta = sock.getsockname()
    servidor = uvicorn.Server(
        uvicorn.Config(criar_app(fachada), host=host, port=porta, log_level="critical")
    )
    thread = Thread(target=servidor.run, daemon=True)
    thread.start()
    url = f"http://{host}:{porta}"
    try:
        limite = time.monotonic() + 5
        while time.monotonic() < limite:
            try:
                if httpx.get(url + "/v1/health", timeout=0.2).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.02)
        else:
            raise RuntimeError("servidor HTTP não iniciou")
        yield url
    finally:
        servidor.should_exit = True
        thread.join(timeout=5)


def test_autentica_isola_crud_e_restaura_workflow():
    fachada = compor_orquestracao(
        FabricaRepositoriosRAM(), ConfiguracaoExecucao(), ConfiguracaoRelatorios({})
    )
    with fachada:
        fachada.inicializar_administrador(
            __import__(
                "qorc.business.model.usuario", fromlist=["DadosCadastro"]
            ).DadosCadastro("admin", "AdminPass1!")
        )
    with TestClient(criar_app(fachada)) as http:
        admin = http.post(
            "/v1/sessoes", json={"login": "admin", "senha": "AdminPass1!"}
        ).json()["token"]
        headers = {"Authorization": f"Bearer {admin}"}
        assert (
            http.post(
                "/v1/usuarios",
                headers=headers,
                json={"login": "ana", "senha": "SenhaBoa1!"},
            ).status_code
            == 201
        )
        ana = http.post(
            "/v1/sessoes", json={"login": "ana", "senha": "SenhaBoa1!"}
        ).json()["token"]
        h_ana = {"Authorization": f"Bearer {ana}"}
        payload = {
            "nome": "base",
            "tarefas": [
                {"id": "t1", "programa_openqasm": "OPENQASM 3.0;", "shots": 10}
            ],
        }
        criado = http.post("/v1/workflows", headers=h_ana, json=payload)
        assert criado.status_code == 201
        wid = criado.json()["id"]
        assert http.get(f"/v1/workflows/{wid}", headers=headers).status_code == 404
        atualizado = http.put(
            f"/v1/workflows/{wid}",
            headers=h_ana,
            json={**payload, "nome": "novo", "versao_esperada": 1},
        )
        assert atualizado.status_code == 200
        restaurado = http.post(
            f"/v1/workflows/{wid}/desfazer", headers=h_ana, json={"versao_esperada": 2}
        )
        assert (
            restaurado.status_code == 200
            and restaurado.json()["definicao"]["nome"] == "base"
        )


def fachada_de_teste(provedores=None):
    fachada = compor_orquestracao(
        FabricaRepositoriosRAM(),
        ConfiguracaoExecucao(provedores=provedores),
        ConfiguracaoRelatorios({"html": RelatorioHTML(), "pdf": RelatorioPDF()}),
    )
    with fachada:
        fachada.inicializar_administrador(DadosCadastro("admin", "AdminPass1!"))
    return fachada


def test_sdk_http_logout_revoga_token_e_retorna_relatorios_binarios():
    with servidor_http(fachada_de_teste()) as url, ClienteQorc(url) as cliente:
        cliente.abrir_sessao("admin", "AdminPass1!")
        ontem = (date.today() - timedelta(days=1)).isoformat()
        amanha = (date.today() + timedelta(days=1)).isoformat()
        html = cliente.gerar_relatorio(ontem, amanha, "html")
        pdf = cliente.gerar_relatorio(ontem, amanha, "pdf")
        assert html.startswith(b"<!DOCTYPE html>")
        assert pdf.startswith(b"%PDF-")
        assert cliente.encerrar_sessao() is None
        with pytest.raises(httpx.HTTPStatusError) as erro:
            cliente.listar_usuarios()
        assert erro.value.response.status_code == 401


def test_sdk_exclui_workflow_com_versao_e_rejeita_conflito_idempotente():
    with (
        servidor_http(fachada_de_teste(RegistroProvedores())) as url,
        ClienteQorc(url) as cliente,
    ):
        cliente.abrir_sessao("admin", "AdminPass1!")
        workflow = {
            "nome": "original",
            "tarefas": [
                {"id": "t1", "programa_openqasm": "OPENQASM 3.0;", "shots": 10}
            ],
        }
        criado = cliente.criar_workflow(workflow)
        assert [item["id"] for item in cliente.listar_workflows()] == [criado["id"]]
        job = cliente.submeter_job(criado["id"], chave="idempotency-42")
        assert job["id"]
        cliente.atualizar_workflow(criado["id"], {**workflow, "nome": "alterado"}, 1)
        with pytest.raises(httpx.HTTPStatusError) as erro:
            cliente.submeter_job(criado["id"], chave="idempotency-42")
        assert erro.value.response.status_code == 409
        cliente.excluir_workflow(criado["id"], versao_esperada=2)
        assert cliente.listar_workflows() == []


def test_sdk_rejeita_falta_autenticacao_e_operacao_admin_para_usuario():
    with servidor_http(fachada_de_teste()) as url, ClienteQorc(url) as admin:
        with pytest.raises(httpx.HTTPStatusError) as sem_sessao:
            admin.listar_workflows()
        assert sem_sessao.value.response.status_code == 401
        admin.abrir_sessao("admin", "AdminPass1!")
        admin.cadastrar_usuario("ana", "SenhaBoa1!")
        with ClienteQorc(url) as usuario:
            usuario.abrir_sessao("ana", "SenhaBoa1!")
            with pytest.raises(httpx.HTTPStatusError) as proibido:
                usuario.listar_usuarios()
            assert proibido.value.response.status_code == 403
