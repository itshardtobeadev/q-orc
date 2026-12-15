# Proposta — Gerenciar workflows quânticos

## Why

A primeira entrega identifica usuários e protege o acesso ao sistema. Para preparar a orquestração, o q-orc precisa guardar a definição do trabalho que uma conta quer executar. A definição reúne os programas das tarefas, o número de shots e as dependências entre elas. Ela é reutilizável e pode mudar entre futuras submissões.

## What Changes

- Criar, consultar, listar, atualizar e excluir workflows pela CLI. A sessão identifica o proprietário e limita o acesso e a contagem à sua conta.
- Validar a estrutura das tarefas e das dependências. Controlar edições e exclusões pela versão corrente da definição.
- Usar a `FacadeSingletonController` como fachada única no processo. Manter o mesmo contrato de negócio em RAM e SQLite, com proteção autenticada das definições no SQLite.
- Entregar a documentação da Sprint 3. O [cronograma do professor](../../../../docs/00-entregas.md) define os artefatos e o [design](design.md) descreve as decisões da proposta.

## Capabilities

### New Capabilities

- `workflows`: cadastro, consulta, atualização, exclusão e contagem de definições quânticas por proprietário.

### Modified Capabilities

- `rnf/seguranca`: proteção autenticada das definições persistidas em SQLite.

## Impact

A implementação afeta a CLI, os controles de negócio e os armazenamentos em RAM e SQLite. O SQLite ganha as estruturas da definição e da verificação de chave. O pacote usará `cryptography` para proteger as definições. Os artefatos de arquitetura, casos de uso e interface acompanham a Entrega 2.

## Fora do escopo

Submissão ou execução de circuitos, integração de dispositivos ou simuladores, API HTTP, SDK remoto, relatórios de acesso, troca de chave, desfazer alterações e histórico de execuções. Os padrões Repository e Factory ficam para a Sprint 4.
