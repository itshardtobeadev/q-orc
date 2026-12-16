"""Coleção persistente e autenticada de workflows em SQLite."""

import sqlite3
from contextlib import closing
from pathlib import Path

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.workflow import (
    ConflitoVersaoWorkflow,
    SemMementoWorkflow,
    Workflow,
    WorkflowIndisponivel,
)


class ColecaoWorkflowsSQLite:
    """Persiste metadados em SQLite e definições cifradas fora de banda."""

    def __init__(self, caminho: Path, codificador):
        try:
            self._caminho = Path(caminho).absolute()
            self._codificador = codificador
            conexao = self._conectar_existente()
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                conexao.execute("BEGIN IMMEDIATE")
                conexao.execute(
                    """CREATE TABLE IF NOT EXISTS workflows (
                        id TEXT PRIMARY KEY NOT NULL,
                        proprietario_id TEXT NOT NULL REFERENCES usuarios(id),
                        versao INTEGER NOT NULL CHECK (versao > 0),
                        envelope BLOB NOT NULL
                    )"""
                )
                conexao.execute(
                    """CREATE TABLE IF NOT EXISTS mementos (
                        workflow_id TEXT PRIMARY KEY NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
                        versao_restauravel INTEGER NOT NULL CHECK (versao_restauravel > 0),
                        envelope BLOB NOT NULL
                    )"""
                )
                conexao.execute(
                    """CREATE TABLE IF NOT EXISTS verificador_workflows (
                        singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                        valor BLOB NOT NULL
                    )"""
                )
                conexao.commit()
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def adicionar(self, workflow: Workflow) -> None:
        try:
            self._codificador.exigir_chave()
            conexao = self._conectar_existente()
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                conexao.execute("BEGIN IMMEDIATE")
                self._validar_verificador(conexao, criar=True)
                envelope = self._codificador.cifrar_definicao(workflow)
                cursor = conexao.execute(
                    "INSERT OR IGNORE INTO workflows(id, proprietario_id, versao, envelope) VALUES (?, ?, ?, ?)",
                    (workflow.id, workflow.proprietario_id, workflow.versao, envelope),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                # A sentinela e a primeira definição passam a existir juntas.
                conexao.commit()
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def buscar(self, proprietario_id, workflow_id) -> Workflow:
        try:
            self._codificador.exigir_chave()
            with closing(self._conectar_existente()) as conexao:
                conexao.execute("BEGIN")
                self._validar_verificador(conexao)
                linha = conexao.execute(
                    "SELECT proprietario_id, versao, envelope FROM workflows WHERE id = ? AND proprietario_id = ?",
                    (workflow_id, proprietario_id),
                ).fetchone()
            if linha is None:
                raise WorkflowIndisponivel("workflow indisponível")
            return self._materializar(workflow_id, linha)
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def listar(self, proprietario_id) -> tuple[Workflow, ...]:
        try:
            self._codificador.exigir_chave()
            with closing(self._conectar_existente()) as conexao:
                conexao.execute("BEGIN")
                self._validar_verificador(conexao)
                linhas = conexao.execute(
                    "SELECT id, proprietario_id, versao, envelope FROM workflows WHERE proprietario_id = ? ORDER BY rowid",
                    (proprietario_id,),
                ).fetchall()
            return tuple(
                self._materializar(id_, (owner, versao, payload))
                for id_, owner, versao, payload in linhas
            )
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def contar(self, proprietario_id) -> int:
        try:
            with closing(self._conectar_existente()) as conexao:
                return conexao.execute(
                    "SELECT COUNT(*) FROM workflows WHERE proprietario_id = ?",
                    (proprietario_id,),
                ).fetchone()[0]
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def atualizar(self, proprietario_id, workflow_id, alteracao) -> Workflow:
        try:
            self._codificador.exigir_chave()
            conexao = self._conectar_existente()
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                conexao.execute("BEGIN IMMEDIATE")
                self._validar_verificador(conexao)
                linha = conexao.execute(
                    "SELECT proprietario_id, versao, envelope FROM workflows WHERE id = ? AND proprietario_id = ?",
                    (workflow_id, proprietario_id),
                ).fetchone()
                if linha is None:
                    raise WorkflowIndisponivel("workflow indisponível")
                owner, versao, _ = linha
                if versao != alteracao.versao_esperada:
                    raise ConflitoVersaoWorkflow("versão do workflow desatualizada")
                atual = self._materializar(workflow_id, linha)
                if versao >= 2**63 - 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                novo = Workflow(
                    owner, alteracao.definicao, id=workflow_id, versao=versao + 1
                )
                memento = self._codificador.cifrar_memento(
                    atual.criar_memento(),
                    (owner, workflow_id, novo.versao),
                )
                envelope = self._codificador.cifrar_definicao(novo)
                cursor = conexao.execute(
                    "UPDATE workflows SET versao = ?, envelope = ? WHERE id = ? AND proprietario_id = ? AND versao = ?",
                    (novo.versao, envelope, workflow_id, proprietario_id, versao),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                cursor = conexao.execute(
                    "INSERT INTO mementos(workflow_id, versao_restauravel, envelope) VALUES (?, ?, ?) "
                    "ON CONFLICT(workflow_id) DO UPDATE SET versao_restauravel = excluded.versao_restauravel, envelope = excluded.envelope",
                    (workflow_id, novo.versao, memento),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                conexao.commit()
                return novo
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def excluir(self, proprietario_id, workflow_id, versao_esperada) -> None:
        try:
            self._codificador.exigir_chave()
            conexao = self._conectar_existente()
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                conexao.execute("BEGIN IMMEDIATE")
                self._validar_verificador(conexao)
                linha = conexao.execute(
                    "SELECT proprietario_id, versao, envelope FROM workflows WHERE id = ? AND proprietario_id = ?",
                    (workflow_id, proprietario_id),
                ).fetchone()
                if linha is None:
                    raise WorkflowIndisponivel("workflow indisponível")
                if linha[1] != versao_esperada:
                    raise ConflitoVersaoWorkflow("versão do workflow desatualizada")
                self._materializar(workflow_id, linha)
                cursor = conexao.execute(
                    "DELETE FROM workflows WHERE id = ? AND proprietario_id = ? AND versao = ?",
                    (workflow_id, proprietario_id, versao_esperada),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                conexao.commit()
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def desfazer(self, proprietario_id, workflow_id, versao_esperada) -> Workflow:
        try:
            self._codificador.exigir_chave()
            conexao = self._conectar_existente()
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                conexao.execute("BEGIN IMMEDIATE")
                self._validar_verificador(conexao)
                linha = conexao.execute(
                    "SELECT proprietario_id, versao, envelope FROM workflows WHERE id = ? AND proprietario_id = ?",
                    (workflow_id, proprietario_id),
                ).fetchone()
                if linha is None:
                    raise WorkflowIndisponivel("workflow indisponível")
                owner, versao, _ = linha
                if versao != versao_esperada:
                    raise ConflitoVersaoWorkflow("versão do workflow desatualizada")
                if versao >= 2**63 - 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                atual = self._materializar(workflow_id, linha)
                registro = conexao.execute(
                    "SELECT versao_restauravel, envelope FROM mementos WHERE workflow_id = ?",
                    (workflow_id,),
                ).fetchone()
                if registro is None:
                    raise SemMementoWorkflow("não há atualização para desfazer")
                versao_memento, envelope_memento = registro
                if versao_memento != versao:
                    raise FalhaArmazenamento("falha no armazenamento")
                memento = self._codificador.decifrar_memento(
                    (owner, workflow_id, versao), envelope_memento
                )
                restaurado = atual.restaurar(memento)
                envelope = self._codificador.cifrar_definicao(restaurado)
                cursor = conexao.execute(
                    "UPDATE workflows SET versao = ?, envelope = ? WHERE id = ? AND proprietario_id = ? AND versao = ?",
                    (restaurado.versao, envelope, workflow_id, proprietario_id, versao),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                cursor = conexao.execute(
                    "DELETE FROM mementos WHERE workflow_id = ? AND versao_restauravel = ?",
                    (workflow_id, versao),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
                conexao.commit()
                return restaurado
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def _validar_verificador(self, conexao, criar=False):
        linha = conexao.execute(
            "SELECT valor FROM verificador_workflows WHERE singleton = 1"
        ).fetchone()
        if linha is None:
            possui_workflows = conexao.execute(
                "SELECT EXISTS (SELECT 1 FROM workflows)"
            ).fetchone()[0]
            if possui_workflows:
                raise FalhaArmazenamento("falha no armazenamento")
            if criar:
                cursor = conexao.execute(
                    "INSERT INTO verificador_workflows(singleton, valor) VALUES (1, ?)",
                    (self._codificador.criar_verificador(),),
                )
                if cursor.rowcount != 1:
                    raise FalhaArmazenamento("falha no armazenamento")
            return
        self._codificador.verificar_chave(linha[0])

    def _materializar(self, workflow_id, linha):
        proprietario_id, versao, payload = linha
        definicao = self._codificador.decifrar_definicao(
            (proprietario_id, workflow_id, versao), payload
        )
        return Workflow(proprietario_id, definicao, id=workflow_id, versao=versao)

    def _conectar_existente(self):
        return sqlite3.connect(
            f"{self._caminho.as_uri()}?mode=rw", uri=True, timeout=30
        )
