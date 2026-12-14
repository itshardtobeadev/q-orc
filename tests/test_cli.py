import warnings
from getpass import GetPassWarning

from qorc.ui import cli


def deve_executar_fluxo_de_cadastro_listagem_e_saida(monkeypatch, capsys):
    respostas = iter(["1", "ana", "", "2", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": "SenhaSegura1!")

    cli.main([])

    saida = capsys.readouterr().out
    assert "Usuário cadastrado." in saida
    assert "ana | USER" in saida
    assert "SenhaSegura1!" not in saida
    assert "argon2" not in saida.lower()


def deve_recusar_cadastro_quando_getpass_faz_fallback_com_eco(monkeypatch, capsys):
    def getpass_com_fallback(_prompt=""):
        warnings.warn("fallback terminal", GetPassWarning)
        raise AssertionError("warnings.warn deveria interromper a leitura")

    monkeypatch.setattr(cli, "getpass", getpass_com_fallback)
    respostas = iter(["1", "ana", "", "2", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    cli.main([])

    saida = capsys.readouterr().out
    assert "cadastro recusado" in saida.lower()
    assert "Nenhum usuário cadastrado." in saida


def deve_recusar_cadastro_sem_traceback_quando_getpass_nao_decodifica(
    monkeypatch, capsys
):
    respostas = iter(["1", "ana", "", "2", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    def getpass_com_byte_invalido(_prompt=""):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr(cli, "getpass", getpass_com_byte_invalido)

    cli.main([])

    saida = capsys.readouterr().out
    assert "Entrada não suportada pelo terminal; cadastro recusado." in saida
    assert "Nenhum usuário cadastrado." in saida
    assert "Traceback" not in saida


def deve_encerrar_sem_traceback_quando_entrada_termina(monkeypatch, capsys):
    def fim_de_entrada(_prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", fim_de_entrada)

    cli.main([])

    saida = capsys.readouterr().out
    assert "Operação encerrada." in saida
    assert "Traceback" not in saida


def deve_exibir_diagnostico_tipado_sem_refletir_a_senha(monkeypatch, capsys):
    respostas = iter(["1", "ana²", "", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": "SenhaSegura1!")

    cli.main([])

    saida = capsys.readouterr().out
    assert "login não pode conter números" in saida
    assert "SenhaSegura1!" not in saida
