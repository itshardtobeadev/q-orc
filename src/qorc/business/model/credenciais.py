"""Erros tipados para dados de credenciais inválidos."""

from unicodedata import normalize


def normalizar_login(login):
    if not isinstance(login, str) or not login.strip():
        raise LoginInvalido("login é obrigatório")

    login_tratado = normalize("NFC", login.strip())
    try:
        login_tratado.encode("utf-8")
    except UnicodeEncodeError:
        raise LoginInvalido("login contém caracteres não suportados") from None
    if len(login_tratado) > 12:
        raise LoginInvalido("login deve ter entre 1 e 12 caracteres")
    if any(caractere.isnumeric() for caractere in login_tratado):
        raise LoginInvalido("login não pode conter números")
    return login_tratado


class LoginInvalido(ValueError):
    """Login recusado por uma regra de formato ou conteúdo."""


class SenhaInvalida(ValueError):
    """Senha recusada por uma regra de formato ou conteúdo."""
