# Proposta — Desfazer a última atualização de um workflow

## Why

Uma conta pode substituir toda a definição de um workflow. A última configuração precisa ser recuperável quando a nova revisão for inadequada. Em SQLite, a recuperação também precisa funcionar depois de reabrir o banco.

## What Changes

- Restaurar a definição imediatamente anterior por titular e versão esperada.
- Guardar um memento por workflow após cada atualização bem-sucedida e consumi-lo na restauração. Preservar identificador e proprietário e avançar a versão.
- Despachar as operações de negócio da fachada como comandos. Disponibilizar o desfazer pela fachada e pela CLI.
- Atualizar as decisões de arquitetura, o diagrama e a tabela de padrões.

## Capabilities

### Modified Capabilities

- `workflows` — restauração da última edição.
- `rnf/seguranca` — proteção da definição anterior armazenada em SQLite.

## Impact

A mudança afeta o controle e os repositórios de workflow, a fachada e a CLI. A opção em RAM e a opção SQLite seguem a mesma regra de restauração. O SQLite evolui o esquema mantendo a definição e a propriedade dos workflows existentes. [Cronograma da Sprint 5](../../../../docs/00-entregas.md) · [Design](design.md)

## Fora do escopo

Histórico de várias versões, desfazer exclusão ou cadastro, refazer uma restauração e alterar dados de execuções.
