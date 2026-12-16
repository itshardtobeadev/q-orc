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

## Desfazer a última atualização de um workflow

Chame `fachada.desfazer_atualizacao_workflow(token, workflow_id, versao_esperada)` com o token do titular, o ID e a versão corrente. A chamada devolve um `Workflow` com a definição anterior, o mesmo ID e proprietário e a versão incrementada. Uma versão desatualizada produz `ConflitoVersaoWorkflow`. Um workflow próprio na versão informada sem estado anterior disponível produz `SemMementoWorkflow`. [RF16](../openspec/specs/workflows/spec.md#requirement-rf16--desfazer-a-última-atualização-de-workflow)

Salve o exemplo como `exemplo_desfazer.py` e execute `python exemplo_desfazer.py` no ambiente em que instalou o pacote. Ele cria uma conta fictícia em RAM com senha aleatória, muda o número de shots de 128 para 256 e desfaz a atualização pela fachada.

```python
from dataclasses import replace
from secrets import token_urlsafe

from qorc.aplicacao import compor_aplicacao
from qorc.business.model.usuario import DadosCadastro
from qorc.business.model.workflow import (
    AlteracaoWorkflow,
    DefinicaoTarefa,
    DefinicaoWorkflow,
)
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM


def main():
    senha = token_urlsafe(16) + "Aa1!"
    tarefa = DefinicaoTarefa(
        id="medir",
        programa_openqasm="OPENQASM 3.0; qubit q; bit c; c = measure q;",
        shots=128,
    )
    definicao = DefinicaoWorkflow(nome="Medir um qubit", tarefas=(tarefa,))
    nova_definicao = replace(definicao, tarefas=(replace(tarefa, shots=256),))

    with compor_aplicacao(FabricaRepositoriosRAM(), geradores={}) as fachada:
        fachada.inicializar_administrador(DadosCadastro(login="admin", senha=senha))
        token = fachada.abrir_sessao("admin", senha)
        criado = fachada.criar_workflow(token, definicao)
        atualizado = fachada.atualizar_workflow(
            token, criado.id, AlteracaoWorkflow(criado.versao, nova_definicao)
        )
        restaurado = fachada.desfazer_atualizacao_workflow(
            token, atualizado.id, atualizado.versao
        )
        print(
            f"Versão {restaurado.versao}, {restaurado.definicao.tarefas[0].shots} shots"
        )


if __name__ == "__main__":
    main()
```

O programa imprime `Versão 3, 128 shots`. Uma nova atualização bem-sucedida disponibiliza outro desfazer. Em SQLite, a definição anterior persiste com a mesma chave da instalação. [Proteção e persistência do memento](07-arquitetura/adr/0009-proteger-memento-workflow.md)
