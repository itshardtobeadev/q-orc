"""Comando transitório que invoca uma operação de um controle de negócio."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ComandoAplicacao:
    operacao: Any = field(repr=False)
    argumentos: tuple[Any, ...] = field(repr=False)

    def executar(self):
        return self.operacao(*self.argumentos)
