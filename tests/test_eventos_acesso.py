import sqlite3
from datetime import UTC, datetime

import pytest
from argon2 import PasswordHasher

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.model.erros import (
    CredenciaisInvalidas,
    FalhaArmazenamento,
    SessaoNecessaria,
)
from qorc.business.model.evento_acesso import AcaoAcesso, EventoAcesso
from qorc.business.model.usuario import Papel, Usuario
from qorc.infra.eventos_ram import ColecaoEventosRAM
from qorc.infra.eventos_sqlite import ColecaoEventosSQLite
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite


@pytest.fixture(params=["ram", "sqlite"])
def repositorios_acesso(request, tmp_path):
    if request.param == "ram":
        eventos = ColecaoEventosRAM()
        colecao = ColecaoUsuariosRAM(eventos)
    else:
        caminho = tmp_path / "usuarios.db"
        eventos = ColecaoEventosSQLite(caminho)
        colecao = ColecaoUsuariosSQLite(caminho, eventos)
    colecao.inicializar_administrador(
        Usuario(
            "id-usuario-42",
            "admin",
            PasswordHasher().hash("AdminSegura1!"),
            Papel.ADMIN,
        )
    )
    return colecao, eventos


def listar_eventos(repositorio):
    return repositorio.listar_no_periodo(
        datetime.min.replace(tzinfo=UTC), datetime.max.replace(tzinfo=UTC)
    )


def buscar_eventos(colecao):
    with sqlite3.connect(colecao._caminho) as conexao:
        return tuple(
            EventoAcesso(
                datetime.fromisoformat(instante),
                AcaoAcesso(acao),
                bool(sucesso),
                usuario_id,
            )
            for instante, acao, sucesso, usuario_id in conexao.execute(
                "SELECT instante_utc, acao, sucesso, usuario_id "
                "FROM eventos_acesso ORDER BY rowid"
            )
        )


def deve_gravar_evento_utc_apos_autenticacao_bem_sucedida(repositorios_acesso):
    colecao, repositorio_eventos = repositorios_acesso
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )

    token = autenticacao.abrir_sessao("admin", "AdminSegura1!")

    eventos = listar_eventos(repositorio_eventos)
    assert token
    assert len(eventos) == 1
    assert eventos[0].acao is AcaoAcesso.AUTENTICACAO
    assert eventos[0].sucesso is True
    assert eventos[0].usuario_id == "id-usuario-42"
    assert eventos[0].instante_utc.tzinfo is UTC
    assert eventos[0].instante_utc.utcoffset().total_seconds() == 0
    assert "admin" not in repr(eventos[0])
    assert "AdminSegura1!" not in repr(eventos[0])
    assert "argon2" not in repr(eventos[0]).lower()
    assert token not in repr(eventos[0])


def deve_registrar_rejeicao_com_id_quando_senha_incorreta(repositorios_acesso):
    colecao, repositorio_eventos = repositorios_acesso
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )

    with pytest.raises(CredenciaisInvalidas, match="^Login ou senha inválidos$"):
        autenticacao.abrir_sessao("admin", "SenhaErrada2@")

    eventos = listar_eventos(repositorio_eventos)
    assert len(eventos) == 1
    assert eventos[0].sucesso is False
    assert eventos[0].usuario_id == "id-usuario-42"


def deve_registrar_rejeicao_sem_id_para_login_inexistente(repositorios_acesso):
    colecao, repositorio_eventos = repositorios_acesso
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )

    with pytest.raises(CredenciaisInvalidas):
        autenticacao.abrir_sessao("inexistente", "SenhaSegura1!")

    eventos = listar_eventos(repositorio_eventos)
    assert len(eventos) == 1
    assert eventos[0].sucesso is False
    assert eventos[0].usuario_id is None


def deve_registrar_rejeicao_sem_id_para_login_recusado_antes_da_busca(
    repositorios_acesso,
):
    colecao, repositorio_eventos = repositorios_acesso
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )

    with pytest.raises(CredenciaisInvalidas):
        autenticacao.abrir_sessao("admin2", "SenhaSegura1!")

    eventos = listar_eventos(repositorio_eventos)
    assert len(eventos) == 1
    assert eventos[0].usuario_id is None


def deve_manter_verificacao_de_credenciais_sem_registrar_evento(repositorios_acesso):
    colecao, repositorio_eventos = repositorios_acesso
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )

    autenticacao.verificar_credenciais("admin", "AdminSegura1!")

    assert listar_eventos(repositorio_eventos) == ()


def deve_nao_instalar_sessao_se_evento_nao_puder_ser_gravado(repositorios_acesso):
    colecao, repositorio_eventos = repositorios_acesso

    def falhar(_evento):
        raise FalhaArmazenamento("falha no armazenamento")

    autenticacao = ControleAutenticacao(colecao.buscar_por_login, falhar)

    with pytest.raises(FalhaArmazenamento):
        autenticacao.abrir_sessao("admin", "AdminSegura1!")
    with pytest.raises(SessaoNecessaria):
        autenticacao.exigir_administrador("token-nao-devolvido")


@pytest.mark.parametrize(
    ("acao_trigger", "tem_causa"), [("ABORT", True), ("IGNORE", False)]
)
def deve_rollback_de_evento_sqlite_falho_e_nao_instalar_sessao(
    tmp_path, acao_trigger, tem_causa
):
    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    colecao.inicializar_administrador(
        Usuario(
            "id-usuario-42",
            "admin",
            PasswordHasher().hash("AdminSegura1!"),
            Papel.ADMIN,
        )
    )
    evento_previo = EventoAcesso(
        datetime.now(UTC), AcaoAcesso.AUTENTICACAO, False, None
    )
    colecao.registrar_evento(evento_previo)
    raise_trigger = (
        "RAISE(IGNORE)" if acao_trigger == "IGNORE" else "RAISE(ABORT, 'negado')"
    )
    with sqlite3.connect(caminho) as conexao:
        conexao.execute(
            "CREATE TRIGGER rejeita_evento BEFORE INSERT ON eventos_acesso "
            f"BEGIN SELECT {raise_trigger}; END"
        )
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )

    with pytest.raises(FalhaArmazenamento) as erro:
        autenticacao.abrir_sessao("admin", "AdminSegura1!")

    assert (erro.value.__cause__ is not None) is tem_causa
    assert buscar_eventos(colecao) == (evento_previo,)
    with pytest.raises(SessaoNecessaria):
        autenticacao.exigir_administrador("token-nao-devolvido")


def deve_preservar_eventos_ao_reabrir_sqlite(tmp_path):
    caminho = tmp_path / "usuarios.db"
    primeira = ColecaoUsuariosSQLite(caminho)
    primeira.inicializar_administrador(
        Usuario(
            "id-usuario-42",
            "admin",
            PasswordHasher().hash("AdminSegura1!"),
            Papel.ADMIN,
        )
    )
    ControleAutenticacao(
        primeira.buscar_por_login, primeira.registrar_evento
    ).abrir_sessao("admin", "AdminSegura1!")

    reaberta = ColecaoUsuariosSQLite(caminho)

    assert len(buscar_eventos(reaberta)) == 1
    assert reaberta.buscar_por_login("admin").id == "id-usuario-42"


def deve_aplicar_foreign_key_ao_registrar_evento_sqlite(tmp_path):
    colecao = ColecaoUsuariosSQLite(tmp_path / "usuarios.db")
    evento = EventoAcesso(
        datetime.now(UTC), AcaoAcesso.AUTENTICACAO, True, "inexistente"
    )

    with pytest.raises(FalhaArmazenamento):
        colecao.registrar_evento(evento)

    assert buscar_eventos(colecao) == ()


def deve_preservar_falha_de_busca_sem_fingir_tentativa():
    eventos = []

    def falhar_busca(_login):
        raise FalhaArmazenamento("falha no armazenamento")

    autenticacao = ControleAutenticacao(falhar_busca, eventos.append)

    with pytest.raises(FalhaArmazenamento):
        autenticacao.abrir_sessao("admin", "AdminSegura1!")

    assert eventos == []
