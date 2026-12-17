"""Cliente HTTP síncrono e fino para a API Q-ORC."""

from time import monotonic, sleep

import httpx


class ClienteQorc:
    def __init__(self, url, *, timeout=10.0, token=None):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.token = token
        self._cliente = httpx.Client(base_url=self.url, timeout=timeout)

    def _request(self, method, path, *, autenticado=True, binario=False, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        if autenticado and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        resposta = self._cliente.request(method, path, headers=headers, **kwargs)
        resposta.raise_for_status()
        if binario:
            return resposta.content
        return resposta.json() if resposta.content else None

    def health(self):
        return self._request("GET", "/v1/health", autenticado=False)

    def abrir_sessao(self, login, senha):
        resultado = self._request(
            "POST",
            "/v1/sessoes",
            autenticado=False,
            json={"login": login, "senha": senha},
        )
        self.token = resultado["token"]
        return self.token

    def encerrar_sessao(self):
        resultado = self._request("DELETE", "/v1/sessoes")
        self.token = None
        return resultado

    def cadastrar_usuario(self, login, senha, papel=None):
        return self._request(
            "POST",
            "/v1/usuarios",
            json={"login": login, "senha": senha, "papel": papel},
        )

    def listar_usuarios(self):
        return self._request("GET", "/v1/usuarios")

    def criar_workflow(self, definicao):
        return self._request("POST", "/v1/workflows", json=definicao)

    def listar_workflows(self):
        return self._request("GET", "/v1/workflows")

    def consultar_workflow(self, workflow_id):
        return self._request("GET", f"/v1/workflows/{workflow_id}")

    def atualizar_workflow(self, workflow_id, definicao, versao_esperada):
        return self._request(
            "PUT",
            f"/v1/workflows/{workflow_id}",
            json={**definicao, "versao_esperada": versao_esperada},
        )

    def desfazer_workflow(self, workflow_id, versao_esperada):
        return self._request(
            "POST",
            f"/v1/workflows/{workflow_id}/desfazer",
            json={"versao_esperada": versao_esperada},
        )

    def excluir_workflow(self, workflow_id, versao_esperada):
        return self._request(
            "DELETE",
            f"/v1/workflows/{workflow_id}",
            params={"versao_esperada": versao_esperada},
        )

    def submeter_job(self, workflow_id, chave=None):
        headers = {"Idempotency-Key": chave} if chave else None
        return self._request(
            "POST", f"/v1/workflows/{workflow_id}/jobs", headers=headers
        )

    def listar_jobs(self):
        return self._request("GET", "/v1/jobs")

    def consultar_job(self, job_id):
        return self._request("GET", f"/v1/jobs/{job_id}")

    def listar_dispositivos(self):
        return self._request("GET", "/v1/dispositivos")

    def aguardar_job(self, job_id, *, timeout=60, intervalo=0.5):
        if timeout <= 0 or intervalo <= 0:
            raise ValueError("timeout e intervalo devem ser positivos")
        limite = monotonic() + timeout
        while True:
            job = self.consultar_job(job_id)
            if job["estado"] in ("CONCLUIDO", "FALHOU", "INTERROMPIDO"):
                return job
            restante = limite - monotonic()
            if restante <= 0:
                raise TimeoutError("job ainda em andamento")
            sleep(min(restante, intervalo))

    def gerar_relatorio(self, inicio, fim, formato="html"):
        return self._request(
            "POST",
            "/v1/relatorios/acessos",
            binario=True,
            json={"inicio": inicio, "fim": fim, "formato": formato},
        )

    def close(self):
        self._cliente.close()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()
