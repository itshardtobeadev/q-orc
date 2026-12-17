# Arquitetura

## 9.1 Contexto e contêineres

[C4 nível 1 — Contexto](contexto.puml) · [C4 nível 2 — Contêineres](conteineres.puml)

O operador inicializa a instalação e configura os provedores. O usuário opera contas, workflows e jobs pelo terminal ou por uma aplicação que usa `ClienteQorc` para chamar a API HTTP. Administradores também cadastram e listam contas e geram relatórios. O q-orc coordena a execução por adaptadores. Na demonstração remota, o emulador atende a outro processo e possui sua própria API, credencial e base de dados. As APIs de IBM Quantum e Amazon Braket são integrações externas de configuração opcional. [Modelo C4](https://c4model.com/)

## 9.2 Arquitetura lógica

[C4 nível 3 — Componentes da aplicação](logica.puml) · [C4 nível 4 — Orquestração](orquestracao.puml) · [C4 nível 4 — Classes de projeto](../08-projeto.puml) · [Legenda e participantes dos padrões](../08-projeto.md#3-padrões-de-projeto)

A CLI lê entradas e arquivos JSON. FastAPI recebe JSON ou parâmetros HTTP e converte as respostas do negócio em formatos HTTP. Ambas passam o token de sessão e os dados da operação para `FacadeSingletonController`, que despacha um comando ao controle responsável. A autenticação valida a sessão e fornece a identidade e o papel. O controle de usuários usa o papel administrativo nas operações protegidas de contas. Os controles de workflows e jobs restringem as operações à conta titular. [ADR-0004](adr/0004-compor-fachada-unica.md) · [ADR-0008](adr/0008-despachar-operacoes-por-command.md)

As regras de definição, as exceções e os contratos de repositório ficam no negócio. A composição recebe a fábrica de persistência, liga os repositórios aos controles e configura a fachada. A infraestrutura implementa o armazenamento em RAM ou SQLite. No SQLite, as coleções de workflows e jobs usam `CodificadorWorkflow` para cifrar e autenticar o conteúdo. [Projeto detalhado](../08-projeto.md) · [ADR-0005](adr/0005-proteger-definicoes-workflow.md) · [ADR-0006](adr/0006-usar-repositorios-e-fabricas.md)

O controle de relatórios autoriza a sessão administrativa e lê o histórico de autenticação. O Template Method agrega o histórico consultado e entrega o resumo ao renderizador selecionado. A composição fornece os renderizadores HTML/PDF e o adaptador para `logging`. A CLI grava o documento recebido da fachada. A API devolve os bytes do relatório ao cliente. [Guia Python](../09-guia-python.md) · [ADR-0007](adr/0007-adaptar-logging.md)

`ControleJobs` captura a definição do workflow e a orquestração respeita a ordem de dependências. `Job` delega as transições aos objetos de estado. No modo local, `BackendAer` e `BackendBraket` implementam a submissão e a coleta de contagens no mesmo processo. No modo remoto, `ControleJobsRemotos` acompanha as execuções por ID e persiste o progresso em `RepositorioJobs`. O controle filtra candidatos elegíveis antes de chamar a Strategy e notifica os observadores inscritos. [Modo local](adr/0010-orquestrar-jobs-locais.md) · [Recuperação remota](adr/0012-retomar-jobs-remotos.md)

`RegistroProvedores` integra a descoberta de dispositivos. `ProvedorEmulado` traduz o contrato de execução para `ClienteEmulador`, que atravessa a fronteira HTTP. `ProvedorIBM` e `ProvedorBraket` usam os SDKs entregues pelos respectivos serviços. A filtragem, a ordenação das tarefas e o estado do workflow ficam no controle do q-orc. [Contrato dos provedores](adr/0011-isolar-provedores-e-fronteiras-http.md)

## 9.3 Arquitetura física

[Diagrama de implantação em PlantUML](fisica.puml)

A implantação do `compose.yaml` usa dois serviços permanentes. `api` executa `q-orc-api`, atende a API na porta interna 8000 e guarda o SQLite no volume `api-data`. `emulador` executa `q-orc-emulador`, atende a API na porta interna 8001, executa circuitos por um pool fixo e compartilhado de processos e guarda seu SQLite no volume `emulador-data`. O Compose publica as APIs no endereço de loopback do host por padrão, nas portas 8765 para o q-orc e 8766 para o emulador. O perfil de demonstração inicia um cliente temporário na rede interna. A API do q-orc usa o endereço `http://emulador:8001` e o token de serviço da instalação. [Compose](../../compose.yaml)

O operador fornece a chave de workflows pela configuração `QORC_CHAVE_WORKFLOW` e o token do emulador pela configuração `QORC_EMULADOR_TOKEN`. A API mantém sessões em memória. Quando o processo reinicia, a conta autentica novamente e os jobs persistidos continuam disponíveis. O SQLite do q-orc cifra e autentica a definição submetida, os dados protegidos do job e o memento com a chave da instalação. O emulador usa seu próprio banco para conservar a fila e os dados necessários à simulação. [Proteção do workflow](adr/0005-proteger-definicoes-workflow.md) · [Proteção do memento](adr/0009-proteger-memento-workflow.md) · [Recuperação remota](adr/0012-retomar-jobs-remotos.md)

No modo local, `q-orc` concentra CLI, fachada, negócio e bibliotecas no processo Python do terminal. `--sqlite CAMINHO` seleciona a persistência SQLite e `--simuladores` habilita Aer e Braket locais. O arquivo adjacente `<banco>.execucao.sqlite3` coordena a exclusão de execuções que compartilham o banco. O modo RAM dura até o processo terminar. A CLI lê as definições dos arquivos JSON fornecidos e grava os documentos HTML ou PDF nos caminhos indicados pelo usuário. [Guia Python](../09-guia-python.md) · [Modo local](adr/0010-orquestrar-jobs-locais.md)

## 9.4 Como cada requisito não funcional é atendido

| RNF | Atendimento | Onde |
|---|---|---|
| NF-SEG-01 — Proteger senhas e hashes | Digitação sem eco e armazenamento de senha como hash Argon2id com salt individual. A API traduz erros de entrada e autenticação em mensagens sem credenciais. As saídas públicas de contas e os eventos de autenticação excluem senha e hash. | `qorc.ui.cli`, `ControleAutenticacao`, `ControleUsuarios` e [TL01](../06-interface/README.md#tl01--entrar) |
| NF-SEG-02 — Proteger definições de workflow em SQLite | AES-256-GCM com chave de 32 bytes fora do banco, nonce novo por cifra e dados associados que vinculam finalidade, proprietário, ID e versão. Definição corrente e memento usam finalidades distintas. Um verificador persistente protege o vínculo do banco com a primeira chave. | `ColecaoWorkflowsSQLite`, `CodificadorWorkflow`, [ADR-0005](adr/0005-proteger-definicoes-workflow.md) e [ADR-0009](adr/0009-proteger-memento-workflow.md) |
| NF-CON-01 — Tratar falhas de armazenamento | A coleção SQLite usa transações para gravação e converte falhas de leitura e escrita em `FalhaArmazenamento`. As fronteiras CLI e HTTP informam a falha, preservando as gravações anteriores. As mutações de workflows mantêm a definição corrente e o memento na mesma transação. | Infraestrutura SQLite, CLI, [ADR-0001](adr/0001-persistencia-substituivel.md) e [ADR-0009](adr/0009-proteger-memento-workflow.md) |
| NF-MAN-01 — Selecionar o armazenamento na inicialização | A composição seleciona a fábrica RAM ou SQLite na partida. Os controles usam os repositórios da família escolhida e aplicam as mesmas regras de negócio aos dois modos. A seleção vale para contas, eventos, workflows e jobs. | `compor_orquestracao` e [ADR-0006](adr/0006-usar-repositorios-e-fabricas.md) |
| NF-USA-01 — Listar contas em uma ação | A opção 4 lista contas diretamente a partir do menu quando a sessão tem o papel `ADMIN`. | [Menu da CLI](../06-interface/README.md#menu) |
