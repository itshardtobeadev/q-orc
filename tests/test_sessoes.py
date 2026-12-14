import pytest
from argon2 import PasswordHasher

from qorc.business.control.autenticacao import ControleAutenticacao
from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.model.erros import (
    CredenciaisInvalidas,
    InicializacaoRecusada,
    PermissaoNegada,
    SessaoNecessaria,
)
from qorc.business.model.usuario import (
    DadosCadastro,
    Papel,
    Usuario,
)
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite


@pytest.fixture(params=["ram", "sqlite"])
def colecao(request, tmp_path):
    if request.param == "ram":
        return ColecaoUsuariosRAM()
    return ColecaoUsuariosSQLite(tmp_path / "usuarios.db")


def criar_controles(colecao):
    autenticacao = ControleAutenticacao(
        colecao.buscar_por_login, colecao.registrar_evento
    )
    usuarios = ControleUsuarios(colecao, autenticacao.exigir_administrador)
    return autenticacao, usuarios


def deve_bootstrap_admin_e_cadastrar_com_sessao(colecao):
    autenticacao, usuarios = criar_controles(colecao)
    usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))
    token = autenticacao.abrir_sessao("admin", "AdminSegura1!")

    usuarios.cadastrar(token, DadosCadastro("ana", "SenhaSegura1!"))

    assert [resumo.login for resumo in usuarios.listar(token)] == ["admin", "ana"]


def deve_recusar_operacao_sem_sessao(colecao):
    autenticacao, usuarios = criar_controles(colecao)

    with pytest.raises(SessaoNecessaria):
        usuarios.listar("token-forjado")


@pytest.mark.parametrize("token", [None, [], {}])
def deve_recusar_tokens_de_tipo_invalido_sem_operar(token, colecao):
    _, usuarios = criar_controles(colecao)

    with pytest.raises(SessaoNecessaria):
        usuarios.listar(token)
    with pytest.raises(SessaoNecessaria):
        usuarios.cadastrar(token, DadosCadastro("ana", "SenhaSegura1!"))
    assert colecao.obter_todos() == ()


def deve_recusar_user_em_operacao_administrativa(colecao):
    autenticacao, usuarios = criar_controles(colecao)
    usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))
    token_admin = autenticacao.abrir_sessao("admin", "AdminSegura1!")
    usuarios.cadastrar(token_admin, DadosCadastro("ana", "SenhaSegura1!"))
    token_user = autenticacao.abrir_sessao("ana", "SenhaSegura1!")

    with pytest.raises(PermissaoNegada):
        usuarios.listar(token_user)
    with pytest.raises(PermissaoNegada):
        usuarios.cadastrar(token_user, DadosCadastro("bia", "OutraSenha2@"))


def deve_revogar_token_ao_encerrar_sessao(colecao):
    autenticacao, usuarios = criar_controles(colecao)
    usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))
    token = autenticacao.abrir_sessao("admin", "AdminSegura1!")
    autenticacao.encerrar_sessao(token)

    with pytest.raises(SessaoNecessaria):
        usuarios.listar(token)


def deve_recusar_encerrar_token_desconhecido(colecao):
    autenticacao, _ = criar_controles(colecao)

    with pytest.raises(SessaoNecessaria):
        autenticacao.encerrar_sessao("token-forjado")


def deve_manter_sessoes_isoladas_por_controle(colecao):
    usuarios = ControleUsuarios(colecao, lambda _token: None)
    usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))
    primeira = ControleAutenticacao(colecao.buscar_por_login, colecao.registrar_evento)
    segunda = ControleAutenticacao(colecao.buscar_por_login, colecao.registrar_evento)
    token = primeira.abrir_sessao("admin", "AdminSegura1!")

    with pytest.raises(SessaoNecessaria):
        segunda.exigir_administrador(token)


def deve_invalidar_sessao_se_conta_sumir_ou_trocar_id():
    usuario = Usuario(
        "id-original", "admin", PasswordHasher().hash("AdminSegura1!"), Papel.ADMIN
    )
    estado = {"usuario": usuario}
    autenticacao = ControleAutenticacao(
        lambda _login: estado["usuario"], lambda _evento: None
    )
    token = autenticacao.abrir_sessao("admin", "AdminSegura1!")
    estado["usuario"] = Usuario("id-novo", "admin", "hash", Papel.ADMIN)

    with pytest.raises(SessaoNecessaria):
        autenticacao.exigir_administrador(token)
    with pytest.raises(SessaoNecessaria):
        autenticacao.exigir_administrador(token)


def deve_recusar_bootstrap_em_armazenamento_nao_vazio(colecao):
    autenticacao, usuarios = criar_controles(colecao)
    usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))

    with pytest.raises(InicializacaoRecusada):
        usuarios.inicializar_administrador(DadosCadastro("outro", "OutraSenha2@"))

    assert [usuario.login for usuario in colecao.obter_todos()] == ["admin"]


def deve_recusar_bootstrap_se_armazenamento_contem_somente_user(colecao):
    colecao.adicionar(Usuario("user-id", "usuario", "hash", Papel.USER))
    _, usuarios = criar_controles(colecao)

    with pytest.raises(InicializacaoRecusada):
        usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))

    assert [usuario.papel for usuario in colecao.obter_todos()] == [Papel.USER]


def deve_rejeitar_credenciais_invalidas_sem_criar_sessao(colecao):
    autenticacao, usuarios = criar_controles(colecao)
    usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))

    with pytest.raises(CredenciaisInvalidas):
        autenticacao.abrir_sessao("admin", "SenhaErrada2@")


@pytest.mark.parametrize("token", [None, [], {}])
def deve_recusar_encerrar_token_de_tipo_invalido(token, colecao):
    autenticacao, _ = criar_controles(colecao)

    with pytest.raises(SessaoNecessaria):
        autenticacao.encerrar_sessao(token)


def deve_impedir_dois_bootstraps_concorrentes(colecao):
    from concurrent.futures import ThreadPoolExecutor

    _, usuarios = criar_controles(colecao)

    def bootstrap(login):
        try:
            usuarios.inicializar_administrador(DadosCadastro(login, "AdminSegura1!"))
            return True
        except InicializacaoRecusada:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(bootstrap, ["adminx", "adminy"]))

    assert sum(resultados) == 1
    assert len(colecao.obter_todos()) == 1
