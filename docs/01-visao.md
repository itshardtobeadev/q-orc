# Visão do sistema

## 1. Introdução

### 1.1 Propósito deste repositório

O q-orc é um framework em desenvolvimento para orquestrar programas em computadores quânticos. A aplicação cliente descreverá o trabalho pela API do serviço, e o framework coordenará a escolha dos recursos, a execução das tarefas e a coleta dos resultados. A CLI da primeira entrega expõe as operações de gerenciamento de usuários.

### 1.2 Organização

| Artefato | Conteúdo |
|---|---|
| [Glossário](02-glossario.md) | Termos usados no projeto |
| [Elicitação](03-elicitacao.md) | Fontes, experimento e rastreabilidade |
| [OpenSpec](../openspec/specs/) | Requisitos vigentes do núcleo essencial |
| [Casos de uso](04-casos-de-uso/) e [análise](05-analise.md) | Interações e classes de análise para o gerenciamento de usuários |

### 1.3 Documentos relacionados

- [Cronograma de entregas](00-entregas.md)
- [Análise documental e fontes primárias](03-elicitacao/anexos/analise-documental.md)
- [Experimento com simuladores locais](03-elicitacao/anexos/prototipacao-exploratoria.md)

## 2. Descrição geral

### 2.1 Motivação

Quem executa o mesmo trabalho em mais de um simulador precisa lidar com APIs, estados e convenções de saída específicos. Mesmo um circuito simples pode produzir chaves de contagem diferentes para os mesmos bits medidos. Um framework comum permite coordenar a execução e interpretar os resultados sem espalhar detalhes de cada backend pela aplicação cliente. Quando mais de uma pessoa usa o sistema, o acesso aos workflows e resultados precisa respeitar suas permissões. [Experimento local](03-elicitacao/anexos/prototipacao-exploratoria.md)

### 2.2 Problemas identificados

| ID | Problema | Evidência ou origem |
|---|---|---|
| P1 | Operações administrativas precisam ser atribuídas a contas identificáveis e limitadas a quem tem permissão. | Cronograma e escopo do projeto |
| P2 | Cadastro, autenticação e listagem precisam tratar credenciais sem expô-las. | Cronograma, política AWS IAM e escopo do projeto |
| P3 | A S1 usa um armazenamento volátil. A primeira entrega também precisa prever reinício com dados preservados e falhas de armazenamento tratadas. | Cronograma, S1 e S2 |
| P4 | Os simuladores usam tipos de execução e ordens de bits diferentes. | Experimento com circuitos de dois qubits |

### 2.3 Visão geral do sistema

A primeira entrega permite cadastrar e listar contas, autenticar usuários, restringir operações por papel e registrar eventos de acesso. A Sprint 3 acrescenta o gerenciamento das definições de workflows por proprietário. Cada definição reúne programas OpenQASM, shots e dependências entre tarefas. A Sprint 4 permite ao administrador emitir relatórios agregados de autenticação em HTML e PDF. A Sprint 5 permite ao titular desfazer a última atualização de um workflow. Nas próximas etapas, o usuário poderá submeter jobs, acompanhar estados e recuperar resultados. Um escalonador escolherá recursos compatíveis, e o acesso a cada job respeitará as permissões da conta proprietária.

As primeiras integrações de execução usarão backends de simulação local para verificar circuitos e dependências clássicas entre tarefas. O framework terá contratos para estender os backends e as políticas de escalonamento. A integração a QPUs remotas faz parte do objetivo de longo prazo. Comunicação quântica entre QPUs, execução distribuída de estados, circuit cutting e computação quântica cega ou verificável ficam fora do escopo inicial.

O núcleo especificado em detalhe cobre o gerenciamento de usuários, o CRUD de workflows, os relatórios de acesso e a restauração da definição anterior de um workflow. As demais capacidades orientam o produto e serão detalhadas nas etapas previstas.

### 2.4 Usuários do sistema

| Papel | Uso do sistema |
|---|---|
| Administrador (`ADMIN`) | Mantém as contas, gerencia seus próprios workflows e consulta estatísticas de acesso. Nas etapas previstas, também gerencia recursos de execução. |
| Usuário comum (`USER`) | Acessa sua conta e gerencia seus workflows. Nas etapas previstas, usa recursos de execução e acompanha seus jobs. |

O operador da instalação inicia explicitamente a primeira conta administrativa. Depois disso, o acesso às funções administrativas passa pela autenticação e pela autorização no sistema.

### 2.5 Suposições e restrições gerais

- A primeira entrega é operada localmente pela CLI. A API HTTP é a interface pública planejada para aplicações remotas. A CLI e o SDK poderão usar essa API para acessar o mesmo núcleo de negócio.
- O armazenamento pode ser escolhido entre RAM e SQLite ao iniciar. Em RAM, os registros duram até o encerramento do processo. Em SQLite, a recuperação do conteúdo dos workflows exige a chave configurada para o banco.
- Login e senha seguem as regras do [cronograma](00-entregas.md). A senha deve ficar protegida desde o primeiro armazenamento.
- O projeto assume que o operador pode executar o procedimento inicial e proteger o ambiente local. A aceitação acadêmica do trabalho individual e da prototipação exploratória segue pendente de confirmação.
