"""Erros tipados para dados de credenciais inválidos."""


class LoginInvalido(ValueError):
    """Login recusado por uma regra de formato ou conteúdo."""


class SenhaInvalida(ValueError):
    """Senha recusada por uma regra de formato ou conteúdo."""
