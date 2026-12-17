"""Composição de provedores a partir da configuração do processo."""

import json
import os

from qorc.business.control.provedores import RegistroProvedores


def _habilitado(nome):
    valor = os.getenv(nome, "0")
    if valor not in {"0", "1"}:
        raise ValueError(f"{nome} deve ser 0 ou 1")
    return valor == "1"


def fisicos_habilitados():
    return _habilitado("QORC_PERMITIR_FISICOS")


def provedores_do_ambiente() -> RegistroProvedores:
    provedores = RegistroProvedores()
    url = os.getenv("QORC_EMULADOR_URL")
    token = os.getenv("QORC_EMULADOR_TOKEN")
    if bool(url) != bool(token):
        raise ValueError("configure URL e token do emulador juntos")
    if url:
        from qorc.infra.provedores.emulado import ProvedorEmulado

        provedores.registrar(ProvedorEmulado(url, token))

    permitido = fisicos_habilitados()
    if _habilitado("QORC_HABILITAR_IBM"):
        from qorc.infra.provedores.ibm import ProvedorIBM

        provedores.registrar(ProvedorIBM(permitir_execucao=permitido))

    if braket := os.getenv("QORC_BRAKET_DISPOSITIVOS"):
        from qorc.infra.provedores.braket import ProvedorBraket

        mapeamento = json.loads(braket)
        if not isinstance(mapeamento, dict) or any(
            not isinstance(arn, str) for arn in mapeamento.values()
        ):
            raise ValueError("configure os dispositivos Braket como alias e ARN")
        provedores.registrar(ProvedorBraket(mapeamento, permitir_execucao=permitido))
    return provedores
