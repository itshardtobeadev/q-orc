# Projeto detalhado

## 1. Divisão de pacotes

| Pacote | Responsabilidade |
|---|---|
| `qorc.ui` | Menu, leitura de entradas e JSON, exportação dos documentos e retenção do token em memória. |
| `qorc.aplicacao` | Composição da fachada e dos controles a partir da fábrica de repositórios e das extensões de relatório. |
| `qorc.business.control` | Fachada, despacho de comandos, autenticação, sessões, operações administrativas de contas, workflows por titular e geração de relatórios. |
| `qorc.business.model` | Contas, identidades, eventos de autenticação, definições e mementos de workflows, período e resumo de acessos. |
| `qorc.business.repositorios` | Contratos para persistência de usuários, eventos e workflows e para criação da família de repositórios. |
| `qorc.infra` | Fábricas e coleções RAM e SQLite, criptografia autenticada de definições, renderizadores HTML/PDF e adaptador de logging. |

Os testes ficam em `tests/`. A CLI seleciona a fábrica na inicialização e usa a fachada para chamar o negócio. [Arquitetura](07-arquitetura/)

## 2. Diagrama de classes de projeto

O [diagrama de classes](08-projeto.puml) mostra a fachada, os controles, os modelos, as exceções e os contratos em `business`. As implementações dos repositórios, as fábricas concretas, os renderizadores e o adaptador ficam em `infra`. A composição usa o mesmo modo para contas, eventos e workflows. No modo SQLite, as coleções compartilham o caminho do banco. [ADR-0006](07-arquitetura/adr/0006-usar-repositorios-e-fabricas.md)

## 3. Padrões de projeto

| Padrão | Participantes | Aplicação |
|---|---|---|
| Facade | `FacadeSingletonController` e controles de autenticação, usuários, workflows e relatórios | Expõe o ponto de entrada comum e delega cada operação ao seu controle. |
| Singleton | `FacadeSingletonController` | Restringe a fachada a uma composição ativa por processo, delimitada pelo gerenciador de contexto. |
| Repository | `RepositorioUsuarios`, `RepositorioEventosAcesso`, `RepositorioWorkflows` e respectivas coleções RAM e SQLite | Define as operações de persistência que o negócio usa para as três entidades. |
| Abstract Factory | `FabricaRepositorios`, `FabricaRepositoriosRAM`, `FabricaRepositoriosSQLite`, `Repositorios` | Cria a família de repositórios escolhida na composição. |
| Adapter | `DiagnosticoRelatorios`, `AdapterLogging`, `logging.Logger` | Traduz o diagnóstico de conclusão da renderização em uma chamada ao logger. |
| Template Method | `GeradorRelatorioAcessos`, `RelatorioHTML`, `RelatorioPDF` | Agrega eventos em `gerar` e delega a representação do resumo ao método `renderizar`. |
| Command | `FacadeSingletonController`, `ComandoAplicacao` e controles de autenticação, usuários, workflows e relatórios | Encapsula o método do controle e seus argumentos. A fachada despacha o comando de forma síncrona. |
| Memento | `Workflow`, `MementoWorkflow`, `ColecaoWorkflowsRAM`, `ColecaoWorkflowsSQLite` | Guarda a definição anterior à última atualização bem-sucedida e consome esse estado ao restaurá-la como uma nova versão. |

## 4. Fachada, sessão e autorização

A CLI abre uma composição por processo com `compor_aplicacao`. A fachada recebe o token em cada operação protegida. `_despachar` exige uma composição ativa, encapsula a operação do controle e seus argumentos em `ComandoAplicacao` e chama `executar`. O controle de autenticação verifica login e senha e mantém a sessão em memória. O controle de usuários exige o papel `ADMIN` para cadastrar e listar contas. Cada coleção de usuários permite inicializar o primeiro administrador enquanto estiver vazia. [ADR-0008](07-arquitetura/adr/0008-despachar-operacoes-por-command.md)

O controle de workflows obtém o identificador da conta por `ControleAutenticacao.exigir_identidade(token)`. A criação utiliza essa conta como proprietária, e as outras consultas e mutações usam seu escopo. A indisponibilidade de um identificador é a mesma quando ele está ausente ou pertence a terceiro. Uma conta administrativa acessa os próprios workflows. [ADR-0002](07-arquitetura/adr/0002-sessao-administrativa-local.md) · [ADR-0004](07-arquitetura/adr/0004-compor-fachada-unica.md)

## 5. Eventos de acesso e relatórios

O controle de autenticação grava o evento antes de abrir a sessão. O evento contém instante em UTC, ação, sucesso e identificador quando a conta é localizada. Os eventos gravados em SQLite persistem ao encerrar o processo. [ADR-0003](07-arquitetura/adr/0003-registrar-tentativas-autenticacao.md)

`ControleRelatorios` exige uma sessão administrativa, seleciona o gerador pelo formato e consulta os eventos com `listar_no_periodo`. `PeriodoAcessos` representa datas em UTC com início inclusivo e fim exclusivo. O gerador conta aceitas, rejeitadas e identificadores distintos nos eventos aceitos e entrega `ResumoAcessos` a `renderizar`. O controle aciona o diagnóstico configurado após obter o documento. [RF15](../openspec/specs/relatorios-de-acesso/spec.md) · [Guia Python](09-guia-python.md)

## 6. Definição e persistência de workflow

`Workflow` possui identificador, proprietário, versão e uma `DefinicaoWorkflow` imutável. A definição contém nome, descrição opcional e uma ou mais `DefinicaoTarefa`. A validação confere campos e dependências e rejeita referências inválidas, duplicatas e ciclos. A execução e a verificação da sintaxe OpenQASM ficam para a integração de backends. A alteração usa `AlteracaoWorkflow` para reunir a versão esperada e a definição inteira que substitui a anterior.

A coleção RAM protege a leitura da versão e a mutação com o mesmo lock. A coleção SQLite usa transações para essas operações e persiste o conteúdo com `CodificadorWorkflow`. Uma alteração aceita incrementa a versão, mantém o identificador e o proprietário e substitui o memento pela definição que estava vigente. A exclusão remove a definição corrente e o memento associado. A listagem devolve identificador, nome e versão. A contagem usa apenas o escopo da conta e funciona sem a chave de definições. [ADR-0005](07-arquitetura/adr/0005-proteger-definicoes-workflow.md) · [ADR-0009](07-arquitetura/adr/0009-proteger-memento-workflow.md)

`Workflow.criar_memento()` captura a definição em `MementoWorkflow`. Para desfazer, o controle de workflows valida a sessão e passa ao repositório o ID do titular, o identificador do workflow e a versão esperada. O repositório verifica a versão e chama `Workflow.restaurar(memento)` para obter a próxima versão. A gravação da definição restaurada e o consumo do memento são atômicos. Quando o workflow próprio está na versão esperada e fica sem estado recuperável, o repositório lança `SemMementoWorkflow`. [RF16](../openspec/specs/workflows/spec.md#requirement-rf16--desfazer-a-última-atualização-de-workflow)

## Dependências

- `argon2-cffi` 25.1.0 verifica senhas, calcula hashes Argon2id e gera o salt individual de cada senha.
- `cryptography` 51.0.1 cifra e autentica as definições em SQLite com AES-256-GCM.
- `reportlab` 5.1.3 gera documentos PDF.
- `pypdf` 7.4.0, `pytest` 9.2.0 e `ruff` 0.17.7 são usados nas verificações de desenvolvimento.
