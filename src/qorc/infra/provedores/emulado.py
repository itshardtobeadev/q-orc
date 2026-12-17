"""Adaptação do SDK HTTP do provedor emulado para o contrato do q-orc."""

from http.client import HTTPException
from urllib.error import URLError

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
from qorc_emulador.cliente import ClienteEmulador, ErroHTTPEmulador

_STATUS_TRANSITORIOS = {408, 429, 500, 502, 503, 504}


class ProvedorEmulado:
    idempotente = True

    def __init__(self, url, token, *, id="emulado", timeout=5):
        self.id = id
        self._cliente = ClienteEmulador(url, token, timeout=timeout)

    def listar_dispositivos(self):
        dados = _chamar(self._cliente.listar_dispositivos)
        try:
            return tuple(
                Dispositivo(
                    id=item["id"],
                    provedor_id=self.id,
                    tipo=TipoDispositivo.SIMULADOR,
                    qubits=item["qubits"],
                    max_shots=item["max_shots"],
                    disponivel=item["disponivel"],
                    pendentes=item["pendentes"],
                    portas=tuple(item["portas"]),
                )
                for item in dados
            )
        except (KeyError, TypeError, ValueError):
            raise ErroProvedor("catálogo inválido do emulador") from None

    def compativel(self, dispositivo, tarefa):
        try:
            qubits, gates, _ = _analisar(tarefa)
        except (ProgramaOpenQASMIncompativel, RuntimeError):
            return False
        return (
            dispositivo.provedor_id == self.id
            and dispositivo.disponivel
            and qubits <= dispositivo.qubits
            and tarefa.shots <= dispositivo.max_shots
            and all(gate in dispositivo.portas for gate, _ in gates)
        )

    def submeter(self, dispositivo, tarefa, chave):
        return _chamar(
            self._cliente.submeter,
            dispositivo.id,
            tarefa.programa_openqasm,
            tarefa.shots,
            chave,
        )

    def consultar(self, execucao_id):
        dados = _chamar(self._cliente.consultar, execucao_id)
        try:
            if dados["id"] != execucao_id:
                raise ValueError("execução inesperada")
            contagens = tuple((dados["contagens"] or {}).items())
            return ExecucaoRemota(EstadoExecucao(dados["estado"]), contagens)
        except (AttributeError, KeyError, TypeError, ValueError):
            raise ErroProvedor("resposta de execução inválida do emulador") from None


def _chamar(operacao, *args):
    try:
        return operacao(*args)
    except ErroHTTPEmulador as erro:
        if erro.status in _STATUS_TRANSITORIOS:
            raise FalhaComunicacao("emulador temporariamente indisponível") from None
        raise ExecucaoRecusada("requisição recusada pelo emulador") from None
    except (URLError, OSError, HTTPException):
        raise FalhaComunicacao("falha na comunicação com o emulador") from None
    except (TypeError, ValueError):
        raise ErroProvedor("resposta inválida do emulador") from None
