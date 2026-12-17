# Guia de uso e extensão em Python

Instale o q-orc com Python 3.12 ou posterior. O comando `q-orc` abre o menu local. Um programa Python usa a mesma fachada e escolhe a persistência ao chamar `compor_aplicacao`. [Instalação e uso no terminal](../README.md)

## Compor a aplicação

`compor_aplicacao(fabrica, geradores, diagnostico=...)`, do módulo `qorc.aplicacao`, recebe uma fábrica e um dicionário que associa nomes de formatos a instâncias de geradores. A fábrica cria o conjunto de repositórios de usuários, eventos, workflows e jobs. Use `FabricaRepositoriosRAM()` para dados descartáveis ou `FabricaRepositoriosSQLite(caminho, chave)` com o arquivo da instalação. Forneça a chave de workflows a partir da configuração do aplicativo. [Persistência e chave](../README.md#workflows)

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

## Executar um workflow com Aer e Braket

Instale o extra com `python -m pip install '.[simuladores]'`. A função `compor_orquestracao(fabrica, execucao, relatorios)`, de `qorc.aplicacao`, expõe as mesmas operações de sessão, contas, workflows e relatórios e recebe as extensões de execução em `ConfiguracaoExecucao`. A fábrica define onde os jobs serão guardados. Use `FabricaRepositoriosRAM()` para uma demonstração descartável. Use `FabricaRepositoriosSQLite(caminho, chave)` para consultar os jobs após reabrir o arquivo e autenticar a conta titular.

Salve o programa abaixo como `exemplo_job.py` e execute `python exemplo_job.py`. Cada composição registra os dois simuladores. A política prefere um deles e o observador recebe os eventos do job pela mesma fachada usada no terminal.

```python
from secrets import token_urlsafe

from qorc.aplicacao import compor_orquestracao
from qorc.business.control.execucao import ConfiguracaoExecucao, PreferirBackend
from qorc.business.control.relatorios import ConfiguracaoRelatorios
from qorc.business.model.usuario import DadosCadastro
from qorc.business.model.workflow import DefinicaoTarefa, DefinicaoWorkflow
from qorc.infra.fabrica_repositorios import FabricaRepositoriosRAM
from qorc.infra.simuladores import BackendAer, BackendBraket

PROGRAMA = """
OPENQASM 3.0;
include "stdgates.inc";
qubit[2] q;
bit[2] c;
x q[0];
c[0] = measure q[0];
c[1] = measure q[1];
"""


def executar(preferencia):
    eventos = []
    execucao = ConfiguracaoExecucao(
        backends=(BackendAer(), BackendBraket()),
        estrategia=PreferirBackend(preferencia),
        observadores=(eventos.append,),
    )
    tarefa = DefinicaoTarefa(id="medir", programa_openqasm=PROGRAMA, shots=16)
    definicao = DefinicaoWorkflow(nome="Medição determinística", tarefas=(tarefa,))
    senha = token_urlsafe(16) + "Aa1!"

    with compor_orquestracao(
        FabricaRepositoriosRAM(), execucao, ConfiguracaoRelatorios({})
    ) as fachada:
        fachada.inicializar_administrador(DadosCadastro(login="admin", senha=senha))
        token = fachada.abrir_sessao("admin", senha)
        workflow = fachada.criar_workflow(token, definicao)
        submetido = fachada.submeter_job(token, workflow.id)
        job = fachada.consultar_job(token, submetido.id)
        for resultado in job.resultados:
            print(resultado.backend, dict(resultado.contagens))
        print(eventos[-1]["tipo"], job.estado.nome)


if __name__ == "__main__":
    for preferencia in ("aer", "braket"):
        executar(preferencia)
```

Com ambos os backends, o programa imprime `{'01': 16}` e `job_concluido CONCLUIDO`. A string de contagem apresenta `c[1]` à esquerda de `c[0]`, por isso a porta `x` em `q[0]` produz `01`. Cada `ResultadoTarefa` inclui a tarefa, o backend, o ID externo da execução, os shots e as contagens. Use `fachada.listar_jobs(token)` para recuperar os jobs da conta.

### Subconjunto OpenQASM dos simuladores

Use um programa OpenQASM 3.0 com um único registro `qubit[n]` e um único registro `bit[n]` de mesmo tamanho e com nomes distintos, com 1 a 16 qubits e até 100.000 shots por tarefa. O include `stdgates.inc` é opcional. As portas aceitas são `x`, `h` e `cx`, com índices inteiros explícitos e sem duração anotada. Termine o programa medindo o registro inteiro com `c = measure q;` ou medindo cada qubit e cada bit clássico uma vez com atribuições individuais na forma `c[i] = measure q[j];`. A ordem da bitstring normalizada vai de `c[n-1]` a `c[0]`, seguindo o destino clássico de cada medição.

As dependências definem precedência. Cada tarefa usa seu próprio programa e shots. O motor coleta e grava as contagens de uma tarefa antes de avançar. Consulte o job para obter o progresso gravado e o estado terminal. `job.estados_tarefas` associa cada ID ao estado da tarefa.

### Pontos de extensão da execução

| Ponto de extensão | Contrato |
|---|---|
| Backend | Implemente `BackendExecucao` com `nome`, `compativel(tarefa)` e `submeter(tarefa)`. A submissão devolve `SubmissaoTarefa(id_externo, coletar)`. A função `coletar` recupera os pares de bitstring e quantidade, em `tuple[tuple[str, int], ...]`, e o motor a chama via `aguardar_resultado()`. Registre a instância em `ConfiguracaoExecucao.backends`. |
| Strategy | Implemente `escolher(tarefa, backends)` e devolva um backend recebido ou `None` se não houver escolha. O motor passa apenas candidatos compatíveis e valida a escolha. A estratégia padrão `PrimeiroCompativel` usa a ordem de registro. `PreferirBackend(nome)` escolhe o nome quando disponível entre os candidatos e recorre à estratégia padrão. |
| Observer | Registre funções compatíveis com `ObservadorExecucao` em `ConfiguracaoExecucao.observadores`. Cada evento é um dicionário com `tipo`, `job_id` e `estado` e pode trazer identificadores de tarefa, backend ou execução. Use o observador para registrar progresso ou atualizar métricas. As contagens e os programas ficam no job, e exceções comuns de observadores são isoladas pelo controle. |

Os observadores são chamados durante a submissão. Para iniciar outro job a partir de um evento, registre a intenção no observador e faça a nova submissão depois que a atual retornar.

Os adapters locais expõem `capacidades.max_qubits`, `capacidades.max_shots` e `capacidades.portas`. A consulta permite verificar os limites da integração antes de enviar um programa. O motor ainda chama `compativel(tarefa)` para validar cada programa submetido.

A plataforma exige sessão, escopa cada job pela conta titular, captura a versão imutável do workflow, ordena as tarefas, verifica a compatibilidade e aplica os estados e a persistência. Quando a execução de uma tarefa falha, a submissão devolve o job com estado `FALHOU` e preserva os resultados já gravados. Uma interrupção capturada pelo motor produz `INTERROMPIDO`. A próxima submissão cria outro job. [Ciclo de vida e persistência](07-arquitetura/adr/0010-orquestrar-jobs-locais.md)

## Usar o q-orc por HTTP

Suba a instalação de referência descrita no README. O SDK `qorc.cliente.ClienteQorc` recebe a URL da API do q-orc. Use `abrir_sessao(login, senha)` antes das operações protegidas. O cliente guarda o token de sessão e o envia ao q-orc. `listar_dispositivos()` consulta o catálogo da composição. `criar_workflow(definicao)` recebe um dicionário com o mesmo formato JSON da CLI. [Instalação](../README.md) · [Formato do workflow](06-interface/README.md#tl02--criar-workflow)

`submeter_job(workflow_id, chave=chave)` retorna os dados do job, inclusive seu identificador. Use uma chave estável para repetir a mesma submissão. `consultar_job(job_id)` recupera o progresso e os resultados gravados. Use `aguardar_job(job_id, timeout=60, intervalo=0.5)` para consultar periodicamente até obter um estado terminal, com o tempo de espera em segundos. `listar_jobs()` devolve os jobs da conta autenticada. Os estados terminais do job são `CONCLUIDO`, `FALHOU` e `INTERROMPIDO`. [Demonstração executável](../examples/demonstracao.py)

O SDK `qorc_emulador.ClienteEmulador` opera outra API. Use a URL do emulador e o token de serviço para consultar dispositivos, mudar a disponibilidade, enviar um programa diretamente ou recuperar uma execução remota. A chave da submissão é vinculada ao dispositivo e ao programa com seus shots. Passe a mesma chave nas repetições de uma mesma operação. O q-orc usa este mesmo SDK no adaptador `ProvedorEmulado`. [Fronteiras HTTP](07-arquitetura/adr/0011-isolar-provedores-e-fronteiras-http.md)

## Registrar um provedor de execução

Implemente `ProvedorExecucao`, em `qorc.business.control.provedores`. Registre a instância em `RegistroProvedores` e use `ConfiguracaoExecucao(provedores=registro, permitir_fisicos=False)` na chamada a `compor_orquestracao`. O controle resolve as integrações pelo registro. [Exemplo de extensão executável](../examples/extensoes.py)

| Membro | O que fornecer |
|---|---|
| `id` | Identificador estável e exclusivo do provedor na composição. |
| `idempotente` | `True` quando reenviar ao mesmo dispositivo com a mesma chave e o mesmo conteúdo garante recuperar a submissão original. |
| `listar_dispositivos()` | Tupla de `Dispositivo` com ID local, `provedor_id`, tipo, qubits, `min_shots`, `max_shots`, portas, disponibilidade e carga pendente. O nome composto é `provedor_id/id`. |
| `compativel(dispositivo, tarefa)` | Validação das capacidades e do subconjunto de operações que o adaptador consegue executar. |
| `submeter(dispositivo, tarefa, chave)` | ID estável que `consultar` pode usar para recuperar a execução. |
| `consultar(execucao_id)` | `ExecucaoRemota` com o estado remoto e, se concluída com sucesso, os pares de bitstring e quantidade. |

As contagens seguem a ordem `c[n-1] … c[0]` do registrador clássico. O adaptador traduz as convenções específicas do serviço. O controle grava as contagens em `ResultadoTarefa`, junto à tarefa, aos shots, ao nome composto do dispositivo e ao ID da execução. Distinga problemas temporários de comunicação de recusas definitivas. Use `FalhaComunicacao` para falha temporária e `ExecucaoRecusada` para rejeição definitiva.

O controle chama `EstrategiaSelecao.escolher(tarefa, dispositivos)` no modo remoto, passando os objetos `Dispositivo` elegíveis. Devolva um dos objetos recebidos. Use `dispositivo.id` para o ID local e `dispositivo.nome` para o ID composto. Em `ConfiguracaoExecucao.observadores`, registre as funções que o controle deve chamar com eventos de progresso. No processamento remoto, as notificações podem ocorrer fora da chamada que criou o job. Consulte o repositório por meio da fachada ou da API para obter o estado persistido. [Padrões de projeto](08-projeto.md#3-padrões-de-projeto)

A API usa `QORC_INTERVALO_POLL` para o intervalo de acompanhamento, com padrão de 1 segundo, e `QORC_TIMEOUT_EXECUCAO` para o limite de espera do controle, com padrão de 900 segundos. Na composição Python, use os campos `intervalo` e `timeout` de `ConfiguracaoExecucao`. O timeout do SDK controla a espera do cliente. Quando o q-orc registra uma interrupção por expiração, a interrupção pertence ao job local e a execução externa pode continuar.

Os adaptadores reais são opcionais. A configuração de referência usa `QORC_HABILITAR_IBM=1` para registrar IBM Quantum e `QORC_BRAKET_DISPOSITIVOS` com um objeto JSON de aliases e ARNs para registrar Amazon Braket. Os SDKs obtêm credenciais de seus mecanismos próprios. Para selecionar dispositivos físicos, a instalação precisa habilitar explicitamente `QORC_PERMITIR_FISICOS=1`. A demonstração com o emulador usa apenas o token do serviço local. [Referências dos SDKs oficiais](03-elicitacao/anexos/referencias-orquestracao-remota.md)
