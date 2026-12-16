"""Modelos imutáveis do relatório de acessos."""

from dataclasses import dataclass
from datetime import date, datetime, time, timezone


@dataclass(frozen=True, slots=True)
class PeriodoAcessos:
    inicio: date
    fim: date

    def __post_init__(self):
        if type(self.inicio) is not date or type(self.fim) is not date:
            raise ValueError("inicio e fim devem ser datas")
        if self.inicio >= self.fim:
            raise ValueError("inicio deve ser anterior a fim")

    @property
    def inicio_utc(self) -> datetime:
        return datetime.combine(self.inicio, time.min, tzinfo=timezone.utc)

    @property
    def fim_utc(self) -> datetime:
        return datetime.combine(self.fim, time.min, tzinfo=timezone.utc)


@dataclass(frozen=True, slots=True)
class ResumoAcessos:
    periodo: PeriodoAcessos
    aceitas: int
    rejeitadas: int
    usuarios_distintos: int
