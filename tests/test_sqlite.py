import pytest

from qorc.business.control.usuarios import ControleUsuarios
from qorc.business.model.erros import FalhaArmazenamento, LoginDuplicado
from qorc.business.model.usuario import DadosCadastro, Papel, Usuario
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from qorc.infra.usuarios_sqlite import ColecaoUsuariosSQLite
from tests.apoio_usuarios import criar_contexto_administrativo


@pytest.fixture(params=["ram", "sqlite"])
def colecao(request, tmp_path):
    if request.param == "ram":
        return ColecaoUsuariosRAM()
    return ColecaoUsuariosSQLite(tmp_path / "usuarios.db")


def deve_implementar_contrato_de_cadastro_e_listagem(colecao):
    autenticacao, controle, token = criar_contexto_administrativo(colecao)

    controle.cadastrar(token, DadosCadastro("ana", "SenhaSegura1!"))
    usuarios = colecao.obter_todos()

    assert len(usuarios) == 2
    ana = colecao.buscar_por_login("ana")
    assert ana.papel.value == "USER"
    assert "SenhaSegura1!" not in ana.hash_senha


def deve_recusar_login_duplicado_na_sqlite(tmp_path):
    colecao = ColecaoUsuariosSQLite(tmp_path / "usuarios.db")
    _, controle, token = criar_contexto_administrativo(colecao)
    controle.cadastrar(token, DadosCadastro("ana", "SenhaSegura1!"))

    with pytest.raises(LoginDuplicado, match="login já está em uso"):
        controle.cadastrar(token, DadosCadastro("ana", "OutraSenha2@"))

    assert len(colecao.obter_todos()) == 2


def deve_recuperar_usuarios_ao_reabrir_banco(tmp_path):
    caminho = tmp_path / "usuarios.db"
    primeira = ColecaoUsuariosSQLite(caminho)
    _, controle, token = criar_contexto_administrativo(primeira)
    controle.cadastrar(token, DadosCadastro("ana", "SenhaSegura1!"))

    reaberta = ColecaoUsuariosSQLite(caminho)

    assert [usuario.login for usuario in reaberta.obter_todos()] == ["admin", "ana"]


def deve_preservar_contas_quando_trigger_aborta_gravacao(tmp_path):
    import sqlite3

    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    _, controle, token = criar_contexto_administrativo(colecao)
    with sqlite3.connect(caminho) as conexao:
        conexao.execute(
            "CREATE TRIGGER rejeita_bia BEFORE INSERT ON usuarios "
            "WHEN NEW.login = 'bia' BEGIN SELECT RAISE(ABORT, 'negado'); END"
        )

    with pytest.raises(FalhaArmazenamento):
        controle.cadastrar(token, DadosCadastro("bia", "OutraSenha2@"))

    usuarios = colecao.obter_todos()
    assert [usuario.login for usuario in usuarios] == ["admin"]


def deve_retornar_falha_de_leitura_sem_detalhes_sql(tmp_path):
    colecao = ColecaoUsuariosSQLite(tmp_path / "usuarios.db")
    colecao._caminho.unlink()

    with pytest.raises(FalhaArmazenamento) as erro:
        colecao.obter_todos()

    assert "usuarios.db" not in str(erro.value)
    assert "sqlite" not in str(erro.value).lower()


def deve_recusar_banco_removido_sem_cria_lo_novamente(tmp_path):
    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    caminho.unlink()

    with pytest.raises(FalhaArmazenamento):
        colecao.adicionar(Usuario("id", "ana", "hash", Papel.USER))

    assert not caminho.exists()


def deve_preservar_causa_na_falha_de_bootstrap_sqlite(tmp_path):
    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    caminho.unlink()
    usuarios = ControleUsuarios(colecao, lambda _token: None)

    with pytest.raises(FalhaArmazenamento) as erro:
        usuarios.inicializar_administrador(DadosCadastro("admin", "AdminSegura1!"))

    assert erro.value.__cause__ is not None
    assert not caminho.exists()


def deve_falhar_com_mensagem_segura_no_startup(monkeypatch, capsys, tmp_path):
    from qorc.ui import cli

    caminho = tmp_path / "inexistente" / "usuarios.db"

    resultado = cli.main(["--sqlite", str(caminho)])

    saida = capsys.readouterr().out
    assert resultado == 1
    assert "Não foi possível iniciar" in saida
    assert str(caminho) not in saida


def deve_continuar_menu_apos_falha_de_leitura(monkeypatch, capsys, tmp_path):
    from qorc.ui import cli

    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    criar_contexto_administrativo(colecao)
    botoes = iter(["2", "admin", "AdminSegura1!", "4", "0"])

    def entrada(_prompt=""):
        opcao = next(botoes)
        if opcao == "4":
            caminho.unlink()
        return opcao

    monkeypatch.setattr("builtins.input", entrada)
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": "AdminSegura1!")

    resultado = cli.main(["--sqlite", str(caminho)])

    saida = capsys.readouterr().out
    assert resultado == 0
    assert "Falha no armazenamento; operação não concluída." in saida
    assert str(caminho) not in saida
    assert "Traceback" not in saida


def deve_continuar_menu_apos_falha_de_gravacao(monkeypatch, capsys, tmp_path):
    import sqlite3

    from qorc.ui import cli

    caminho = tmp_path / "usuarios.db"
    colecao = ColecaoUsuariosSQLite(caminho)
    criar_contexto_administrativo(colecao)
    with sqlite3.connect(caminho) as conexao:
        conexao.execute(
            "CREATE TRIGGER rejeita_ana BEFORE INSERT ON usuarios "
            "BEGIN SELECT RAISE(ABORT, 'negado'); END"
        )
    respostas = iter(["2", "admin", "3", "ana", "", "4", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    senhas = iter(["AdminSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    resultado = cli.main(["--sqlite", str(caminho)])

    saida = capsys.readouterr().out
    assert resultado == 0
    assert saida.count("Falha no armazenamento; operação não concluída.") == 1
    assert "admin | ADMIN" in saida
    assert "SenhaSegura1!" not in saida
    assert "negado" not in saida


def deve_traduzir_falha_de_resolucao_do_caminho(tmp_path, monkeypatch):
    caminho = tmp_path / "usuarios.db"

    def falhar_resolucao(_caminho):
        raise FileNotFoundError("diretório de trabalho removido")

    monkeypatch.setattr("pathlib.Path.absolute", falhar_resolucao)

    with pytest.raises(FalhaArmazenamento) as erro:
        ColecaoUsuariosSQLite(caminho)

    assert isinstance(erro.value.__cause__, FileNotFoundError)
    assert "diretório de trabalho removido" not in str(erro.value)


def deve_traduzir_papel_persistido_invalido_com_causa(tmp_path):
    import sqlite3

    caminho = tmp_path / "usuarios.db"
    with sqlite3.connect(caminho) as conexao:
        conexao.execute(
            "CREATE TABLE usuarios (id TEXT, login TEXT, hash_senha TEXT, papel TEXT)"
        )
        conexao.execute("INSERT INTO usuarios VALUES ('id', 'ana', 'hash', 'ROOT')")
    colecao = ColecaoUsuariosSQLite(caminho)

    with pytest.raises(FalhaArmazenamento) as erro:
        colecao.obter_todos()

    assert isinstance(erro.value.__cause__, ValueError)
