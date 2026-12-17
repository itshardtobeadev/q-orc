# Visão do sistema

## 1. Introdução

### 1.1 Propósito deste repositório

O q-orc é um framework para orquestrar programas quânticos. A CLI, a interface Python e a API HTTP dão acesso ao mesmo núcleo de workflows e jobs. O motor seleciona dispositivos compatíveis, acompanha a execução e registra os resultados. A implantação de referência oferece execução remota em um serviço de emulação acessado por HTTP.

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
- [Referências de orquestração remota](03-elicitacao/anexos/referencias-orquestracao-remota.md)

## 2. Descrição geral

### 2.1 Motivação

Quem executa o mesmo trabalho em dispositivos diferentes precisa lidar com APIs, estados, identificadores e convenções de saída específicos. Mesmo um circuito simples pode produzir chaves de contagem diferentes para os mesmos bits medidos. Um framework comum permite coordenar a execução e interpretar os resultados sem espalhar detalhes de cada backend pela aplicação cliente. Quando mais de uma pessoa usa o sistema, o acesso aos workflows e resultados precisa respeitar suas permissões. [Experimento local](03-elicitacao/anexos/prototipacao-exploratoria.md)

### 2.2 Problemas identificados

| ID | Problema | Evidência ou origem |
|---|---|---|
| P1 | Operações administrativas precisam ser atribuídas a contas identificáveis e limitadas a quem tem permissão. | Cronograma e escopo do projeto |
| P2 | Cadastro, autenticação e listagem precisam tratar credenciais sem expô-las. | Cronograma, política AWS IAM e escopo do projeto |
| P3 | A S1 usa um armazenamento volátil. A primeira entrega também precisa prever reinício com dados preservados e falhas de armazenamento tratadas. | Cronograma, S1 e S2 |
| P4 | Os simuladores usam tipos de execução e ordens de bits diferentes. | Experimento com circuitos de dois qubits |
| P5 | Provedores expõem catálogos, estados e meios de recuperar execuções com contratos próprios. Uma confirmação de submissão pode se perder na rede. | [Consulta documental](03-elicitacao/anexos/referencias-orquestracao-remota.md) |

### 2.3 Visão geral do sistema

A primeira entrega permite cadastrar e listar contas, autenticar usuários, restringir operações por papel e registrar eventos de acesso. A Sprint 3 acrescenta o gerenciamento das definições de workflows por proprietário. Cada definição reúne programas OpenQASM, shots e dependências entre tarefas. A Sprint 4 permite ao administrador emitir relatórios agregados de autenticação em HTML e PDF. A Sprint 5 permite ao titular desfazer a última atualização de um workflow. A Sprint 6 permite submeter uma versão de um workflow como job e consultar o estado e os resultados pela conta titular.

A Sprint 6 originalmente demonstrou a orquestração local com Qiskit Aer e Braket Local Simulator. A extensão remota acrescenta consulta ao catálogo de dispositivos e submissão assíncrona. O emulador oferece uma frota configurável e executa os programas com Aer e Braket. A aplicação pode trocar a política de seleção entre recursos compatíveis, observar o progresso e registrar um provedor por configuração. O motor respeita dependências clássicas entre tarefas. [Execução local](07-arquitetura/adr/0010-orquestrar-jobs-locais.md) · [Fronteiras remotas](07-arquitetura/adr/0011-isolar-provedores-e-fronteiras-http.md)

O núcleo especificado em detalhe cobre contas, CRUD de workflows, relatórios de acesso e restauração da definição anterior. A orquestração e a descoberta de dispositivos aparecem na visão e no diagrama geral de casos de uso. Comunicação quântica entre QPUs, distribuição de estados, circuit cutting e computação quântica cega ou verificável ficam fora do escopo.

### 2.4 Usuários do sistema

| Papel | Uso do sistema |
|---|---|
| Administrador (`ADMIN`) | Mantém as contas, consulta estatísticas de acesso e gerencia os próprios workflows e jobs. Consulta os dispositivos oferecidos pela instalação. |
| Usuário comum (`USER`) | Acessa sua conta, gerencia os próprios workflows e consulta dispositivos e submete, lista e consulta os próprios jobs. |

O operador da instalação inicia explicitamente a primeira conta administrativa. Depois disso, o acesso às funções administrativas passa pela autenticação e pela autorização no sistema.

### 2.5 Suposições e restrições gerais

- A CLI e a interface Python podem executar com backends locais. Na implantação remota, o cliente se conecta à API do q-orc. A API aciona provedores via seus adaptadores.
- O armazenamento pode ser escolhido entre RAM e SQLite ao iniciar. Em RAM, os registros duram até o encerramento do processo. Em SQLite, a recuperação das definições de workflows e dos dados de execução dos jobs exige a chave configurada para o banco.
- Os adaptadores IBM Quantum e Amazon Braket usam credenciais externas e configuração explícita. Dispositivos físicos ficam desabilitados na demonstração. A integração é demonstrada com simuladores por HTTP.
- Login e senha seguem as regras do [cronograma](00-entregas.md). A senha deve ficar protegida desde o primeiro armazenamento.
- O projeto assume que o operador pode executar o procedimento inicial e proteger o ambiente local. A aceitação acadêmica do trabalho individual e da prototipação exploratória segue pendente de confirmação.
