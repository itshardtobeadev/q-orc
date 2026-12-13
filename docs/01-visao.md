# Visão do sistema

## 1. Introdução

### 1.1 Propósito deste repositório

O q-orc é um framework de orquestração para programas quânticos. A aplicação cliente descreve o trabalho, e o framework coordena a escolha dos recursos, a execução das tarefas e a coleta dos resultados. A interface de linha de comando (CLI) expõe as operações desse mesmo núcleo.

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

O q-orc permitirá cadastrar e listar contas, autenticar usuários e restringir operações por papel. Um usuário poderá definir workflows com tarefas e dependências, submeter jobs, acompanhar estados e recuperar resultados. Um escalonador escolherá recursos compatíveis. O acesso aos workflows e aos jobs será limitado a seu proprietário, conforme as permissões do sistema.

A versão inicial usará backends de simulação local. O framework terá contratos para extensões de backend e de política de escalonamento. O escopo inicial cobre circuitos executados em recursos locais e dependências clássicas entre tarefas. Acesso a QPUs remotas, comunicação quântica entre QPUs, execução distribuída de estados, circuit cutting e computação quântica cega ou verificável ficam fora da primeira versão.

O núcleo especificado em detalhe nesta etapa é o gerenciamento de usuários, conforme a primeira entrega do cronograma. As demais capacidades orientam o produto e serão detalhadas nas etapas previstas.

### 2.4 Usuários do sistema

| Papel | Uso do sistema |
|---|---|
| Administrador (`ADMIN`) | Mantém as contas. Nas etapas previstas, também gerencia recursos e consulta estatísticas de acesso. |
| Usuário comum (`USER`) | Acessa sua conta. Nas etapas previstas, usa recursos de execução e gerencia os próprios workflows e jobs. |

O operador da instalação inicia explicitamente a primeira conta administrativa. Depois disso, o acesso às funções administrativas passa pela autenticação e pela autorização no sistema.

### 2.5 Suposições e restrições gerais

- A primeira versão roda localmente, com interface de linha de comando e backends de simulação. O cliente usa o mesmo núcleo pela CLI ou pela API Python.
- Na primeira entrega, o armazenamento pode ser escolhido entre RAM e SQLite ao iniciar. Em RAM, os registros se perdem ao encerrar o processo.
- Login e senha seguem as regras do [cronograma](00-entregas.md). A senha deve ficar protegida desde o primeiro armazenamento.
- O projeto assume que o operador pode executar o procedimento inicial e proteger o ambiente local. A aceitação acadêmica do trabalho individual e da prototipação exploratória segue pendente de confirmação.
