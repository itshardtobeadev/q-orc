"""Geração e autorização de relatórios de acesso."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol, final

from qorc.business.model.evento_acesso import EventoAcesso
from qorc.business.model.relatorio_acesso import PeriodoAcessos, ResumoAcessos
from qorc.business.repositorios import RepositorioEventosAcesso


class DiagnosticoRelatorios(Protocol):
    def relatorio_gerado(self) -> None: ...


class FormatoRelatorioInvalido(ValueError):
    """Formato ausente do registro da aplicação."""


class GeradorRelatorioAcessos(ABC):
    @final
    def gerar(self, periodo: PeriodoAcessos, eventos: Sequence[EventoAcesso]) -> bytes:
        aceitos = [evento for evento in eventos if evento.sucesso]
        resumo = ResumoAcessos(
            periodo=periodo,
            aceitas=len(aceitos),
            rejeitadas=len(eventos) - len(aceitos),
            usuarios_distintos=len(
                {
                    evento.usuario_id
                    for evento in aceitos
                    if evento.usuario_id is not None
                }
            ),
        )
        return self.renderizar(resumo)

    @abstractmethod
    def renderizar(self, resumo: ResumoAcessos) -> bytes:
        """Transforme o resumo agregado no documento do formato registrado."""


@dataclass(frozen=True, slots=True)
class ConfiguracaoRelatorios:
    geradores: Mapping[str, GeradorRelatorioAcessos]
    diagnostico: DiagnosticoRelatorios | None = None

    def __post_init__(self):
        object.__setattr__(self, "geradores", MappingProxyType(dict(self.geradores)))


class ControleRelatorios:
    def __init__(
        self,
        repositorio: RepositorioEventosAcesso,
        exigir_administrador: Callable[[str | None], object],
        configuracao: ConfiguracaoRelatorios,
    ):
        self._repositorio = repositorio
        self._exigir_administrador = exigir_administrador
        self._configuracao = configuracao

    def gerar_relatorio(
        self, token: str | None, periodo: PeriodoAcessos, formato: str
    ) -> bytes:
        self._exigir_administrador(token)
        if not isinstance(periodo, PeriodoAcessos):
            raise ValueError("período inválido")
        try:
            gerador = self._configuracao.geradores[formato]
        except (KeyError, TypeError):
            raise FormatoRelatorioInvalido("formato de relatório inválido") from None
        eventos = self._repositorio.listar_no_periodo(
            periodo.inicio_utc, periodo.fim_utc
        )
        documento = gerador.gerar(periodo, eventos)
        if self._configuracao.diagnostico is not None:
            self._configuracao.diagnostico.relatorio_gerado()
        return documento
