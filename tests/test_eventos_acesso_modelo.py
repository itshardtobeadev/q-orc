from datetime import datetime, timedelta, timezone

import pytest

from qorc.business.model.evento_acesso import AcaoAcesso, EventoAcesso


def deve_normalizar_instante_de_autenticacao_para_utc():
    local = datetime(2026, 1, 1, 21, 10, tzinfo=timezone(timedelta(hours=-3)))

    evento = EventoAcesso(local, AcaoAcesso.AUTENTICACAO, False, None)

    assert evento.instante_utc.isoformat() == "2026-01-02T00:10:00+00:00"


def deve_recusar_instante_de_autenticacao_sem_fuso():
    sem_fuso = datetime(2026, 1, 1)

    with pytest.raises(ValueError, match="fuso"):
        EventoAcesso(sem_fuso, AcaoAcesso.AUTENTICACAO, False, None)
