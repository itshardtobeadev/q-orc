"""Adapter de diagnóstico para o logger padrão do Python."""

import logging


class AdapterLogging:
    def __init__(self, logger: logging.Logger | None = None):
        self._logger = logger if logger is not None else logging.getLogger(__name__)

    def relatorio_gerado(self) -> None:
        self._logger.info("Relatório de acessos gerado")
