# Guia de uso e extensão em Python

Instale o q-orc com Python 3.12 ou posterior. O comando `q-orc` abre o menu local. Um programa Python usa a mesma fachada e escolhe a persistência ao chamar `compor_aplicacao`. [Instalação e uso no terminal](../README.md)

## Compor a aplicação

`compor_aplicacao(fabrica, geradores, diagnostico=...)`, do módulo `qorc.aplicacao`, recebe uma fábrica e um dicionário que associa nomes de formatos a instâncias de geradores. A fábrica cria o conjunto de repositórios de usuários, eventos e workflows. Use `FabricaRepositoriosRAM()` para dados descartáveis ou `FabricaRepositoriosSQLite(caminho, chave)` com o arquivo da instalação. Forneça a chave de workflows a partir da configuração do aplicativo. [Persistência e chave](../README.md#workflows)

Use `with` para delimitar a composição da fachada. Dentro do bloco, `fachada.abrir_sessao(login, senha)` devolve o token que as operações protegidas recebem. `fachada.gerar_relatorio(token, periodo, formato)` devolve o documento em `bytes`, que o aplicativo pode gravar ou enviar ao destino apropriado. A CLI registra `RelatorioHTML()` como `html` e `RelatorioPDF()` como `pdf`. Ambos estão em `qorc.infra.formatos_relatorio`. [Arquitetura lógica](07-arquitetura/README.md#92-arquitetura-lógica)

## Adicionar um formato de relatório

O ponto de extensão (*hot spot*) é `GeradorRelatorioAcessos.renderizar(resumo)`. Crie uma subclasse, implemente esse método e registre uma instância com o nome do formato. O método recebe um `ResumoAcessos` imutável com as datas do período e três totais. Ele converte o resumo em `bytes` para o formato escolhido.

O controle exige autorização administrativa, valida a solicitação e consulta os eventos no intervalo UTC. `GeradorRelatorioAcessos.gerar` aplica o Template Method para contar os eventos, construir o resumo e chamar `renderizar`. Implemente apenas `renderizar` para reaproveitar esse fluxo. Após a renderização, o controle chama `relatorio_gerado()` se a composição recebeu uma implementação de `DiagnosticoRelatorios` e devolve os bytes. Use `AdapterLogging` para enviar esse diagnóstico ao logger escolhido. [RF15](../openspec/specs/relatorios-de-acesso/spec.md) · [ADR-0007](07-arquitetura/adr/0007-adaptar-logging.md)

Salve o exemplo como `exemplo_relatorio.py` e execute `python exemplo_relatorio.py` no ambiente em que instalou o pacote. O exemplo abre uma sessão de demonstração em RAM e gera um documento JSON pela mesma fachada usada para HTML e PDF.

```python
import json
import logging
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from qorc.aplicacao import compor_aplicacao
from qorc.business.control.relatorios import GeradorRelatorioAcessos
from qorc.business.model.relatorio_acesso import PeriodoAcessos, ResumoAcessos
from qorc.business.model.usuario import DadosCadastro
from qorc.infra.diagnostico import AdapterLogging
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM
from qorc.infra.formatos_relatorio import RelatorioHTML, RelatorioPDF


class RelatorioJSON(GeradorRelatorioAcessos):
    def renderizar(self, resumo: ResumoAcessos) -> bytes:
        dados = {
            "inicio_utc_inclusivo": resumo.periodo.inicio.isoformat(),
            "fim_utc_exclusivo": resumo.periodo.fim.isoformat(),
            "aceitas": resumo.aceitas,
            "rejeitadas": resumo.rejeitadas,
            "contas_distintas_autenticadas": resumo.usuarios_distintos,
        }
        return json.dumps(dados, indent=2).encode("utf-8")


def main():
    logging.basicConfig(level=logging.INFO)
    geradores = {
        "html": RelatorioHTML(),
        "pdf": RelatorioPDF(),
        "json": RelatorioJSON(),
    }
    senha = token_urlsafe(16) + "Aa1!"
    inicio = datetime.now(timezone.utc).date()
    with compor_aplicacao(
        FabricaRepositoriosRAM(), geradores, diagnostico=AdapterLogging()
    ) as fachada:
        fachada.inicializar_administrador(DadosCadastro(login="admin", senha=senha))
        token = fachada.abrir_sessao("admin", senha)
        fim = datetime.now(timezone.utc).date() + timedelta(days=1)
        documento = fachada.gerar_relatorio(token, PeriodoAcessos(inicio, fim), "json")
        print(documento.decode("utf-8"))


if __name__ == "__main__":
    main()
```

A autenticação do exemplo conta uma tentativa aceita e uma conta distinta. O diagnóstico registra a geração do documento. A opção 12 da CLI oferece `html` e `pdf`. O formato `json` fica disponível na composição feita pelo exemplo.
