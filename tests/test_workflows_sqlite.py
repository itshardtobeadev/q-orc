import base64
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.usuario import Papel, Usuario
from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    ConflitoVersaoWorkflow,
    DefinicaoTarefa,
    DefinicaoWorkflow,
    Workflow,
    WorkflowIndisponivel,
)
from qorc.infra.criptografia_workflow import CodificadorWorkflow
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite
from qorc.infra.workflows_sqlite import ColecaoWorkflowsSQLite

CHAVE = base64.urlsafe_b64encode(b"k" * 32).decode("ascii")
QASM = "OPENQASM 3.0; qubit q;"


def setup(tmp_path, chave=CHAVE):
    caminho = tmp_path / "dados.db"
    usuarios = ColecaoUsuariosSQLite(caminho)
    usuarios.adicionar(Usuario("dono", "dono", "hash", Papel.USER))
    usuarios.adicionar(Usuario("outro", "outro", "hash", Papel.USER))
    return caminho, ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(chave))


def criar(nome="Bell", owner="dono", id="wf"):
    return Workflow(
        owner, DefinicaoWorkflow(nome, [DefinicaoTarefa("t1", QASM, 128)]), id
    )


def test_persiste_e_reabre_workflow_sem_texto_claro(tmp_path):
    caminho, colecao = setup(tmp_path)
    colecao.adicionar(criar())
    ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(CHAVE))
    assert colecao.buscar("dono", "wf").definicao.nome == "Bell"
    with sqlite3.connect(caminho) as db:
        dados = db.execute("select envelope from workflows").fetchone()[0]
    assert b"Bell" not in dados and QASM.encode() not in dados


def test_isola_proprietario_e_versao(tmp_path):
    _, c = setup(tmp_path)
    c.adicionar(criar())
    for owner, id in [("outro", "wf"), ("dono", "ausente")]:
        with pytest.raises(WorkflowIndisponivel):
            c.buscar(owner, id)
    with pytest.raises(WorkflowIndisponivel):
        c.atualizar(
            "outro",
            "wf",
            AlteracaoWorkflow(
                999, DefinicaoWorkflow("x", [DefinicaoTarefa("x", QASM, 1)])
            ),
        )
    novo = c.atualizar(
        "dono",
        "wf",
        AlteracaoWorkflow(
            1, DefinicaoWorkflow("Novo", [DefinicaoTarefa("x", QASM, 1)])
        ),
    )
    assert novo.versao == 2
    with pytest.raises(ConflitoVersaoWorkflow):
        c.excluir("dono", "wf", 1)
    c.excluir("dono", "wf", 2)
    assert c.contar("dono") == 0


def test_chave_errada_e_tamper_falham_sem_mudar_registros(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    errada = ColecaoWorkflowsSQLite(
        caminho, CodificadorWorkflow(base64.urlsafe_b64encode(b"z" * 32).decode())
    )
    with pytest.raises(FalhaArmazenamento):
        errada.adicionar(criar("outro nome", "outro", "wf2"))
    with sqlite3.connect(caminho) as db:
        db.execute("update workflows set envelope = zeroblob(length(envelope))")
    with pytest.raises(FalhaArmazenamento):
        c.buscar("dono", "wf")
    assert c.contar("dono") == 1


def test_rejeita_chave_diferente_apos_exclusao_e_fk(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    c.excluir("dono", "wf", 1)
    with pytest.raises(FalhaArmazenamento):
        ColecaoWorkflowsSQLite(
            caminho, CodificadorWorkflow(base64.urlsafe_b64encode(b"z" * 32).decode())
        ).adicionar(criar(owner="fantasma"))
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from workflows").fetchone()[0] == 0


def test_transacoes_serializam_atualizacoes_concorrentes(tmp_path):
    _, c = setup(tmp_path)
    c.adicionar(criar())

    def update(name):
        try:
            return c.atualizar(
                "dono",
                "wf",
                AlteracaoWorkflow(
                    1, DefinicaoWorkflow(name, [DefinicaoTarefa("t", QASM, 2)])
                ),
            )
        except ConflitoVersaoWorkflow:
            return None

    with ThreadPoolExecutor(2) as pool:
        resultados = list(pool.map(update, ["A", "B"]))
    assert sum(resultado is not None for resultado in resultados) == 1
    assert c.buscar("dono", "wf").versao == 2


def test_arquivo_inexistente_nao_e_criado(tmp_path):
    caminho = tmp_path / "perdido.db"
    with pytest.raises(FalhaArmazenamento):
        ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(CHAVE))
    assert not caminho.exists()


def test_rollback_remove_verificador_quando_trigger_ignora_insert(tmp_path):
    caminho, c = setup(tmp_path)
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_workflow BEFORE INSERT ON workflows BEGIN SELECT RAISE(IGNORE); END"
        )
    with pytest.raises(FalhaArmazenamento):
        c.adicionar(criar())
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from workflows").fetchone()[0] == 0
        assert (
            db.execute("select count(*) from verificador_workflows").fetchone()[0] == 0
        )


def test_verificador_ausente_com_dados_e_falha(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    with sqlite3.connect(caminho) as db:
        db.execute("delete from verificador_workflows")
    with pytest.raises(FalhaArmazenamento):
        c.adicionar(criar("outro", id="wf2"))


def test_rollback_se_verificador_ignorado_por_trigger(tmp_path):
    caminho, c = setup(tmp_path)
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_verificador BEFORE INSERT ON verificador_workflows BEGIN SELECT RAISE(IGNORE); END"
        )
    with pytest.raises(FalhaArmazenamento):
        c.adicionar(criar())
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from workflows").fetchone()[0] == 0
        assert (
            db.execute("select count(*) from verificador_workflows").fetchone()[0] == 0
        )


def test_delete_ignorado_por_trigger_preserva_workflow_e_retorna_falha(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_delete BEFORE DELETE ON workflows BEGIN SELECT RAISE(IGNORE); END"
        )
    with pytest.raises(FalhaArmazenamento):
        c.excluir("dono", "wf", 1)
    assert c.buscar("dono", "wf").versao == 1


def test_listar_proprietario_sem_dados_e_contar_sem_chave(tmp_path):
    caminho, c = setup(tmp_path)
    assert c.listar("dono") == ()
    assert c.contar("dono") == 0
    assert c.contar("inexistente") == 0
    sem_chave = ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(None))
    assert sem_chave.contar("dono") == 0
    with pytest.raises(FalhaArmazenamento):
        sem_chave.listar("dono")


def test_busca_edicao_e_exclusao_indisponiveis(tmp_path):
    _, c = setup(tmp_path)
    with pytest.raises(WorkflowIndisponivel):
        c.buscar("dono", "inexistente")
    alteracao = AlteracaoWorkflow(
        1, DefinicaoWorkflow("Novo", [DefinicaoTarefa("t", QASM, 2)])
    )
    with pytest.raises(WorkflowIndisponivel):
        c.atualizar("dono", "inexistente", alteracao)
    with pytest.raises(WorkflowIndisponivel):
        c.excluir("dono", "inexistente", 1)


def test_operacoes_convertem_erro_quando_arquivo_some(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    caminho.unlink()
    operacoes = [
        lambda: c.adicionar(criar(id="novo")),
        lambda: c.buscar("dono", "wf"),
        lambda: c.listar("dono"),
        lambda: c.contar("dono"),
        lambda: c.atualizar(
            "dono",
            "wf",
            AlteracaoWorkflow(
                1, DefinicaoWorkflow("Novo", [DefinicaoTarefa("t", QASM, 2)])
            ),
        ),
        lambda: c.excluir("dono", "wf", 1),
    ]
    for operacao in operacoes:
        with pytest.raises(FalhaArmazenamento) as erro:
            operacao()
        assert erro.value.__cause__ is not None


def test_atualizacao_versao_maxima_sqlite_falha_sem_overflow(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    versao_maxima = 2**63 - 1
    envelope = c._codificador.cifrar_definicao(
        Workflow("dono", criar().definicao, id="wf", versao=versao_maxima)
    )
    with sqlite3.connect(caminho) as db:
        db.execute(
            "update workflows set versao = ?, envelope = ? where id = 'wf'",
            (versao_maxima, envelope),
        )
    alteracao = AlteracaoWorkflow(
        versao_maxima, DefinicaoWorkflow("Novo", [DefinicaoTarefa("t", QASM, 2)])
    )
    with pytest.raises(FalhaArmazenamento):
        c.atualizar("dono", "wf", alteracao)


def test_trigger_update_ignore_reverte_operacao(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_update BEFORE UPDATE ON workflows "
            "BEGIN SELECT RAISE(IGNORE); END"
        )
    alteracao = AlteracaoWorkflow(
        1, DefinicaoWorkflow("Novo", [DefinicaoTarefa("t", QASM, 2)])
    )
    with pytest.raises(FalhaArmazenamento):
        c.atualizar("dono", "wf", alteracao)
    assert c.buscar("dono", "wf").versao == 1


def test_erro_de_chave_e_verificador_ausente_com_dados_em_todas_consultas(tmp_path):
    caminho, c = setup(tmp_path)
    c.adicionar(criar())
    with sqlite3.connect(caminho) as db:
        db.execute("delete from verificador_workflows")
    for operacao in [
        lambda: c.buscar("dono", "wf"),
        lambda: c.listar("dono"),
        lambda: c.atualizar(
            "dono",
            "wf",
            AlteracaoWorkflow(
                1, DefinicaoWorkflow("Novo", [DefinicaoTarefa("t", QASM, 2)])
            ),
        ),
        lambda: c.excluir("dono", "wf", 1),
    ]:
        with pytest.raises(FalhaArmazenamento):
            operacao()


def test_busca_mantem_snapshot_ao_concorrer_com_primeiro_cadastro(tmp_path):
    from threading import Event, Thread

    caminho, leitor = setup(tmp_path)
    with sqlite3.connect(caminho) as db:
        db.execute("PRAGMA journal_mode = WAL")
    liberado = Event()
    concluida = Event()
    validar = leitor._validar_verificador

    def validar_e_aguardar(conexao, criar=False):
        validar(conexao, criar)
        if not criar:
            liberado.set()
            assert concluida.wait(timeout=5)

    leitor._validar_verificador = validar_e_aguardar
    resultado = []

    def buscar():
        try:
            resultado.append(leitor.buscar("dono", "wf"))
        except WorkflowIndisponivel:
            resultado.append(None)

    thread = Thread(target=buscar)
    thread.start()
    assert liberado.wait(timeout=5)
    escritor = ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(CHAVE))
    escritor.adicionar(criar())
    concluida.set()
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert resultado == [None]
    assert escritor.buscar("dono", "wf").definicao.nome == "Bell"
