# Proposta — Emitir relatório de acessos

## Why

O q-orc já registra o resultado das tentativas de autenticação. Um administrador precisa transformar esses eventos em estatísticas para verificar o uso da instalação em um período.

## What Changes

- Gerar relatórios HTML e PDF com o período em UTC, o número de autenticações aceitas e rejeitadas e a quantidade de contas distintas autenticadas.
- Dar a usuários, eventos de acesso e workflows contratos de repositório na camada de negócio. Selecionar a família RAM ou SQLite por uma fábrica.
- Centralizar a geração em um Template Method e permitir a extensão por formato. Adaptar a biblioteca de logging para registrar a conclusão da geração.
- Atualizar os diagramas de projeto, os ADRs e a documentação de uso e extensão.

## Capabilities

### New Capabilities

- `relatorios-de-acesso` — estatísticas administrativas com dados do RF08.

## Impact

A mudança afeta a composição da CLI, a leitura dos eventos registrados e a fachada de negócio. O banco mantém seu esquema de contas e eventos. HTML e PDF usam os mesmos dados agregados. [Cronograma da Sprint 4](../../../../docs/00-entregas.md) · [Design](design.md)

## Fora do escopo

Exportação de eventos individuais ou credenciais, alteração do RF08, relatórios de execução quântica e agendamento de relatórios.
