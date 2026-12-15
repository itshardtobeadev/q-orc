# Design — CRUD de Workflow

## Context

O q-orc tem autenticação, sessões e escolha entre RAM e SQLite. A Sprint 3 acrescenta a definição reutilizável de trabalho quântico. O contrato de gestão fica no negócio e será usado pela CLI e, quando houver, pela API do serviço.

## Goals / Non-Goals

A Sprint 3 entrega uma definição quântica versionada e seu gerenciamento por conta nos dois modos de armazenamento. A execução das definições, a integração remota e a troca de chave ficam para recortes posteriores.

## Decisions

### Modelo e validação

| Conceito | Dados e regra |
|---|---|
| `Workflow` | Identificador gerado, proprietário, versão, nome e descrição opcional. É a unidade de cadastro, alteração e exclusão. |
| Definição de tarefa | Identificador local ao workflow, fonte OpenQASM 3.0, shots e lista de identificadores das tarefas prévias. |
| Dependência | Precedência clássica entre tarefas da mesma definição. O cadastro verifica referências e ciclos no grafo dirigido. |
| Versão | Começa em 1. Alteração ou exclusão compara a versão esperada e a corrente em uma operação atômica. |

A dependência expressa ordem de execução futura. Cada tarefa tem seu próprio programa e não transmite estado quântico à próxima. A criação e a atualização validam a estrutura, os campos e o grafo completo. A análise da sintaxe do programa, dos recursos exigidos e da compatibilidade será feita quando houver integração de execução. [OpenQASM 3.0](https://openqasm.com/versions/3.0/language/index.html)

Uma tarefa pode guardar o programa abaixo e a configuração `shots = 128`. O código integra uma definição, e a gestão do workflow apenas o armazena e o recupera.

```qasm
OPENQASM 3.0;
include "stdgates.inc";
qubit[2] q;
bit[2] c;
h q[0];
cx q[0], q[1];
c = measure q;
```

Identificadores de dispositivos, de tarefas submetidas e de estados de execução pertencem a uma futura submissão. A API do Braket, por exemplo, recebe dispositivo, programa e shots na criação de uma tarefa e usa o identificador devolvido para consultar seu estado. A Sprint 3 conserva a definição e sua versão corrente. Um futuro job poderá capturar a versão submetida mesmo que o workflow mude posteriormente. [Criar tarefa no Braket](https://docs.aws.amazon.com/braket/latest/APIReference/API_CreateQuantumTask.html) · [Consultar tarefa no Braket](https://docs.aws.amazon.com/braket/latest/APIReference/API_GetQuantumTask.html)

### Acesso e fachada

- O negócio valida a sessão e recupera a identidade ativa. A criação usa o identificador dessa conta. Consultas e mutações operam no escopo da conta e a indisponibilidade é a mesma para identificador ausente e de terceiro. `ADMIN` mantém as permissões sobre contas e acessa os próprios workflows.
- `FacadeSingletonController` expõe as operações de contas e workflows e delega aos controles. A composição local configura uma instância por processo. Cada chamada protegida recebe o token. Os testes isolam a composição para evitar compartilhar dados de sessão.
- `contar_workflows` retorna os registros da conta com sessão válida. Listagem entrega identificador, nome e versão. Consulta detalhada devolve uma cópia dos dados da definição. Atualização substitui a definição inteira, preservando identidade e propriedade.
- A CLI reutiliza a sessão atual, carrega a definição de um arquivo JSON informado e apresenta erros de validação, conflito ou armazenamento. O payload viaja como dados entre a CLI e a fachada. A leitura de resultados precisa escapar sequências de controle ao exibi-los no terminal.

### Persistência e proteção

- Em RAM, uma coleção mantém cópias imutáveis e protege verificação e gravação com o mesmo lock. Em SQLite, uma tabela `workflows` referencia a conta. Seleção pelo proprietário, comparação de versão e mutação acontecem na mesma transação. Exclusão remove a definição corrente. O esquema atual de usuários e eventos é preservado.
- O SQLite mantém identificador, proprietário e versão em colunas. Nome, descrição e tarefas vão em um payload JSON criptografado com AES-256-GCM pela biblioteca `cryptography`. Cada gravação usa um nonce novo e o formato do envelope é versionado. Os dados associados vinculam propósito, ID do workflow, proprietário e versão ao conteúdo. [AESGCM em cryptography](https://cryptography.io/en/latest/hazmat/primitives/aead/#cryptography.hazmat.primitives.ciphers.aead.AESGCM)
- A chave de 256 bits é gerada pelo operador, configurada fora do banco e reutilizada ao reabrir. O primeiro cadastro grava, na mesma transação do workflow, um único verificador de chave do banco. Esse verificador é um valor conhecido cifrado com dados associados próprios. Ele permanece quando a última definição é excluída. Um cadastro posterior autentica o verificador antes de gravar, mesmo quando vem de outra conta.
- A listagem autentica as definições para obter seus nomes. Atualização e exclusão autenticam a definição corrente após conferir conta e versão. A atualização cifra a próxima versão na mesma transação. Falhas de chave ou de integridade devolvem erro seguro e preservam os registros. As operações de contas continuam disponíveis. A contagem usa apenas os metadados de escopo da conta.
- Os controles recebem operações da infraestrutura na composição. A escolha RAM/SQLite segue o ADR-0001. O ADR da fachada e as decisões de proteção serão registrados durante a implementação. [ADR da persistência](../../../../docs/07-arquitetura/adr/0001-persistencia-substituivel.md)

## Risks / Trade-offs

O operador precisa conservar a chave separada de backups e do banco para recuperar as definições. A implementação documentará o procedimento de configuração e recuperação. A proteção cobre os campos com o conteúdo dos workflows. Os metadados usados para localizar e contar registros ficam visíveis no arquivo.
