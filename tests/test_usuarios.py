from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError

import pytest
from argon2 import PasswordHasher, extract_parameters
from argon2.low_level import Type

from qorc.business.model.credenciais import LoginInvalido, SenhaInvalida
from qorc.business.model.usuario import Papel, Usuario
from qorc.infra.usuarios_ram import ColecaoUsuariosRAM
from tests.apoio_usuarios import ControleUsuariosDeTeste


def criar_controle(colecao=None):
    colecao = colecao or ColecaoUsuariosRAM()
    return ControleUsuariosDeTeste(colecao), colecao


def deve_cadastrar_usuario_com_login_tratado_e_papel():
    controle, colecao = criar_controle()

    retorno = controle.cadastrar("  Jose\u0301  ", "SenhaSegura1!", Papel.ADMIN)

    assert retorno is None
    assert colecao.buscar_por_login("José").papel is Papel.ADMIN


def deve_recusar_login_duplicado_apos_trim_e_normalizacao():
    controle, colecao = criar_controle()
    controle.cadastrar("José", "SenhaSegura1!")

    with pytest.raises(ValueError, match="já está em uso"):
        controle.cadastrar(" Jose\u0301 ", "OutraSenha2@")

    assert len(colecao.obter_todos()) == 2


def deve_permitir_login_com_diferenca_de_maiusculas():
    controle, colecao = criar_controle()
    controle.cadastrar("ana", "SenhaSegura1!")

    controle.cadastrar("Ana", "OutraSenha2@")

    assert len(colecao.obter_todos()) == 3


def deve_rejeitar_campos_obrigatorios_vazios():
    controle, colecao = criar_controle()

    with pytest.raises(LoginInvalido, match="login é obrigatório"):
        controle.cadastrar("  ", "SenhaSegura1!")

    assert [usuario.login for usuario in colecao.obter_todos()] == ["admin"]


def deve_rejeitar_senha_vazia():
    controle, colecao = criar_controle()

    with pytest.raises(SenhaInvalida, match="senha é obrigatória"):
        controle.cadastrar("ana", "")

    assert [usuario.login for usuario in colecao.obter_todos()] == ["admin"]


def deve_rejeitar_senha_igual_ao_login_em_nfc():
    controle, colecao = criar_controle()

    with pytest.raises(SenhaInvalida, match="senha deve ser diferente do login"):
        controle.cadastrar("Ábcdef!G", "A\u0301bcdef!G")

    assert [usuario.login for usuario in colecao.obter_todos()] == ["admin"]


def deve_rejeitar_papel_invalido():
    controle, colecao = criar_controle()

    with pytest.raises(ValueError, match="papel inválido"):
        controle.cadastrar("ana", "SenhaSegura1!", "ROOT")

    assert [usuario.login for usuario in colecao.obter_todos()] == ["admin"]


def deve_listar_apenas_resumos_sem_credenciais():
    controle, colecao = criar_controle()
    controle.cadastrar("ana", "SenhaSegura1!")

    resumos = controle.listar()

    assert [(resumo.login, resumo.papel) for resumo in resumos] == [
        ("admin", Papel.ADMIN),
        ("ana", Papel.USER),
    ]
    assert not hasattr(resumos[0], "hash_senha")
    assert "SenhaSegura1!" not in repr(resumos)
    assert "argon2" not in repr(resumos).lower()
    with pytest.raises((FrozenInstanceError, AttributeError)):
        resumos[0].login = "outra"
    assert len(colecao.obter_todos()) == 2


def deve_listar_somente_admin_apos_bootstrap():
    controle, _ = criar_controle()

    assert [resumo.login for resumo in controle.listar()] == ["admin"]


def deve_manter_colecoes_ram_isoladas_por_instancia():
    primeiro, _ = criar_controle()
    segundo, _ = criar_controle()
    primeiro.cadastrar("ana", "SenhaSegura1!")

    assert [resumo.login for resumo in segundo.listar()] == ["admin"]


def deve_armazenar_hash_argon2id_com_salt_individual():
    controle, colecao = criar_controle()
    controle.cadastrar("ana", "SenhaSegura1!")
    controle.cadastrar("bia", "SenhaSegura1!")
    usuarios = colecao.obter_todos()

    parametros = [extract_parameters(usuario.hash_senha) for usuario in usuarios]
    salts = [usuario.hash_senha.split("$")[4] for usuario in usuarios]

    assert all(parametro.type is Type.ID for parametro in parametros)
    assert all("SenhaSegura1!" not in usuario.hash_senha for usuario in usuarios)
    assert len(set(salts)) == 3
    assert "hash_senha" not in repr(usuarios)


def deve_manter_entidade_usuario_imutavel():
    usuario = Usuario("id", "ana", "hash-opaco", Papel.USER)

    with pytest.raises(FrozenInstanceError):
        usuario.login = "bia"


def deve_preservar_unicidade_com_controles_concorrentes():
    colecao = ColecaoUsuariosRAM()
    controles = [ControleUsuariosDeTeste(colecao) for _ in range(8)]

    def tentar_cadastrar(controle):
        try:
            controle.cadastrar("ana", "SenhaSegura1!")
        except ValueError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=len(controles)) as executor:
        resultados = list(executor.map(tentar_cadastrar, controles))

    assert sum(resultados) == 1
    assert len(colecao.obter_todos()) == 2


def deve_recusar_login_com_13_codepoints():
    controle, _ = criar_controle()

    with pytest.raises(LoginInvalido, match="entre 1 e 12"):
        controle.cadastrar("abcdefghijklM", "SenhaSegura1!")


def deve_aceitar_login_com_12_codepoints():
    controle, colecao = criar_controle()

    controle.cadastrar("abcdefghijkl", "SenhaSegura1!")

    assert colecao.buscar_por_login("abcdefghijkl").login == "abcdefghijkl"


def deve_recusar_numeral_unicode_no_login():
    controle, _ = criar_controle()

    with pytest.raises(LoginInvalido, match="não pode conter números"):
        controle.cadastrar("ana²", "SenhaSegura1!")


def deve_recusar_senha_com_7_codepoints():
    controle, _ = criar_controle()

    with pytest.raises(SenhaInvalida, match="pelo menos 8"):
        controle.cadastrar("ana", "Aa1!xyz")


def deve_recusar_senha_com_129_codepoints():
    controle, _ = criar_controle()

    with pytest.raises(SenhaInvalida, match="limite de 128"):
        controle.cadastrar("ana", "Aa1!" + "x" * 125)


def deve_recusar_senha_com_menos_de_3_grupos():
    controle, _ = criar_controle()

    with pytest.raises(SenhaInvalida, match="três tipos"):
        controle.cadastrar("ana", "AaBCxyzΩ")


def deve_recusar_simbolo_fora_da_lista():
    controle, _ = criar_controle()

    with pytest.raises(SenhaInvalida, match="três tipos"):
        controle.cadastrar("ana", "AaBCxyz?")


def deve_aceitar_senha_no_limite_minimo():
    controle, colecao = criar_controle()

    controle.cadastrar("ana", "Aa١bcdef")

    assert len(colecao.obter_todos()) == 2


def deve_aceitar_senha_com_128_codepoints():
    controle, colecao = criar_controle()

    controle.cadastrar("ana", "Aa1!" + "x" * 124)

    assert len(colecao.obter_todos()) == 2


def deve_preservar_senha_original_no_hash():
    controle, colecao = criar_controle()
    senha = " A\u0301a1!bcde "

    controle.cadastrar("ana", senha)

    assert PasswordHasher().verify(colecao.buscar_por_login("ana").hash_senha, senha)


def deve_recusar_surrogate_isolado_sem_expor_senha():
    controle, colecao = criar_controle()
    senha = "Aa1!bcd\ud800"

    with pytest.raises(SenhaInvalida, match="caracteres não suportados") as erro:
        controle.cadastrar("ana", senha)

    assert senha not in str(erro.value)
    assert [usuario.login for usuario in colecao.obter_todos()] == ["admin"]
