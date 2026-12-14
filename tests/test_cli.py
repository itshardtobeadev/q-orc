import warnings
from getpass import GetPassWarning

from qorc.business.model.erros import FalhaArmazenamento, SessaoNecessaria
from qorc.ui import cli


def deve_inicializar_admin_autenticar_listar_e_sair(monkeypatch, capsys):
    respostas = iter(["1", "ana", "2", "ana", "4", "0"])
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    assert cli.main([]) == 0

    saida = capsys.readouterr().out
    assert "Administrador inicializado." in saida
    assert "Sessão iniciada." in saida
    assert "ana | ADMIN" in saida
    assert "Até logo." in saida
    assert "SenhaSegura1!" not in saida
    assert "argon2" not in saida.lower()


def deve_rejeitar_credenciais_com_mensagem_generica(monkeypatch, capsys):
    respostas = iter(["2", "inexistente", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": "SenhaSegura1!")

    cli.main([])

    saida = capsys.readouterr().out
    assert "Login ou senha inválidos." in saida
    assert "inexistente" not in saida
    assert "SenhaSegura1!" not in saida


def deve_recusar_cadastro_sem_sessao_antes_de_pedir_senha(monkeypatch, capsys):
    respostas = iter(["3", "ana", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    def senha_nao_deve_ser_solicitada(_prompt=""):
        raise AssertionError("não deve solicitar senha sem sessão administrativa")

    monkeypatch.setattr(cli, "getpass", senha_nao_deve_ser_solicitada)
    cli.main([])

    saida = capsys.readouterr().out
    assert "autenticação" in saida.lower()
    assert "Usuário cadastrado." not in saida


def deve_recusar_cadastro_de_usuario_comum(monkeypatch, capsys):
    respostas = iter(
        ["1", "ana", "2", "ana", "3", "bia", "USER", "5", "2", "bia", "4", "3", "0"]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!", "OutraSenha2!", "OutraSenha2!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "restrita a administradores" in saida.lower()
    assert saida.count("Usuário cadastrado.") == 1
    assert "bia | USER" not in saida
    assert "OutraSenha2!" not in saida


def deve_impedir_novo_login_com_sessao_ativa(monkeypatch, capsys):
    respostas = iter(["1", "ana", "2", "ana", "2", "0"])
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "Encerre a sessão atual antes de entrar novamente." in saida
    assert saida.count("Sessão iniciada.") == 1


def deve_recusar_logout_sem_sessao_e_continuar(monkeypatch, capsys):
    respostas = iter(["5", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "Autenticação necessária." in saida
    assert "Até logo." in saida


def deve_recusar_senha_sem_eco_no_login_e_cadastro(monkeypatch, capsys):
    respostas = iter(["1", "ana", "2", "ana", "3", "", "0", "0"])
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    contador = 0

    def getpass_com_falha(_prompt=""):
        nonlocal contador
        contador += 1
        if contador <= 2:
            return next(senhas)
        warnings.warn("fallback terminal", GetPassWarning)
        raise AssertionError("warnings.warn deveria interromper a leitura")

    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", getpass_com_falha)
    cli.main([])

    saida = capsys.readouterr().out
    assert "Entrada de senha sem eco indisponível; operação recusada." in saida
    assert "Até logo." in saida


def deve_recusar_senha_sem_eco_no_login(monkeypatch, capsys):
    respostas = iter(["2", "ana", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    def getpass_com_fallback(_prompt=""):
        warnings.warn("fallback terminal", GetPassWarning)
        raise AssertionError("warnings.warn deveria interromper a leitura")

    monkeypatch.setattr(cli, "getpass", getpass_com_fallback)
    cli.main([])

    saida = capsys.readouterr().out
    assert "Entrada de senha sem eco indisponível; operação recusada." in saida
    assert "Até logo." in saida


def deve_mostrar_falha_de_armazenamento_e_continuar(monkeypatch, capsys):
    respostas = iter(["1", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    def inicializacao_com_falha(_controle):
        raise FalhaArmazenamento("indisponível")

    monkeypatch.setattr(cli, "_inicializar_administrador", inicializacao_com_falha)
    cli.main([])

    saida = capsys.readouterr().out
    assert "Falha no armazenamento; operação não concluída." in saida
    assert "Até logo." in saida


def deve_ignorar_sessao_revogada_antes_do_encerramento(monkeypatch, capsys):
    class Autenticacao:
        def encerrar_sessao(self, _token):
            raise SessaoNecessaria("sessão necessária")

    respostas = iter(["2", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "_entrar", lambda _auth: "token-revogado")

    cli._executar_menu(Autenticacao(), object())

    assert "Até logo." in capsys.readouterr().out


def deve_recusar_inicio_quando_sqlite_falha(monkeypatch, capsys):
    def armazenamento_com_falha(_caminho):
        raise FalhaArmazenamento("indisponível")

    monkeypatch.setattr(cli, "ColecaoUsuariosSQLite", armazenamento_com_falha)
    assert cli.main(["--sqlite", "banco.db"]) == 1
    assert (
        "Não foi possível iniciar o armazenamento selecionado."
        in capsys.readouterr().out
    )


def deve_tratar_cadastro_duplicado_login_e_papel_invalidos(monkeypatch, capsys):
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "3",
            "ana",
            "USER",
            "3",
            "ana²",
            "USER",
            "3",
            "bia",
            "ROOT",
            "0",
        ]
    )
    senhas = iter(
        [
            "SenhaSegura1!",
            "SenhaSegura1!",
            "OutraSenha2!",
            "OutraSenha2!",
            "OutraSenha2!",
        ]
    )
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "login já está em uso" in saida
    assert "login não pode conter números" in saida
    assert "papel inválido; use ADMIN ou USER" in saida


def deve_encerrar_sessao_e_exigir_novo_login(monkeypatch, capsys):
    respostas = iter(["1", "ana", "2", "ana", "5", "4", "0"])
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "Sessão encerrada." in saida
    assert "autenticação" in saida.lower()
    assert "ana | ADMIN" not in saida


def deve_recusar_bootstrap_repetido_e_preservar_conta(monkeypatch, capsys):
    respostas = iter(["1", "ana", "1", "bia", "0"])
    senhas = iter(["SenhaSegura1!", "OutraSenha2!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "Administrador inicializado." in saida
    assert "inicialização recusada" in saida.lower()
    assert "OutraSenha2!" not in saida


def deve_exibir_diagnostico_tipado_sem_refletir_a_senha(monkeypatch, capsys):
    respostas = iter(["1", "ana²", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": "SenhaSegura1!")

    cli.main([])

    saida = capsys.readouterr().out
    assert "login não pode conter números" in saida
    assert "SenhaSegura1!" not in saida


def deve_recusar_cadastro_quando_getpass_faz_fallback_com_eco(monkeypatch, capsys):
    def getpass_com_fallback(_prompt=""):
        warnings.warn("fallback terminal", GetPassWarning)
        raise AssertionError("warnings.warn deveria interromper a leitura")

    monkeypatch.setattr(cli, "getpass", getpass_com_fallback)
    respostas = iter(["1", "ana", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    cli.main([])

    saida = capsys.readouterr().out
    assert "Entrada de senha sem eco indisponível; operação recusada." in saida


def deve_recusar_cadastro_sem_traceback_quando_getpass_nao_decodifica(
    monkeypatch, capsys
):
    respostas = iter(["1", "ana", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    def getpass_com_byte_invalido(_prompt=""):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr(cli, "getpass", getpass_com_byte_invalido)
    cli.main([])

    saida = capsys.readouterr().out
    assert "Entrada não suportada pelo terminal; operação recusada." in saida
    assert "Traceback" not in saida


def deve_encerrar_sem_traceback_quando_entrada_termina(monkeypatch, capsys):
    def fim_de_entrada(_prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", fim_de_entrada)
    assert cli.main([]) == 0

    saida = capsys.readouterr().out
    assert "Operação encerrada." in saida
    assert "Traceback" not in saida
