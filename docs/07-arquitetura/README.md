# Arquitetura

## 9.1 Contexto e contêineres

[C4 nível 1 — Contexto](contexto.puml) · [C4 nível 2 — Contêineres](conteineres.puml)

O operador inicia a instalação. A pessoa com conta usa a CLI para autenticar, gerenciar as próprias definições e submeter, listar e consultar seus jobs. O administrador também cadastra e lista contas e gera relatórios em HTML e PDF. O sistema executa jobs em simuladores locais. A API HTTP e a integração com recursos remotos fazem parte da evolução descrita na [visão do sistema](../01-visao.md).

O q-orc é um monólito modular. CLI, código de negócio, implementações RAM e simuladores são partes do mesmo processo Python. O modo SQLite usa um arquivo de dados local. O C4 mostra as pessoas e o sistema no contexto e a aplicação e o arquivo opcional no nível de contêineres. [Modelo C4](https://c4model.com/)

## 9.2 Arquitetura lógica

[C4 nível 3 — Componentes da aplicação](logica.puml) · [C4 nível 4 — Orquestração](orquestracao.puml) · [C4 nível 4 — Classes de projeto](../08-projeto.puml) · [Legenda e participantes dos padrões](../08-projeto.md#3-padrões-de-projeto)

A CLI reúne entradas, lê o arquivo JSON e apresenta os resultados. Passa o token da sessão e os dados da operação para `FacadeSingletonController`, que despacha um comando ao controle responsável. A autenticação valida a sessão e fornece a identidade e o papel. O controle de usuários usa o papel administrativo nas operações protegidas de contas. Os controles de workflows e jobs restringem as operações à conta titular. [ADR-0004](adr/0004-compor-fachada-unica.md) · [ADR-0008](adr/0008-despachar-operacoes-por-command.md)

As regras de definição, as exceções e os contratos de repositório ficam no negócio. A composição recebe a fábrica de persistência, liga os repositórios aos controles e configura a fachada. A infraestrutura implementa o armazenamento em RAM ou SQLite. No SQLite, as coleções de workflows e jobs usam `CodificadorWorkflow` para cifrar e autenticar o conteúdo. [Projeto detalhado](../08-projeto.md) · [ADR-0005](adr/0005-proteger-definicoes-workflow.md) · [ADR-0006](adr/0006-usar-repositorios-e-fabricas.md)

O controle de relatórios autoriza a sessão administrativa e lê o histórico de autenticação. O Template Method agrega o histórico consultado e entrega o resumo ao renderizador selecionado. A composição fornece os renderizadores HTML/PDF e o adaptador para `logging`. A CLI grava o documento recebido da fachada. [Guia Python](../09-guia-python.md) · [ADR-0007](adr/0007-adaptar-logging.md)

`ControleJobs` captura a definição do workflow, executa o job em ordem de dependências e grava seu progresso em `RepositorioJobs`. `Job` delega as transições aos objetos de estado. A composição `compor_orquestracao` pode registrar uma política de escolha de backend entre os compatíveis e observadores de progresso. `BackendAer` e `BackendBraket` adaptam as bibliotecas opcionais ao contrato local de submissão e coleta de contagens. [ADR-0010](adr/0010-orquestrar-jobs-locais.md)

## 9.3 Arquitetura física

[Diagrama de implantação em PlantUML](fisica.puml)

O comando `q-orc` inicia um processo Python no computador em que a pessoa usa o terminal. Fachada, sessão, controles e bibliotecas rodam nesse processo. O armazenamento em RAM dura até a saída. O modo `--sqlite CAMINHO` usa um arquivo acessado localmente pela biblioteca SQLite. O banco guarda contas, eventos de autenticação, workflows, mementos, jobs e o verificador da chave. O arquivo indicado pela pessoa para criar ou atualizar um workflow é lido pela CLI e pode conter a definição em claro. A proteção em repouso cobre a definição corrente, a recuperável e a definição submetida com os resultados de execução. [ADR-0009](adr/0009-proteger-memento-workflow.md) · [ADR-0010](adr/0010-orquestrar-jobs-locais.md)

O operador fornece a chave de workflows ao processo pela variável de ambiente `QORC_CHAVE_WORKFLOW` e protege o ambiente de execução e os arquivos com as permissões do sistema operacional. Reabrir o banco recupera os dados persistidos e exige nova autenticação para abrir uma sessão. O arquivo adjacente `<banco>.execucao.sqlite3` coordena a exclusão entre execuções que compartilham o banco. [Configuração do modo SQLite e da chave](../../README.md) · [ADR-0010](adr/0010-orquestrar-jobs-locais.md)

O mesmo processo gera o HTML ou usa ReportLab para produzir o PDF. A CLI grava o documento no caminho informado, que precisa estar disponível para um novo arquivo. O conteúdo apresenta as datas e os três totais do período. [RF15](../../openspec/specs/relatorios-de-acesso/spec.md)

Ao iniciar com `--simuladores`, os adaptadores usam Qiskit Aer e Braket Local Simulator no mesmo processo. A execução se dá na máquina local. [Uso no terminal](../../README.md#executar-workflows)

## 9.4 Como cada requisito não funcional é atendido

| RNF | Atendimento | Onde |
|---|---|---|
| NF-SEG-01 — Proteger senhas e hashes | Digitação sem eco e armazenamento de senha como hash Argon2id com salt individual. As saídas públicas de contas e os eventos de autenticação excluem senha e hash. | `qorc.ui.cli`, `ControleAutenticacao`, `ControleUsuarios` e [TL01](../06-interface/README.md#tl01--entrar) |
| NF-SEG-02 — Proteger definições de workflow em SQLite | AES-256-GCM com chave de 32 bytes fora do banco, nonce novo por cifra e dados associados que vinculam finalidade, proprietário, ID e versão. Definição corrente e memento usam finalidades distintas. Um verificador persistente protege o vínculo do banco com a primeira chave. | `ColecaoWorkflowsSQLite`, `CodificadorWorkflow`, [ADR-0005](adr/0005-proteger-definicoes-workflow.md) e [ADR-0009](adr/0009-proteger-memento-workflow.md) |
| NF-CON-01 — Tratar falhas de armazenamento | A coleção SQLite usa transações para gravação e converte falhas de leitura e escrita em `FalhaArmazenamento`. A CLI informa a falha e as gravações anteriores são preservadas. As mutações de workflows mantêm a definição corrente e o memento na mesma transação. | Infraestrutura SQLite, CLI, [ADR-0001](adr/0001-persistencia-substituivel.md) e [ADR-0009](adr/0009-proteger-memento-workflow.md) |
| NF-MAN-01 — Selecionar o armazenamento na inicialização | A CLI seleciona a fábrica RAM ou SQLite na partida. Os controles usam os repositórios da família escolhida e aplicam as mesmas regras de negócio aos dois modos. A seleção vale para contas, eventos, workflows e jobs. | `compor_orquestracao` e [ADR-0006](adr/0006-usar-repositorios-e-fabricas.md) |
| NF-USA-01 — Listar contas em uma ação | A opção 4 lista contas diretamente a partir do menu quando a sessão tem o papel `ADMIN`. | [Menu da CLI](../06-interface/README.md#menu) |
