import pytest

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.model.credenciais import LoginInvalido
from qorc.business.model.erros import CredenciaisInvalidas, FalhaArmazenamento
from qorc.business.model.usuario import IdentidadeAutenticada, Papel, Usuario
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite


@pytest.fixture(params=["ram", "sqlite"])
def colecao(request, tmp_path):
    if request.param == "ram":
        return ColecaoUsuariosRAM()
    return ColecaoUsuariosSQLite(tmp_path / "usuarios.db")


def deve_verificar_credenciais_e_retornar_identidade_sem_credenciais(colecao):
    ControleUsuarios(colecao.obter_todos, colecao.adicionar).cadastrar(
        " José ", "SenhaSegura1!"
    )
    controle = ControleAutenticacao(colecao.buscar_por_login)

    identidade = controle.verificar_credenciais("Jose\u0301", "SenhaSegura1!")

    assert isinstance(identidade, IdentidadeAutenticada)
    assert (identidade.login, identidade.papel.value) == ("José", "USER")
    assert not hasattr(identidade, "hash_senha")
    assert "SenhaSegura1!" not in repr(identidade)
    assert "argon2" not in repr(identidade).lower()


def deve_rejeitar_login_inexistente_com_mensagem_generica(colecao):
    controle = ControleAutenticacao(colecao.buscar_por_login)

    with pytest.raises(CredenciaisInvalidas, match="^Login ou senha inválidos$"):
        controle.verificar_credenciais("inexistente", "SenhaSegura1!")


def deve_rejeitar_senha_incorreta_com_mensagem_generica(colecao):
    ControleUsuarios(colecao.obter_todos, colecao.adicionar).cadastrar(
        "ana", "SenhaSegura1!"
    )
    controle = ControleAutenticacao(colecao.buscar_por_login)

    with pytest.raises(CredenciaisInvalidas, match="^Login ou senha inválidos$"):
        controle.verificar_credenciais("ana", "SenhaErrada2@")


def deve_preservar_senha_original_na_verificacao(colecao):
    senha = " SenhaSegura1! "
    ControleUsuarios(colecao.obter_todos, colecao.adicionar).cadastrar("ana", senha)
    controle = ControleAutenticacao(colecao.buscar_por_login)

    assert controle.verificar_credenciais("ana", senha).login == "ana"


def deve_preservar_distincao_de_caixa_no_login(colecao):
    ControleUsuarios(colecao.obter_todos, colecao.adicionar).cadastrar(
        "Ana", "SenhaSegura1!"
    )
    controle = ControleAutenticacao(colecao.buscar_por_login)

    with pytest.raises(CredenciaisInvalidas):
        controle.verificar_credenciais("ana", "SenhaSegura1!")


def deve_recusar_surrogate_isolado_no_login_sem_diferenciar_backends(colecao):
    controle = ControleAutenticacao(colecao.buscar_por_login)

    with pytest.raises(CredenciaisInvalidas, match="^Login ou senha inválidos$"):
        controle.verificar_credenciais("ana\ud800", "SenhaSegura1!")


def deve_converter_login_surrogate_em_login_invalido(colecao):
    with pytest.raises(
        LoginInvalido, match="^login contém caracteres não suportados$"
    ) as erro:
        ControleUsuarios(colecao.obter_todos, colecao.adicionar).cadastrar(
            "ana\ud800", "SenhaSegura1!"
        )

    assert erro.value.__cause__ is None
    assert colecao.obter_todos() == ()


@pytest.mark.parametrize("senha", ["curta1A", "x" * 129])
def deve_rejeitar_tamanho_invalido_de_senha_sem_buscar(senha):
    def buscar(_login):
        pytest.fail("a busca não deve ocorrer para senha com tamanho inválido")

    controle = ControleAutenticacao(buscar)

    with pytest.raises(CredenciaisInvalidas, match="^Login ou senha inválidos$"):
        controle.verificar_credenciais("ana", senha)


def deve_rejeitar_hash_malformado_sem_expor_detalhes():
    colecao = ColecaoUsuariosRAM()
    colecao.adicionar(Usuario("id", "ana", "hash-invalido", Papel.USER))
    controle = ControleAutenticacao(colecao.buscar_por_login)

    with pytest.raises(CredenciaisInvalidas, match="^Login ou senha inválidos$"):
        controle.verificar_credenciais("ana", "SenhaSegura1!")


def deve_propagar_falha_de_armazenamento_sqlite(tmp_path):
    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    caminho.unlink()
    controle = ControleAutenticacao(colecao.buscar_por_login)

    with pytest.raises(FalhaArmazenamento):
        controle.verificar_credenciais("ana", "SenhaSegura1!")


def deve_buscar_usuario_ao_reabrir_sqlite(tmp_path):
    caminho = tmp_path / "usuarios.db"
    primeira = ColecaoUsuariosSQLite(caminho)
    ControleUsuarios(primeira.obter_todos, primeira.adicionar).cadastrar(
        "ana", "SenhaSegura1!"
    )
    reaberta = ColecaoUsuariosSQLite(caminho)

    identidade = ControleAutenticacao(reaberta.buscar_por_login).verificar_credenciais(
        "ana", "SenhaSegura1!"
    )

    assert identidade.login == "ana"
