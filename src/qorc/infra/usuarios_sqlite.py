"""Coleção persistente de usuários em SQLite."""

import sqlite3
from contextlib import closing
from pathlib import Path

from qorc.business.model.erros import (
    FalhaArmazenamento,
    InicializacaoRecusada,
    LoginDuplicado,
)
from qorc.business.model.evento_acesso import EventoAcesso
from qorc.business.model.usuario import Papel, Usuario


class ColecaoUsuariosSQLite:
    def __init__(self, caminho: Path):
        try:
            self._caminho = Path(caminho).absolute()
            conexao = sqlite3.connect(self._caminho)
            with closing(conexao), conexao:
                conexao.execute(
                    """CREATE TABLE IF NOT EXISTS usuarios (
                        id TEXT PRIMARY KEY NOT NULL,
                        login TEXT NOT NULL UNIQUE,
                        hash_senha TEXT NOT NULL,
                        papel TEXT NOT NULL CHECK (papel IN ('ADMIN', 'USER'))
                    )"""
                )
                conexao.execute(
                    """CREATE TABLE IF NOT EXISTS eventos_acesso (
                        id INTEGER PRIMARY KEY,
                        instante_utc TEXT NOT NULL,
                        acao TEXT NOT NULL CHECK (acao = 'AUTENTICACAO'),
                        sucesso INTEGER NOT NULL CHECK (sucesso IN (0, 1)),
                        usuario_id TEXT REFERENCES usuarios(id)
                    )"""
                )
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def obter_todos(self):
        try:
            conexao = self._conectar_existente()
            with closing(conexao):
                linhas = conexao.execute(
                    "SELECT id, login, hash_senha, papel FROM usuarios ORDER BY rowid"
                ).fetchall()
            return tuple(self._materializar(linha) for linha in linhas)
        except (OSError, ValueError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def buscar_por_login(self, login):
        try:
            conexao = self._conectar_existente()
            with closing(conexao):
                linha = conexao.execute(
                    """SELECT id, login, hash_senha, papel
                       FROM usuarios WHERE login = ?""",
                    (login,),
                ).fetchone()
            return None if linha is None else self._materializar(linha)
        except (OSError, ValueError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def adicionar(self, usuario):
        try:
            conexao = self._conectar_existente()
            with closing(conexao), conexao:
                cursor = conexao.execute(
                    """INSERT INTO usuarios (id, login, hash_senha, papel)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(login) DO NOTHING""",
                    (
                        usuario.id,
                        usuario.login,
                        usuario.hash_senha,
                        usuario.papel.value,
                    ),
                )
                if cursor.rowcount == 0:
                    raise LoginDuplicado("login já está em uso")
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def inicializar_administrador(self, usuario):
        try:
            conexao = self._conectar_existente()
            with closing(conexao), conexao:
                conexao.execute("BEGIN IMMEDIATE")
                existe_usuario = conexao.execute(
                    "SELECT EXISTS (SELECT 1 FROM usuarios)"
                ).fetchone()[0]
                if existe_usuario:
                    raise InicializacaoRecusada("armazenamento já inicializado")
                conexao.execute(
                    """INSERT INTO usuarios (id, login, hash_senha, papel)
                       VALUES (?, ?, ?, ?)""",
                    (
                        usuario.id,
                        usuario.login,
                        usuario.hash_senha,
                        usuario.papel.value,
                    ),
                )
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def registrar_evento(self, evento: EventoAcesso):
        try:
            conexao = self._conectar_existente()
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                with conexao:
                    cursor = conexao.execute(
                        """INSERT INTO eventos_acesso
                           (instante_utc, acao, sucesso, usuario_id)
                           VALUES (?, ?, ?, ?)""",
                        (
                            evento.instante_utc.isoformat(),
                            evento.acao.value,
                            int(evento.sucesso),
                            evento.usuario_id,
                        ),
                    )
                    if cursor.rowcount != 1:
                        raise FalhaArmazenamento("falha no armazenamento")
        except (OSError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def _conectar_existente(self):
        return sqlite3.connect(f"{self._caminho.as_uri()}?mode=rw", uri=True)

    @staticmethod
    def _materializar(linha):
        id_usuario, login, hash_senha, papel = linha
        return Usuario(
            id=id_usuario,
            login=login,
            hash_senha=hash_senha,
            papel=Papel(papel),
        )
