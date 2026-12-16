import base64

import pytest

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.workflow import (
    DefinicaoTarefa,
    DefinicaoWorkflow,
    MementoWorkflow,
)
from qorc.infra.criptografia_workflow import CodificadorWorkflow

CHAVE = base64.urlsafe_b64encode(b"k" * 32).decode("ascii")


def test_memento_cifra_e_liga_owner_id_versao_e_contexto():
    codificador = CodificadorWorkflow(CHAVE)
    memento = MementoWorkflow(
        DefinicaoWorkflow("Marcador oculto", [DefinicaoTarefa("t", "OPENQASM 3.0;", 4)])
    )
    identidade = ("owner", "workflow", 7)
    payload = codificador.cifrar_memento(memento, identidade)

    assert b"Marcador oculto" not in payload
    assert codificador.decifrar_memento(identidade, payload) == memento
    for outra in (
        ("outro", "workflow", 7),
        ("owner", "outro", 7),
        ("owner", "workflow", 8),
    ):
        with pytest.raises(FalhaArmazenamento):
            codificador.decifrar_memento(outra, payload)
    with pytest.raises(FalhaArmazenamento):
        codificador.decifrar_definicao(identidade, payload)


def test_memento_rejeita_chave_errada_e_adulteracao():
    codificador = CodificadorWorkflow(CHAVE)
    identidade = ("owner", "workflow", 2)
    memento = MementoWorkflow(
        DefinicaoWorkflow("anterior", [DefinicaoTarefa("t", "OPENQASM 3.0;", 4)])
    )
    payload = codificador.cifrar_memento(memento, identidade)
    alterado = payload[:-1] + bytes([payload[-1] ^ 1])
    for leitor, envelope in (
        (CodificadorWorkflow(base64.urlsafe_b64encode(b"z" * 32).decode()), payload),
        (CodificadorWorkflow(CHAVE), alterado),
    ):
        with pytest.raises(FalhaArmazenamento):
            leitor.decifrar_memento(identidade, envelope)


def test_cifrar_memento_rejeita_objeto_invalido():
    with pytest.raises(FalhaArmazenamento, match="memento"):
        CodificadorWorkflow(CHAVE).cifrar_memento(object(), ("owner", "wf", 2))
