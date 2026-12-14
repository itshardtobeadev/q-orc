"""Entidades e valores de usuário."""

from dataclasses import dataclass, field
from enum import Enum


class Papel(str, Enum):
    ADMIN = "ADMIN"
    USER = "USER"


@dataclass(frozen=True, slots=True)
class Usuario:
    id: str
    login: str
    hash_senha: str = field(repr=False)
    papel: Papel


@dataclass(frozen=True, slots=True)
class ResumoUsuario:
    login: str
    papel: Papel


@dataclass(frozen=True, slots=True)
class IdentidadeAutenticada:
    id: str
    login: str
    papel: Papel


@dataclass(frozen=True, slots=True)
class DadosCadastro:
    login: str
    senha: str = field(repr=False)
    papel: Papel | None = None
