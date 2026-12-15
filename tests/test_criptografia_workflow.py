import base64

import pytest

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow, Workflow
from qorc.infra.criptografia_workflow import CodificadorWorkflow

CHAVE = base64.urlsafe_b64encode(b"k" * 32).decode("ascii")
QASM = 'OPENQASM 3.0;\ninclude "stdgates.inc";\nqubit q;\n'


@pytest.fixture
def workflow():
    definicao = DefinicaoWorkflow(
        "Bell",
        [
            DefinicaoTarefa("preparar", QASM, 128),
            DefinicaoTarefa("medir", QASM, 32, ["preparar"]),
        ],
        "descrição\ncompleta",
    )
    return Workflow("conta-01", definicao, "workflow-01", 3)


def deve_exigir_chave_para_operacoes():
    codificador = CodificadorWorkflow(None)
    with pytest.raises(FalhaArmazenamento, match="chave"):
        codificador.exigir_chave()
    with pytest.raises(FalhaArmazenamento):
        codificador.criar_verificador()


def deve_rejeitar_chave_malformada():
    chaves_invalidas = (
        "não é base64",
        "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!",
        base64.urlsafe_b64encode(b"curta").decode("ascii"),
    )
    for chave in chaves_invalidas:
        with pytest.raises(FalhaArmazenamento):
            CodificadorWorkflow(chave).exigir_chave()


def deve_aceitar_chave_token_urlsafe_sem_padding():
    chave = base64.urlsafe_b64encode(b"t" * 32).decode("ascii").rstrip("=")
    CodificadorWorkflow(chave).exigir_chave()


def deve_cifrar_e_restaurar_definicao_literalmente(workflow):
    codificador = CodificadorWorkflow(CHAVE)
    payload = codificador.cifrar_definicao(workflow)

    recuperada = codificador.decifrar_definicao(
        (workflow.proprietario_id, workflow.id, workflow.versao), payload
    )

    assert recuperada == workflow.definicao
    assert QASM not in payload.decode("latin-1")


def deve_preservar_unicode_na_definicao():
    programa = QASM + "// texto: ç"
    original = DefinicaoWorkflow(
        "Experimento Ω",
        [DefinicaoTarefa("q", programa, 4)],
        "descrição 🧪",
    )
    workflow = Workflow("conta-01", original, "id-01")
    codificador = CodificadorWorkflow(CHAVE)

    restaurada = codificador.decifrar_definicao(
        (workflow.proprietario_id, workflow.id, workflow.versao),
        codificador.cifrar_definicao(workflow),
    )

    assert restaurada == original
    assert restaurada.tarefas[0].programa_openqasm.encode() == programa.encode()


def deve_usar_nonce_novo_em_cada_cifragem(workflow):
    codificador = CodificadorWorkflow(CHAVE)

    primeiro = codificador.cifrar_definicao(workflow)
    segundo = codificador.cifrar_definicao(workflow)

    assert primeiro != segundo
    assert primeiro[1:13] != segundo[1:13]


@pytest.mark.parametrize(
    "identidade",
    [
        ("outra-conta", "workflow-01", 3),
        ("conta-01", "outro", 3),
        ("conta-01", "workflow-01", 4),
    ],
)
def deve_vincular_payload_a_identidade_e_versao(workflow, identidade):
    payload = CodificadorWorkflow(CHAVE).cifrar_definicao(workflow)

    with pytest.raises(FalhaArmazenamento):
        CodificadorWorkflow(CHAVE).decifrar_definicao(identidade, payload)


def deve_recusar_chave_incorreta_payload_adulterado_e_envelope_invalido(workflow):
    payload = CodificadorWorkflow(CHAVE).cifrar_definicao(workflow)
    adulterado = payload[:-1] + bytes([payload[-1] ^ 1])
    codificador_errado = CodificadorWorkflow(
        base64.urlsafe_b64encode(b"z" * 32).decode("ascii")
    )

    for codificador, envelope in [
        (codificador_errado, payload),
        (CodificadorWorkflow(CHAVE), adulterado),
        (CodificadorWorkflow(CHAVE), b""),
        (CodificadorWorkflow(CHAVE), b"\x02" + payload[1:]),
    ]:
        with pytest.raises(FalhaArmazenamento):
            codificador.decifrar_definicao(
                (workflow.proprietario_id, workflow.id, workflow.versao), envelope
            )


def deve_verificar_chave_com_contexto_separado():
    verificador = CodificadorWorkflow(CHAVE).criar_verificador()
    CodificadorWorkflow(CHAVE).verificar_chave(verificador)
    with pytest.raises(FalhaArmazenamento):
        CodificadorWorkflow(
            base64.urlsafe_b64encode(b"z" * 32).decode()
        ).verificar_chave(verificador)
    with pytest.raises(FalhaArmazenamento):
        CodificadorWorkflow(CHAVE).decifrar_definicao(("", "", 0), verificador)


def deve_recusar_json_autenticado_malformado(workflow):
    codificador = CodificadorWorkflow(CHAVE)
    identidade = (workflow.proprietario_id, workflow.id, workflow.versao)
    metadados = b'["conta-01","workflow-01",3]'
    aad = (
        b"q-orc/workflow/definition/v1\x00"
        + len(metadados).to_bytes(4, "big")
        + metadados
    )
    codificador.exigir_chave()
    payload = codificador._cifrar("{inválido".encode(), aad)

    with pytest.raises(FalhaArmazenamento):
        codificador.decifrar_definicao(identidade, payload)


def deve_rejeitar_chave_de_tipo_invalido():
    for chave in (1, b"bytes", object()):
        with pytest.raises(FalhaArmazenamento):
            CodificadorWorkflow(chave).exigir_chave()


def deve_rejeitar_identidade_malformada(workflow):
    codificador = CodificadorWorkflow(CHAVE)
    payload = codificador.cifrar_definicao(workflow)
    for identidade in ((), ("conta",), ("conta", "id", 1, "extra"), None):
        with pytest.raises(FalhaArmazenamento):
            codificador.decifrar_definicao(identidade, payload)


def deve_rejeitar_envelopes_curto_e_nao_binario(workflow):
    codificador = CodificadorWorkflow(CHAVE)
    for payload in (b"\x01" + b"n" * 20, "texto"):
        with pytest.raises(FalhaArmazenamento):
            codificador.decifrar_definicao(
                (workflow.proprietario_id, workflow.id, workflow.versao), payload
            )


def deve_rejeitar_json_autenticado_com_utf8_invalido_ou_schema_incorreto(workflow):
    codificador = CodificadorWorkflow(CHAVE)
    identidade = (workflow.proprietario_id, workflow.id, workflow.versao)
    metadados = b'["conta-01","workflow-01",3]'
    aad = (
        b"q-orc/workflow/definition/v1\x00"
        + len(metadados).to_bytes(4, "big")
        + metadados
    )
    codificador.exigir_chave()
    objetos_invalidos = [
        b"\xff",
        b"[]",
        b'{"nome":"x","descricao":null,"tarefas":{}}',
        b'{"nome":"x","descricao":null,"tarefas":[null]}',
        b'{"nome":"x","descricao":null,"tarefas":[{"id":"t","programa_openqasm":"q","shots":1,"dependencias":{}}]}',
    ]
    for objeto in objetos_invalidos:
        payload = codificador._cifrar(objeto, aad)
        with pytest.raises(FalhaArmazenamento):
            codificador.decifrar_definicao(identidade, payload)


def deve_recusar_verificador_autenticado_com_valor_errado():
    codificador = CodificadorWorkflow(CHAVE)
    codificador.exigir_chave()
    verificador = codificador._cifrar(b"outro valor", b"q-orc/workflow/key-check/v1")

    with pytest.raises(FalhaArmazenamento):
        codificador.verificar_chave(verificador)


def deve_recusar_workflow_invalido_ao_cifrar():
    codificador = CodificadorWorkflow(CHAVE)

    with pytest.raises(FalhaArmazenamento):
        codificador.cifrar_definicao(object())
