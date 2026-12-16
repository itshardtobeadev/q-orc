from datetime import datetime, timezone

import pytest

from qorc.business.model.erros import FalhaArmazenamento
from qorc.business.model.evento_acesso import AcaoAcesso, EventoAcesso
from qorc.infra.fabrica_repositorios import (
    FabricaRepositoriosRAM,
    FabricaRepositoriosSQLite,
)


@pytest.fixture(params=["ram", "sqlite"])
def repositorios(request, tmp_path):
    if request.param == "ram":
        return FabricaRepositoriosRAM().criar()
    return FabricaRepositoriosSQLite(
        tmp_path / "dados.sqlite", "YWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWE"
    ).criar()


def evento(instante, usuario="u1"):
    return EventoAcesso(instante, AcaoAcesso.AUTENTICACAO, True, usuario)


def test_eventos_no_periodo_usam_limite_inicial_inclusivo_final_exclusivo(repositorios):
    inicio = datetime(2026, 1, 1, tzinfo=timezone.utc)
    fim = datetime(2026, 1, 2, tzinfo=timezone.utc)
    anterior = evento(datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc), None)
    dentro = evento(datetime(2026, 1, 1, 12, 0, 0, 123456, tzinfo=timezone.utc), None)
    final = evento(fim, None)
    for item in (anterior, dentro, final):
        repositorios.eventos.registrar_evento(item)
    assert repositorios.eventos.listar_no_periodo(inicio, fim) == (dentro,)


def test_sqlite_le_evento_legado_da_tabela_020(tmp_path):
    import sqlite3

    caminho = tmp_path / "legado.sqlite"
    conexao = sqlite3.connect(caminho)
    conexao.executescript(
        "CREATE TABLE usuarios(id TEXT PRIMARY KEY NOT NULL, login TEXT NOT NULL UNIQUE, hash_senha TEXT NOT NULL, papel TEXT NOT NULL CHECK (papel IN ('ADMIN', 'USER'))); CREATE TABLE eventos_acesso (id INTEGER PRIMARY KEY, instante_utc TEXT NOT NULL, acao TEXT NOT NULL CHECK (acao = 'AUTENTICACAO'), sucesso INTEGER NOT NULL CHECK (sucesso IN (0, 1)), usuario_id TEXT REFERENCES usuarios(id));"
    )
    conexao.execute(
        "INSERT INTO eventos_acesso(instante_utc, acao, sucesso, usuario_id) VALUES (?, ?, ?, ?)",
        ("2026-01-01T00:00:00+00:00", "AUTENTICACAO", 0, None),
    )
    conexao.commit()
    conexao.close()
    repos = FabricaRepositoriosSQLite(
        caminho, "YWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWE"
    ).criar()
    lidos = repos.eventos.listar_no_periodo(
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    assert lidos == (
        EventoAcesso(
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            AcaoAcesso.AUTENTICACAO,
            False,
            None,
        ),
    )


@pytest.mark.parametrize("trigger", ["IGNORE", "ABORT"])
def test_sqlite_recusa_evento_ignorado_ou_abortado(tmp_path, trigger):
    import sqlite3

    repos = FabricaRepositoriosSQLite(
        tmp_path / "integridade.sqlite", "YWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWE"
    ).criar()
    conexao = sqlite3.connect(tmp_path / "integridade.sqlite")
    expressao = (
        f"RAISE({trigger}, 'bloqueado')" if trigger == "ABORT" else "RAISE(IGNORE)"
    )
    conexao.execute(
        f"CREATE TRIGGER bloquear_evento BEFORE INSERT ON eventos_acesso BEGIN SELECT {expressao}; END"
    )
    conexao.commit()
    conexao.close()
    with pytest.raises(FalhaArmazenamento):
        repos.eventos.registrar_evento(
            evento(datetime(2026, 1, 1, tzinfo=timezone.utc), None)
        )


def test_sqlite_evento_aplica_foreign_key_na_familia_nova(tmp_path):
    repos = FabricaRepositoriosSQLite(
        tmp_path / "fk.sqlite", "YWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWE"
    ).criar()
    with pytest.raises(FalhaArmazenamento):
        repos.eventos.registrar_evento(
            evento(datetime(2026, 1, 1, tzinfo=timezone.utc), "id-inexistente")
        )


def deve_informar_falha_de_leitura_sem_recriar_banco_removido(tmp_path):
    caminho = tmp_path / "acessos.sqlite"
    repositorios = FabricaRepositoriosSQLite(caminho, None).criar()
    caminho.unlink()

    with pytest.raises(FalhaArmazenamento, match="falha no armazenamento"):
        repositorios.eventos.listar_no_periodo(
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 1, 2, tzinfo=timezone.utc),
        )

    assert not caminho.exists()


def test_fabrica_traduz_falha_ao_resolver_caminho(monkeypatch, tmp_path):
    from pathlib import Path

    def falhar(self):
        raise OSError("sem acesso")

    monkeypatch.setattr(Path, "absolute", falhar)
    with pytest.raises(FalhaArmazenamento, match="falha no armazenamento"):
        FabricaRepositoriosSQLite(tmp_path / "dados.sqlite", None)
