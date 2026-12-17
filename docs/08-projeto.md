# Projeto detalhado

## 1. Divisão de pacotes

| Pacote | Responsabilidade |
|---|---|
| `qorc.ui` | CLI para entradas e arquivos locais e API FastAPI para adaptação dos contratos HTTP à fachada. |
| `qorc.cliente` | SDK Python `ClienteQorc` para as operações remotas da aplicação. |
| `qorc.aplicacao` | Composição da fachada e dos controles a partir da fábrica de repositórios e das configurações de relatórios e execução. |
| `qorc.business.control` | Fachada, despacho de comandos, autenticação, sessões, contas, workflows, relatórios e orquestração de jobs. |
| `qorc.business.model` | Contas, identidades, eventos de autenticação, definições e mementos de workflows, resumos de acesso, jobs e seu ciclo de vida. |
| `qorc.business.repositorios` | Contratos para persistência de usuários, eventos, workflows e jobs e para criação da família de repositórios. |
| `qorc.infra` | Fábricas e coleções RAM e SQLite, criptografia autenticada, renderizadores HTML/PDF, logging, simuladores locais e adaptadores de provedores emulado, IBM e Braket. |
| `qorc_emulador` | Serviço HTTP e SDK independentes para catálogo, submissão e consulta da frota simulada. |

Os testes ficam em `tests/`. A CLI seleciona a fábrica na inicialização e usa a fachada para chamar o negócio. [Arquitetura](07-arquitetura/)

## 2. Diagrama de classes de projeto

O diagrama C4 de código mostra a fachada, os controles, os modelos, as exceções e os contratos em `business`. As implementações dos repositórios, os renderizadores e os adaptadores ficam em `infra`. A composição usa o mesmo modo para contas, eventos, workflows e jobs. No modo SQLite, as coleções compartilham o caminho do banco. [Diagrama de classes](08-projeto.puml) · [ADR-0006](07-arquitetura/adr/0006-usar-repositorios-e-fabricas.md)

## 3. Padrões de projeto

| Padrão | Cor nos diagramas | Participantes | Aplicação |
|---|---|---|---|
| Facade | Vermelho-claro `#FFC9C9` | `FacadeSingletonController`, `ControlesAplicacao`, `ControleAutenticacao`, `ControleUsuarios`, `ControleWorkflows`, `ControleRelatorios`, `ControleJobs` | Expõe o ponto de entrada comum e delega cada operação ao seu controle. |
| Singleton | Laranja `#FFD4A8` | `FacadeSingletonController` | Restringe a fachada a uma composição ativa por processo, delimitada pelo gerenciador de contexto. |
| Repository | Verde `#C6ECC1` | `RepositorioUsuarios`, `RepositorioEventosAcesso`, `RepositorioWorkflows`, `RepositorioJobs` e as respectivas coleções RAM e SQLite | Define as operações de persistência que o negócio usa para os quatro tipos de registro. |
| Abstract Factory | Amarelo `#FFF0AF` | `FabricaRepositorios`, `FabricaRepositoriosRAM`, `FabricaRepositoriosSQLite`, `Repositorios` | Cria a família de repositórios escolhida na composição. |
| Adapter | Azul-ciano `#B2E8FF` | `DiagnosticoRelatorios`, `AdapterLogging`, `logging.Logger`, `BackendExecucao`, `BackendAer`, `BackendBraket`, `ProvedorExecucao`, `ProvedorEmulado`, `ProvedorIBM`, `ProvedorBraket` | Traduz diagnósticos, chamadas locais a Aer/Braket e operações de execução em serviços com SDKs distintos. |
| Template Method | Azul `#ACC5FE` | `GeradorRelatorioAcessos`, `RelatorioHTML`, `RelatorioPDF` | Agrega eventos em `gerar` e delega a representação do resumo ao método `renderizar`. |
| Command | Roxo `#DDD6FE` | `FacadeSingletonController`, `ComandoAplicacao`, `ControleAutenticacao`, `ControleUsuarios`, `ControleWorkflows`, `ControleRelatorios`, `ControleJobs` | Encapsula o método do controle e seus argumentos. A fachada invoca o comando. No modo remoto, o controle registra a submissão e o worker executa o job em segundo plano. |
| Memento | Rosa `#F8C9E2` | `Workflow`, `MementoWorkflow`, `ColecaoWorkflowsRAM`, `ColecaoWorkflowsSQLite` | Guarda a definição anterior à última atualização bem-sucedida e consome esse estado ao restaurá-la como uma nova versão. |
| Strategy | Marrom-claro `#DDB98D` | `ControleJobs`, `ControleJobsRemotos`, `EstrategiaSelecao`, `PrimeiroCompativel`, `PreferirBackend` | Permite trocar a política de escolha entre os candidatos compatíveis filtrados pelo motor. |
| Observer | Turquesa `#83DDD2` | `ControleJobs`, `ControleJobsRemotos`, `ConfiguracaoExecucao`, `ObservadorExecucao` e as funções inscritas na composição | Notifica as funções inscritas sobre o progresso do job. |
| State | Cinza `#D3D8E3` | `Job`, `Estado`, `Pendente`, `EmExecucao`, `Concluido`, `Falhou`, `Interrompido` | Encapsula as transições e o registro de progresso válidos para cada estado do ciclo de vida. |

## 4. Fachada, sessão e autorização

A CLI abre uma composição por processo com `compor_aplicacao`. A fachada recebe o token em cada operação protegida. `_despachar` exige uma composição ativa, encapsula a operação do controle e seus argumentos em `ComandoAplicacao` e chama `executar`. O controle de autenticação verifica login e senha e mantém a sessão em memória. O controle de usuários exige o papel `ADMIN` para cadastrar e listar contas. Cada coleção de usuários permite inicializar o primeiro administrador enquanto estiver vazia. [ADR-0008](07-arquitetura/adr/0008-despachar-operacoes-por-command.md)

O controle de workflows obtém o identificador da conta por `ControleAutenticacao.exigir_identidade(token)`. A criação utiliza essa conta como proprietária, e as outras consultas e mutações usam seu escopo. A indisponibilidade de um identificador é a mesma quando ele está ausente ou pertence a terceiro. Uma conta administrativa acessa os próprios workflows. [ADR-0002](07-arquitetura/adr/0002-sessao-administrativa-local.md) · [ADR-0004](07-arquitetura/adr/0004-compor-fachada-unica.md)

## 5. Eventos de acesso e relatórios

O controle de autenticação grava o evento antes de abrir a sessão. O evento contém instante em UTC, ação, sucesso e identificador quando a conta é localizada. Os eventos gravados em SQLite persistem ao encerrar o processo. [ADR-0003](07-arquitetura/adr/0003-registrar-tentativas-autenticacao.md)

`ControleRelatorios` exige uma sessão administrativa, seleciona o gerador pelo formato e consulta os eventos com `listar_no_periodo`. `PeriodoAcessos` representa datas em UTC com início inclusivo e fim exclusivo. O gerador conta aceitas, rejeitadas e identificadores distintos nos eventos aceitos e entrega `ResumoAcessos` a `renderizar`. O controle aciona o diagnóstico configurado após obter o documento. [RF15](../openspec/specs/relatorios-de-acesso/spec.md) · [Guia Python](09-guia-python.md)

## 6. Definição e persistência de workflow

`Workflow` possui identificador, proprietário, versão e uma `DefinicaoWorkflow` imutável. A definição contém nome, descrição opcional e uma ou mais `DefinicaoTarefa`. A validação confere campos e dependências e rejeita referências inválidas, duplicatas e ciclos. Os backends verificam a sintaxe e a compatibilidade do programa na submissão. A alteração usa `AlteracaoWorkflow` para reunir a versão esperada e a definição inteira que substitui a anterior.

A coleção RAM protege a leitura da versão e a mutação com o mesmo lock. A coleção SQLite usa transações para essas operações e persiste o conteúdo com `CodificadorWorkflow`. Uma alteração aceita incrementa a versão, mantém o identificador e o proprietário e substitui o memento pela definição que estava vigente. A exclusão remove a definição corrente e o memento associado. A listagem devolve identificador, nome e versão. A contagem usa apenas o escopo da conta e funciona sem a chave de definições. [ADR-0005](07-arquitetura/adr/0005-proteger-definicoes-workflow.md) · [ADR-0009](07-arquitetura/adr/0009-proteger-memento-workflow.md)

`Workflow.criar_memento()` captura a definição em `MementoWorkflow`. Para desfazer, o controle de workflows valida a sessão e passa ao repositório o ID do titular, o identificador do workflow e a versão esperada. O repositório verifica a versão e chama `Workflow.restaurar(memento)` para obter a próxima versão. A gravação da definição restaurada e o consumo do memento são atômicos. Quando o workflow próprio está na versão esperada e fica sem estado recuperável, o repositório lança `SemMementoWorkflow`. [RF16](../openspec/specs/workflows/spec.md#requirement-rf16--desfazer-a-última-atualização-de-workflow)

## 7. Orquestração de jobs

`ControleJobs` obtém o workflow pelo acesso autenticado e grava um `Job` pendente com uma cópia imutável da versão submetida. Na execução, o controle percorre as tarefas em ordem topológica. Para cada tarefa, ele verifica a compatibilidade dos backends, valida a escolha da estratégia e chama `submeter`. `SubmissaoTarefa` contém o identificador externo e a função de coleta. O controle guarda o identificador em `TarefaEmExecucao` antes da coleta. `ResultadoTarefa` registra a tarefa, o backend, o identificador da execução, o número de shots e a tupla de pares de bitstring e quantidade. Cada resultado é persistido antes da próxima tarefa. `Job.estados_tarefas` expõe o estado de cada tarefa com base nos resultados e na tarefa ativa.

`Job` começa em `PENDENTE` e passa a `EM_EXECUCAO`. Durante a execução, os resultados concluídos são acrescentados preservando o estado corrente. Ao final, o job fica `CONCLUIDO`, `FALHOU` ou `INTERROMPIDO`. A falha de uma tarefa encerra a execução, preservando resultados já gravados. A consulta e a listagem usam o ID da conta autenticada. [ADR-0010](07-arquitetura/adr/0010-orquestrar-jobs-locais.md) · [Guia Python](09-guia-python.md#executar-um-workflow-com-aer-e-braket)

### Execução remota

`ConfiguracaoExecucao.provedores` seleciona a execução assíncrona. O registro reúne provedores que enumeram dispositivos e entregam um identificador por submissão. O controle filtra disponibilidade, compatibilidade e a política para recursos físicos antes de consultar a Strategy. `ControleJobsRemotos` persiste o job, o alvo escolhido e o ID externo assim que disponível. A consulta da execução devolve estado e contagens normalizadas, que o controle registra em `ResultadoTarefa`. O nome composto do dispositivo ocupa o campo `backend` do progresso e dos resultados remotos. A API consulta os dados pelo identificador do job e autentica o titular. [Provedores](07-arquitetura/adr/0011-isolar-provedores-e-fronteiras-http.md) · [Recuperação](07-arquitetura/adr/0012-retomar-jobs-remotos.md)

## Dependências

- `argon2-cffi` 25.1.0 verifica senhas, calcula hashes Argon2id e gera o salt individual de cada senha.
- `cryptography` 51.0.1 cifra e autentica as definições em SQLite com AES-256-GCM.
- `reportlab` 5.1.3 gera documentos PDF.
- `pypdf` 7.4.0, `pytest` 9.2.0 e `ruff` 0.17.7 são usados nas verificações de desenvolvimento.
- A implantação HTTP usa FastAPI e Uvicorn. O SDK da aplicação usa HTTPX. As integrações de nuvem usam Qiskit IBM Runtime e Amazon Braket SDK.
- O extra `simuladores` instala o parser OpenQASM 3, Qiskit/Aer e Amazon Braket SDK/Default Simulator para a execução local. [Versões declaradas](../pyproject.toml)
