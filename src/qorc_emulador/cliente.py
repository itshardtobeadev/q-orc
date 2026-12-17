"""SDK HTTP síncrono do emulador."""

import json
import time
import urllib.error
import urllib.request
import uuid


class ErroHTTPEmulador(RuntimeError):
    def __init__(self, status, mensagem):
        self.status = status
        super().__init__(f"HTTP {status}: {mensagem}")


class ClienteEmulador:
    def __init__(self, url, token, timeout=30):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _requisitar(self, metodo, caminho, corpo=None, headers=None):
        cabecalhos = {"Authorization": f"Bearer {self.token}"}
        if corpo is not None:
            cabecalhos["Content-Type"] = "application/json"
        cabecalhos.update(headers or {})
        dados = json.dumps(corpo).encode() if corpo is not None else None
        pedido = urllib.request.Request(
            self.url + caminho, data=dados, headers=cabecalhos, method=metodo
        )
        try:
            with urllib.request.build_opener(_SemRedirecionamento()).open(
                pedido, timeout=self.timeout
            ) as resposta:
                return json.loads(resposta.read())
        except urllib.error.HTTPError as erro:
            mensagem = (
                "requisição recusada"
                if erro.code < 500
                else "falha no serviço emulador"
            )
            raise ErroHTTPEmulador(erro.code, mensagem) from None

    def listar_dispositivos(self):
        return self._requisitar("GET", "/v1/dispositivos")

    def consultar_dispositivo(self, identificador):
        return self._requisitar("GET", f"/v1/dispositivos/{identificador}")

    def definir_disponibilidade(self, identificador, disponivel):
        return self._requisitar(
            "PATCH",
            f"/v1/dispositivos/{identificador}",
            {"disponivel": bool(disponivel)},
        )

    def submeter(self, identificador, programa_openqasm, shots, chave=None):
        chave = chave or str(uuid.uuid4())
        resposta = self._requisitar(
            "POST",
            f"/v1/dispositivos/{identificador}/execucoes",
            {"programa_openqasm": programa_openqasm, "shots": shots},
            {"Idempotency-Key": chave},
        )
        return resposta["id"]

    def consultar(self, identificador):
        return self._requisitar("GET", f"/v1/execucoes/{identificador}")

    def aguardar(self, identificador, timeout=60, intervalo=0.25):
        fim = time.monotonic() + timeout
        while True:
            resultado = self.consultar(identificador)
            if resultado["estado"] not in ("PENDENTE", "EM_EXECUCAO"):
                return resultado
            if time.monotonic() >= fim:
                raise TimeoutError(identificador)
            time.sleep(intervalo)

    def resultados(self, identificador):
        return self.consultar(identificador)["contagens"]


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
