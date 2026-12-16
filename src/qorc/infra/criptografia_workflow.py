"""Proteção autenticada das definições de workflow."""

import base64
import json
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.workflow import (
    DefinicaoTarefa,
    DefinicaoWorkflow,
    MementoWorkflow,
)

_VERSAO_ENVELOPE = 1
_TAMANHO_NONCE = 12
_CONTEXTO_DEFINICAO = b"q-orc/workflow/definition/v1"
_CONTEXTO_MEMENTO = b"q-orc/workflow/memento/v1"
_CONTEXTO_VERIFICADOR = b"q-orc/workflow/key-check/v1"
_VALOR_VERIFICADOR = b"q-orc workflow key check v1"


class CodificadorWorkflow:
    def __init__(self, chave: str | None):
        self._chave_configurada = chave
        self._chave_decodificada = None
        self._chave_carregada = False

    def exigir_chave(self) -> None:
        if self._chave_carregada:
            return
        chave = self._chave_configurada
        if chave is None:
            raise FalhaArmazenamento("chave de workflow não configurada")
        try:
            preenchida = chave + "=" * (-len(chave) % 4)
            chave_bytes = base64.b64decode(
                preenchida.encode("ascii"), altchars=b"-_", validate=True
            )
        except (AttributeError, TypeError, UnicodeEncodeError, ValueError):
            raise FalhaArmazenamento("chave de workflow inválida") from None
        if len(chave_bytes) != 32:
            raise FalhaArmazenamento("chave de workflow inválida")
        self._chave_decodificada = chave_bytes
        self._chave_carregada = True

    def cifrar_definicao(self, workflow) -> bytes:
        self.exigir_chave()
        try:
            texto = _json_definicao(workflow.definicao)
            aad = _dados_associados(
                _CONTEXTO_DEFINICAO,
                workflow.proprietario_id,
                workflow.id,
                workflow.versao,
            )
            return self._cifrar(texto, aad)
        except (AttributeError, TypeError, ValueError, UnicodeError):
            raise FalhaArmazenamento("definição de workflow inválida") from None

    def decifrar_definicao(
        self, identidade: tuple[str, str, int], payload: bytes
    ) -> DefinicaoWorkflow:
        self.exigir_chave()
        try:
            proprietario_id, workflow_id, versao = identidade
            aad = _dados_associados(
                _CONTEXTO_DEFINICAO, proprietario_id, workflow_id, versao
            )
            dados = self._decifrar(payload, aad)
            return _definicao_de_json(dados)
        except (InvalidTag, TypeError, ValueError, UnicodeError, KeyError):
            raise FalhaArmazenamento("definição de workflow indisponível") from None

    def cifrar_memento(self, memento: MementoWorkflow, identidade) -> bytes:
        self.exigir_chave()
        try:
            proprietario_id, workflow_id, versao = identidade
            texto = _json_definicao(memento.definicao)
            aad = _dados_associados(
                _CONTEXTO_MEMENTO, proprietario_id, workflow_id, versao
            )
            return self._cifrar(texto, aad)
        except (AttributeError, TypeError, ValueError, UnicodeError):
            raise FalhaArmazenamento("memento de workflow inválido") from None

    def decifrar_memento(self, identidade, envelope: bytes) -> MementoWorkflow:
        self.exigir_chave()
        try:
            proprietario_id, workflow_id, versao = identidade
            aad = _dados_associados(
                _CONTEXTO_MEMENTO, proprietario_id, workflow_id, versao
            )
            return MementoWorkflow(_definicao_de_json(self._decifrar(envelope, aad)))
        except (InvalidTag, TypeError, ValueError, UnicodeError, KeyError):
            raise FalhaArmazenamento("memento de workflow indisponível") from None

    def criar_verificador(self) -> bytes:
        self.exigir_chave()
        return self._cifrar(_VALOR_VERIFICADOR, _CONTEXTO_VERIFICADOR)

    def verificar_chave(self, verificador: bytes) -> None:
        self.exigir_chave()
        try:
            valor = self._decifrar(verificador, _CONTEXTO_VERIFICADOR)
            if not secrets.compare_digest(valor, _VALOR_VERIFICADOR):
                raise ValueError
        except (InvalidTag, TypeError, ValueError):
            raise FalhaArmazenamento("chave de workflow inválida") from None

    def _cifrar(self, texto: bytes, dados_associados: bytes) -> bytes:
        nonce = secrets.token_bytes(_TAMANHO_NONCE)
        cifra = AESGCM(self._chave_decodificada).encrypt(nonce, texto, dados_associados)
        return bytes([_VERSAO_ENVELOPE]) + nonce + cifra

    def _decifrar(self, envelope: bytes, dados_associados: bytes) -> bytes:
        if (
            not isinstance(envelope, bytes)
            or len(envelope) < 1 + _TAMANHO_NONCE + 16
            or envelope[0] != _VERSAO_ENVELOPE
        ):
            raise ValueError
        nonce = envelope[1 : 1 + _TAMANHO_NONCE]
        return AESGCM(self._chave_decodificada).decrypt(
            nonce, envelope[1 + _TAMANHO_NONCE :], dados_associados
        )


def _json_definicao(definicao):
    objeto = {
        "nome": definicao.nome,
        "descricao": definicao.descricao,
        "tarefas": [
            {
                "id": tarefa.id,
                "programa_openqasm": tarefa.programa_openqasm,
                "shots": tarefa.shots,
                "dependencias": list(tarefa.dependencias),
            }
            for tarefa in definicao.tarefas
        ],
    }
    return json.dumps(objeto, ensure_ascii=True, separators=(",", ":")).encode("utf-8")


def _definicao_de_json(dados):
    objeto = json.loads(dados.decode("utf-8"))
    if not isinstance(objeto, dict) or set(objeto) != {
        "nome",
        "descricao",
        "tarefas",
    }:
        raise ValueError
    tarefas_json = objeto["tarefas"]
    if not isinstance(tarefas_json, list):
        raise ValueError
    tarefas = []
    for tarefa in tarefas_json:
        if not isinstance(tarefa, dict) or set(tarefa) != {
            "id",
            "programa_openqasm",
            "shots",
            "dependencias",
        }:
            raise ValueError
        if not isinstance(tarefa["dependencias"], list):
            raise ValueError
        tarefas.append(
            DefinicaoTarefa(
                tarefa["id"],
                tarefa["programa_openqasm"],
                tarefa["shots"],
                tarefa["dependencias"],
            )
        )
    return DefinicaoWorkflow(objeto["nome"], tarefas, objeto["descricao"])


def _dados_associados(
    contexto: bytes, proprietario: str = "", workflow_id: str = "", versao: int = 0
) -> bytes:
    metadados = json.dumps(
        [proprietario, workflow_id, versao],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return contexto + b"\x00" + len(metadados).to_bytes(4, "big") + metadados
