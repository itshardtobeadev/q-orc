from fastapi.testclient import TestClient

from qorc.ui.http import criar_app


class FachadaFalsa:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass

    def abrir_sessao(self, login, senha):
        if (login, senha) != ("ana", "SenhaBoa1!"):
            from qorc.business.model.erros import CredenciaisInvalidas

            raise CredenciaisInvalidas()
        return "token-secreto"

    def listar_workflows(self, token):
        from qorc.business.model.erros import PermissaoNegada

        raise PermissaoNegada()


def test_health_aberto_e_sessao_com_token():
    with TestClient(
        criar_app(FachadaFalsa()), raise_server_exceptions=False
    ) as cliente:
        assert cliente.get("/v1/health").status_code == 200
        resposta = cliente.post(
            "/v1/sessoes", json={"login": "ana", "senha": "SenhaBoa1!"}
        )
        assert resposta.status_code == 201
        assert resposta.json()["token"] == "token-secreto"


def test_mapeia_autenticacao_e_permissao_sem_vazar_excecao():
    with TestClient(
        criar_app(FachadaFalsa()), raise_server_exceptions=False
    ) as cliente:
        assert cliente.get("/v1/workflows").status_code == 401
        resposta = cliente.get("/v1/workflows", headers={"Authorization": "Bearer t"})
        assert resposta.status_code == 403
        assert "Traceback" not in resposta.text
