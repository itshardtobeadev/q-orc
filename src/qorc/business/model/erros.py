"""Erros de domínio compartilhados pelas coleções de usuários."""


class FalhaArmazenamento(RuntimeError):
    """Operação de armazenamento não concluída."""


class LoginDuplicado(ValueError):
    """Já existe um usuário com o login tratado."""


class CredenciaisInvalidas(ValueError):
    """Credenciais inexistentes ou incorretas."""


class SessaoNecessaria(PermissionError):
    """Uma sessão válida é necessária para a operação."""


class PermissaoNegada(PermissionError):
    """A sessão não possui papel suficiente para a operação."""


class InicializacaoRecusada(ValueError):
    """O armazenamento não está vazio para inicialização administrativa."""
