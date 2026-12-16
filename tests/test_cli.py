import warnings
from getpass import GetPassWarning
from uuid import UUID

from qorc.business.model import workflow as modelo_workflow
from qorc.business.model.erros import FalhaArmazenamento, SessaoNecessaria
from qorc.business.model.workflow import (
    ConflitoVersaoWorkflow,
    WorkflowIndisponivel,
)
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

    cli._executar_menu(Autenticacao())

    assert "Até logo." in capsys.readouterr().out


def deve_recusar_inicio_quando_sqlite_falha(monkeypatch, capsys):
    def armazenamento_com_falha(_caminho, _chave=None):
        raise FalhaArmazenamento("indisponível")

    monkeypatch.setattr(cli, "FabricaRepositoriosSQLite", armazenamento_com_falha)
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


def deve_integrar_crud_workflow_ram_com_json_e_versao(monkeypatch, capsys, tmp_path):
    workflow_id = "12345678-1234-5678-1234-567812345678"
    monkeypatch.setattr(
        modelo_workflow, "uuid4", lambda: UUID("12345678-1234-5678-1234-567812345678")
    )
    definicao = tmp_path / "workflow.json"
    definicao.write_text(
        '{"nome":"Bell\\u001b[31m","descricao":"descrição",'
        '"tarefas":[{"id":"bell","programa_openqasm":"OPENQASM 3;\\n",'
        '"shots":32,"dependencias":[]}]}'
    )
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "6",
            str(definicao),
            "7",
            "8",
            workflow_id,
            "9",
            workflow_id,
            "1",
            str(definicao),
            "8",
            workflow_id,
            "10",
            workflow_id,
            "2",
            "11",
            "0",
        ]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert f"Workflow criado: {workflow_id}" in saida
    assert '"nome": "Bell\\u001b[31m"' in saida
    assert "Workflow atualizado: versão 2." in saida
    assert "Workflow excluído." in saida
    assert "Workflows: 0" in saida
    assert "\x1b" not in saida
    assert "descri\\u00e7\\u00e3o" in saida


def deve_validar_sessao_antes_de_solicitar_caminho(monkeypatch, capsys):
    respostas = iter(["6", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    def nao_deve_abrir_arquivo(_caminho):
        raise AssertionError("sem sessão não pode ler JSON")

    monkeypatch.setattr(cli, "_ler_definicao_json", nao_deve_abrir_arquivo)
    cli.main([])

    saida = capsys.readouterr().out
    assert "Autenticação necessária." in saida
    assert "Entrada inválida; operação de workflow" not in saida


def deve_recusar_arquivo_json_invalido_sem_expor_detalhes(
    monkeypatch, capsys, tmp_path
):
    caminho = tmp_path / "invalido.json"
    caminho.write_text("{ segredo")
    respostas = iter(["1", "ana", "2", "ana", "6", str(caminho), "0"])
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))

    cli.main([])

    saida = capsys.readouterr().out
    assert "Entrada inválida; operação de workflow não concluída." in saida
    assert "segredo" not in saida


def deve_exibir_erros_de_versao_e_workflow_ausente(monkeypatch, capsys, tmp_path):
    class Fachada:
        def exigir_identidade(self, _token):
            return object()

        def atualizar_workflow(self, *_args):
            raise ConflitoVersaoWorkflow("mensagem interna")

        def consultar_workflow(self, *_args):
            raise WorkflowIndisponivel("mensagem interna")

    definicao = tmp_path / "válida.json"
    definicao.write_text(
        '{"nome":"N","tarefas":[{"id":"t","programa_openqasm":"q","shots":1}]}'
    )
    respostas = iter(["id-1", "1", str(definicao), "id-404"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    cli._operar_workflow(Fachada(), "token", "9")
    cli._operar_workflow(Fachada(), "token", "8")

    saida = capsys.readouterr().out
    assert "Conflito de versão; workflow não foi alterado." in saida
    assert "Workflow indisponível." in saida
    assert "mensagem interna" not in saida


def deve_recusar_variacoes_invalidas_de_json_e_versao(monkeypatch, capsys, tmp_path):
    class Fachada:
        def exigir_identidade(self, _token):
            return object()

    conteudos = [
        '{"nome":"N","tarefas":[],"campo":"extra"}',
        '{"nome":"N","tarefas":"inválidas"}',
        '{"nome":"N","tarefas":[{"id":"t","programa_openqasm":"q",'
        '"shots":1,"desconhecido":true}]}',
        '{"nome":"N","tarefas":[]}',
    ]
    caminhos = []
    for indice, conteudo in enumerate(conteudos):
        caminho = tmp_path / f"invalido-{indice}.json"
        caminho.write_text(conteudo)
        caminhos.append(str(caminho))
    respostas = iter([*caminhos, "id-1", "não-é-número"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))

    for caminho in caminhos:
        cli._operar_workflow(Fachada(), "token", "6")
    cli._operar_workflow(Fachada(), "token", "9")

    saida = capsys.readouterr().out
    assert "Workflow inválido: workflow deve conter tarefas." in saida
    assert saida.count("Entrada inválida; operação de workflow não concluída.") == 4


def deve_exportar_relatorio_html_com_cli_real(monkeypatch, capsys, tmp_path):
    destino = tmp_path / "acessos.html"
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "12",
            "2000-01-01",
            "2100-01-01",
            "html",
            str(destino),
            "0",
        ]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))
    assert cli.main([]) == 0
    assert "Relatório salvo" in capsys.readouterr().out
    assert "Autenticações aceitas" in destino.read_text(encoding="utf-8")


def deve_exibir_diagnostico_de_relatorio_com_verbose(monkeypatch, capsys, tmp_path):
    destino = tmp_path / "verbose.html"
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "12",
            "2000-01-01",
            "2100-01-01",
            "html",
            str(destino),
            "0",
        ]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))
    assert cli.main(["--verbose"]) == 0
    assert "Relatório de acessos gerado" in capsys.readouterr().err


def deve_recusar_relatorio_sem_permissao_antes_dos_prompts(monkeypatch, capsys):
    respostas = iter(["12", "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    cli.main([])
    saida = capsys.readouterr().out
    assert "Autenticação necessária." in saida
    assert "Data inicial" not in saida


def deve_impedir_sobrescrita_de_relatorio(monkeypatch, capsys, tmp_path):
    destino = tmp_path / "existente.html"
    destino.write_bytes(b"original")
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "12",
            "2000-01-01",
            "2100-01-01",
            "html",
            str(destino),
            "0",
        ]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))
    cli.main([])
    assert destino.read_bytes() == b"original"
    assert "Relatório não gerado" in capsys.readouterr().out


def deve_tratar_falha_de_io_sem_arquivo_parcial(monkeypatch, capsys, tmp_path):
    destino = tmp_path / "inexistente" / "relatorio.html"
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "12",
            "2000-01-01",
            "2100-01-01",
            "html",
            str(destino),
            "0",
        ]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))
    cli.main([])
    assert not destino.parent.exists()
    assert "Relatório não gerado" in capsys.readouterr().out


def deve_recusar_datas_fora_do_formato_iso_ou_periodo_invalido(monkeypatch, capsys):
    class Fachada:
        def exigir_administrador(self, _token):
            return None

        def gerar_relatorio(self, *_args):
            raise AssertionError("não deve gerar com entrada inválida")

    for entrada in (
        ["20260101", "2026-01-02"],
        ["2026-02-02", "2026-01-01"],
    ):
        respostas = iter(entrada)
        monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
        cli._gerar_relatorio(Fachada(), "token")

    saida = capsys.readouterr().out
    assert saida.count("Relatório não gerado") == 2


def deve_recusar_formato_desconhecido(monkeypatch, capsys):
    class Fachada:
        def exigir_administrador(self, _token):
            return None

        def gerar_relatorio(self, *_args):
            raise AssertionError("não deve gerar formato desconhecido")

    respostas = iter(["2026-01-01", "2026-02-01", "docx"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    cli._gerar_relatorio(Fachada(), "token")
    assert "Relatório não gerado" in capsys.readouterr().out


def deve_desfazer_atualizacao_pela_cli_com_controle_real(monkeypatch, capsys, tmp_path):
    import json

    workflow_id = "00000000-0000-0000-0000-000000000001"
    monkeypatch.setattr(modelo_workflow, "uuid4", lambda: UUID(workflow_id))

    inicial = tmp_path / "inicial.json"
    alterada = tmp_path / "alterada.json"
    inicial.write_text(
        json.dumps(
            {
                "nome": "original",
                "tarefas": [
                    {"id": "t", "programa_openqasm": "OPENQASM 3;", "shots": 1}
                ],
            }
        )
    )
    alterada.write_text(
        json.dumps(
            {
                "nome": "modificado",
                "tarefas": [
                    {"id": "t", "programa_openqasm": "OPENQASM 3;", "shots": 2}
                ],
            }
        )
    )
    respostas = iter(
        [
            "1",
            "ana",
            "2",
            "ana",
            "6",
            str(inicial),
            "9",
            workflow_id,
            "1",
            str(alterada),
            "13",
            workflow_id,
            "2",
            "8",
            workflow_id,
            "0",
        ]
    )
    senhas = iter(["SenhaSegura1!", "SenhaSegura1!"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    monkeypatch.setattr(cli, "getpass", lambda _prompt="": next(senhas))
    cli.main([])
    saida = capsys.readouterr().out
    assert "Workflow restaurado: versão 3." in saida
    assert '"nome": "original"' in saida


def deve_tratar_workflow_sem_memento_e_sessao_ausente(monkeypatch, capsys):
    from qorc.business.model.erros import SessaoNecessaria
    from qorc.business.model.workflow import SemMementoWorkflow

    class Fachada:
        def exigir_identidade(self, _token):
            self.chamou = True

        def desfazer_atualizacao_workflow(self, *_args):
            raise SemMementoWorkflow("sem definição anterior")

    fachada = Fachada()
    respostas = iter(["id", "1"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(respostas))
    cli._operar_workflow(fachada, "token", "13")
    assert "Não há definição anterior" in capsys.readouterr().out

    class SemSessao:
        def exigir_identidade(self, _token):
            raise SessaoNecessaria()

    monkeypatch.setattr(
        "builtins.input",
        lambda _prompt="": (_ for _ in ()).throw(AssertionError("sem prompts")),
    )
    try:
        cli._operar_workflow(SemSessao(), None, "13")
    except SessaoNecessaria:
        pass
