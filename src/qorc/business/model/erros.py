"""Erros de domínio compartilhados pelas coleções de usuários."""


class FalhaArmazenamento(RuntimeError):
    """Operação de armazenamento não concluída."""


class LoginDuplicado(ValueError):
    """Já existe um usuário com o login tratado."""


class CredenciaisInvalidas(ValueError):
    """Credenciais inexistentes ou incorretas."""
