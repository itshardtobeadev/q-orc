import pytest

from qorc.business.control.provedores import (
    Dispositivo,
    EstadoExecucao,
    ExecucaoRemota,
    FalhaComunicacao,
    RegistroProvedores,
    TipoDispositivo,
)
from qorc.infra.provedores.configuracao import (
    fisicos_habilitados,
    provedores_do_ambiente,
)


class Provedor:
    idempotente = True

    def __init__(self, identificador, recursos=()):
        self.id = identificador
        self.recursos = recursos

    def listar_dispositivos(self):
        return self.recursos


class Indisponivel(Provedor):
    def listar_dispositivos(self):
        raise FalhaComunicacao("conexão interrompida")


def dispositivo(provedor):
    return Dispositivo("qpu", provedor, TipoDispositivo.SIMULADOR, 8, 1000)


def test_descoberta_usa_identidade_qualificada_e_isola_provedor_indisponivel():
    registro = RegistroProvedores(
        (Provedor("local", (dispositivo("local"),)), Indisponivel("fora"))
    )
    registro.registrar(Provedor("externo", (dispositivo("externo"),)))

    assert [item.nome for item in registro.descobrir()] == ["local/qpu", "externo/qpu"]
    with pytest.raises(ValueError, match="já registrado"):
        registro.registrar(Provedor("local"))


def test_descoberta_rejeita_catalogo_que_declara_identidade_de_outro_provedor():
    registro = RegistroProvedores((Provedor("local", (dispositivo("externo"),)),))

    assert registro.descobrir() == ()


def test_catalogo_exige_identificador_que_pode_ser_usado_em_url():
    with pytest.raises(ValueError, match="identificador"):
        Dispositivo("a/b", "local", TipoDispositivo.SIMULADOR, 8, 1000)


def test_execucao_normaliza_contagens_sem_perder_chave_classica():
    resultado = ExecucaoRemota(EstadoExecucao.CONCLUIDA, (("11", 3), ("00", 1)))

    assert resultado.contagens == (("00", 1), ("11", 3))


@pytest.mark.parametrize(
    ("estado", "contagens"),
    [
        (EstadoExecucao.EM_EXECUCAO, (("1", 10),)),
        (EstadoExecucao.CONCLUIDA, (("inválido", 2),)),
        (EstadoExecucao.CONCLUIDA, ()),
    ],
)
def test_execucao_recusa_resultados_incoerentes(estado, contagens):
    with pytest.raises(ValueError):
        ExecucaoRemota(estado, contagens)


def test_configuracao_fisica_exige_opt_in_explicito(monkeypatch):
    for nome in (
        "QORC_HABILITAR_IBM",
        "QORC_PERMITIR_FISICOS",
        "QORC_EMULADOR_URL",
        "QORC_EMULADOR_TOKEN",
        "QORC_BRAKET_DISPOSITIVOS",
    ):
        monkeypatch.delenv(nome, raising=False)
    assert not fisicos_habilitados()
    assert provedores_do_ambiente().listar() == ()
    monkeypatch.setenv("QORC_HABILITAR_IBM", "1")
    assert not provedores_do_ambiente().obter("ibm").permitir_execucao

    monkeypatch.setenv("QORC_PERMITIR_FISICOS", "1")
    assert fisicos_habilitados()
    assert provedores_do_ambiente().obter("ibm").permitir_execucao
