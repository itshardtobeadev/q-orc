"""Cenários de persistência para recuperação de uma revisão anterior."""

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
    MementoWorkflow,
    SemMementoWorkflow,
    Workflow,
    WorkflowIndisponivel,
)
from qorc.infra.criptografia_workflow import CodificadorWorkflow
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite
from qorc.infra.workflows_sqlite import ColecaoWorkflowsSQLite

CHAVE = base64.urlsafe_b64encode(b"k" * 32).decode("ascii")
QASM = "OPENQASM 3.0; qubit q;"


def criar_colecao(tmp_path, chave=CHAVE):
    tmp_path.mkdir(parents=True, exist_ok=True)
    caminho = tmp_path / "dados.db"
    usuarios = ColecaoUsuariosSQLite(caminho)
    usuarios.adicionar(Usuario("dono", "dono", "hash", Papel.USER))
    usuarios.adicionar(Usuario("outro", "outro", "hash", Papel.USER))
    return caminho, ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(chave))


def definicao(nome):
    return DefinicaoWorkflow(nome, [DefinicaoTarefa("t1", QASM, 128)])


def test_reabre_e_restaura_ultima_revisao_cifrada(tmp_path):
    caminho, colecao = criar_colecao(tmp_path)
    original = Workflow("dono", definicao("Marcador anterior"), id="wf")
    colecao.adicionar(original)
    atualizado = colecao.atualizar(
        "dono", "wf", AlteracaoWorkflow(1, definicao("Atual"))
    )
    with sqlite3.connect(caminho) as db:
        conteudo = b" ".join(
            bytes(celula or b"")
            for celula in db.execute(
                "select envelope from workflows union all select envelope from mementos"
            ).fetchall()
            for celula in celula
        )
        assert b"Marcador anterior" not in conteudo
    reaberta = ColecaoWorkflowsSQLite(caminho, CodificadorWorkflow(CHAVE))

    restaurado = reaberta.desfazer("dono", "wf", atualizado.versao)

    assert restaurado.definicao == original.definicao
    assert (restaurado.id, restaurado.proprietario_id, restaurado.versao) == (
        "wf",
        "dono",
        3,
    )
    with pytest.raises(SemMementoWorkflow):
        reaberta.desfazer("dono", "wf", 3)


def test_atualizacao_substitui_memento_e_caminhos_invalidos_nao_o_consomem(tmp_path):
    _, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
    colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
    colecao.atualizar("dono", "wf", AlteracaoWorkflow(2, definicao("v3")))
    for owner, version, erro in (
        ("outro", 3, WorkflowIndisponivel),
        ("dono", 2, ConflitoVersaoWorkflow),
    ):
        with pytest.raises(erro):
            colecao.desfazer(owner, "wf", version)
    restaurado = colecao.desfazer("dono", "wf", 3)
    assert restaurado.definicao == definicao("v2")
    assert restaurado.versao == 4


def test_memento_legado_ausente_e_conflito_nao_mutano(tmp_path):
    _, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("legado"), id="wf"))
    with pytest.raises(SemMementoWorkflow):
        colecao.desfazer("dono", "wf", 1)
    assert colecao.buscar("dono", "wf").definicao == definicao("legado")


def test_adulteracao_do_memento_e_da_definicao_corrente_falha(tmp_path):
    for indice, tabela in enumerate(("mementos", "workflows")):
        caminho, colecao = criar_colecao(tmp_path / str(indice))
        colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
        colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
        coluna = "envelope"
        with sqlite3.connect(caminho) as db:
            db.execute(f"update {tabela} set {coluna} = zeroblob(length({coluna}))")
        with pytest.raises(FalhaArmazenamento):
            colecao.desfazer("dono", "wf", 2)
        with sqlite3.connect(caminho) as db:
            assert db.execute("select count(*) from mementos").fetchone()[0] == 1


@pytest.mark.parametrize(
    "trigger_sql",
    [
        "CREATE TRIGGER ignora_memento BEFORE INSERT ON mementos BEGIN SELECT RAISE(IGNORE); END",
        "CREATE TRIGGER ignora_restore BEFORE UPDATE ON workflows BEGIN SELECT RAISE(IGNORE); END",
        "CREATE TRIGGER ignora_consumo BEFORE DELETE ON mementos BEGIN SELECT RAISE(IGNORE); END",
    ],
)
def test_trigger_ignore_faz_rollback_com_memento_recuperavel(tmp_path, trigger_sql):
    caminho, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
    if "INSERT ON mementos" not in trigger_sql:
        colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
    with sqlite3.connect(caminho) as db:
        db.execute(trigger_sql)
    if "INSERT ON mementos" in trigger_sql:

        def operacao():
            return colecao.atualizar(
                "dono", "wf", AlteracaoWorkflow(1, definicao("v2"))
            )
    else:

        def operacao():
            return colecao.desfazer("dono", "wf", 2)

    with pytest.raises(FalhaArmazenamento):
        operacao()
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from mementos").fetchone()[0] == (
            0 if "INSERT ON mementos" in trigger_sql else 1
        )
    if "INSERT ON mementos" in trigger_sql:
        with sqlite3.connect(caminho) as db:
            db.execute("drop trigger ignora_memento")
    else:
        with sqlite3.connect(caminho) as db:
            db.execute(
                "drop trigger "
                + ("ignora_restore" if "UPDATE" in trigger_sql else "ignora_consumo")
            )
    if "INSERT ON mementos" in trigger_sql:
        colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
    assert colecao.desfazer("dono", "wf", 2).definicao == definicao("v1")


def test_desfazer_concorrente_so_restaura_uma_vez(tmp_path):
    _, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
    colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))

    def desfazer():
        try:
            return colecao.desfazer("dono", "wf", 2)
        except (ConflitoVersaoWorkflow, SemMementoWorkflow):
            return None

    with ThreadPoolExecutor(2) as pool:
        resultados = list(pool.map(lambda _: desfazer(), range(2)))
    assert sum(resultado is not None for resultado in resultados) == 1
    assert colecao.buscar("dono", "wf").versao == 3


def test_exclusao_remove_memento_por_cascata_e_trigger_ignore_reverte_desfazer(
    tmp_path,
):
    caminho, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
    colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER ignora_consumo BEFORE DELETE ON mementos "
            "BEGIN SELECT RAISE(IGNORE); END"
        )
    with pytest.raises(FalhaArmazenamento):
        colecao.desfazer("dono", "wf", 2)
    assert colecao.buscar("dono", "wf").versao == 2
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from mementos").fetchone()[0] == 1
        db.execute("drop trigger ignora_consumo")
    colecao.excluir("dono", "wf", 2)
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from mementos").fetchone()[0] == 0


@pytest.mark.parametrize("caso", ["maximo", "incoerente"])
def test_desfazer_recusa_versao_de_memento_invalida_sem_consumir(tmp_path, caso):
    caminho, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
    colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
    versao = 2**63 - 1 if caso == "maximo" else 2
    atual = Workflow("dono", definicao("corrente"), id="wf", versao=versao)
    memento = colecao._codificador.cifrar_memento(
        MementoWorkflow(definicao("v1")), ("dono", "wf", versao)
    )
    atual_cifrado = colecao._codificador.cifrar_definicao(atual)
    with sqlite3.connect(caminho) as db:
        db.execute(
            "update workflows set versao = ?, envelope = ? where id = 'wf'",
            (versao, atual_cifrado),
        )
        db.execute(
            "update mementos set versao_restauravel = ?, envelope = ? where workflow_id = 'wf'",
            (versao - 1 if caso == "incoerente" else versao, memento),
        )
    with pytest.raises(FalhaArmazenamento):
        colecao.desfazer("dono", "wf", versao)
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from mementos").fetchone()[0] == 1


def test_erro_sqlite_durante_consumo_reverte_restauracao(tmp_path):
    caminho, colecao = criar_colecao(tmp_path)
    colecao.adicionar(Workflow("dono", definicao("v1"), id="wf"))
    colecao.atualizar("dono", "wf", AlteracaoWorkflow(1, definicao("v2")))
    with sqlite3.connect(caminho) as db:
        db.execute(
            "CREATE TRIGGER falha_consumo BEFORE DELETE ON mementos "
            "BEGIN SELECT RAISE(ABORT, 'falha simulada'); END"
        )
    with pytest.raises(FalhaArmazenamento):
        colecao.desfazer("dono", "wf", 2)
    assert colecao.buscar("dono", "wf").versao == 2
    with sqlite3.connect(caminho) as db:
        assert db.execute("select count(*) from mementos").fetchone()[0] == 1
