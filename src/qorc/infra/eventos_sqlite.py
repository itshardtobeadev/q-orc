"""Repositório SQLite dos eventos, compatível com o esquema 0.2.0."""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.evento_acesso import AcaoAcesso, EventoAcesso


class ColecaoEventosSQLite:
    def __init__(self, caminho: Path):
        self._caminho = Path(caminho).absolute()

    def registrar_evento(self, evento: EventoAcesso) -> None:
        try:
            conexao = sqlite3.connect(self._uri(), uri=True, timeout=30)
            with closing(conexao):
                conexao.execute("PRAGMA foreign_keys = ON")
                with conexao:
                    cursor = conexao.execute(
                        "INSERT INTO eventos_acesso(instante_utc, acao, sucesso, usuario_id) VALUES (?, ?, ?, ?)",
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

    def listar_no_periodo(self, inicio_utc: datetime, fim_utc: datetime):
        try:
            conexao = sqlite3.connect(self._uri(), uri=True, timeout=30)
            with closing(conexao) as conexao:
                linhas = conexao.execute(
                    "SELECT instante_utc, acao, sucesso, usuario_id FROM eventos_acesso WHERE instante_utc >= ? AND instante_utc < ? ORDER BY instante_utc, id",
                    (inicio_utc.isoformat(), fim_utc.isoformat()),
                ).fetchall()
            return tuple(
                EventoAcesso(
                    datetime.fromisoformat(instante),
                    AcaoAcesso(acao),
                    bool(sucesso),
                    usuario_id,
                )
                for instante, acao, sucesso, usuario_id in linhas
            )
        except (OSError, ValueError, sqlite3.Error) as erro:
            raise FalhaArmazenamento("falha no armazenamento") from erro

    def _uri(self) -> str:
        return f"{self._caminho.as_uri()}?mode=rw"
