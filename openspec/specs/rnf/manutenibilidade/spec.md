# rnf/manutenibilidade Specification

## Purpose
Permitir o uso do gerenciamento de usuários com armazenamento volátil ou persistente sem alterar as regras de negócio.

## Requirements

### Requirement: NF-MAN-01 — Selecionar o armazenamento na inicialização

O sistema DEVE oferecer dois modos de armazenamento selecionáveis na inicialização, RAM e SQLite, com as mesmas regras de negócio de gerenciamento de usuários.

**Prioridade:** Essencial
**Casos de uso:** UC01, UC02, UC05

#### Scenario: Seleção do modo de armazenamento
- **GIVEN** o mesmo pacote da aplicação instalado
- **WHEN** o operador inicia uma execução com RAM e outra com SQLite
- **THEN** os 2 modos podem ser selecionados na inicialização com 0 alterações no código das regras de negócio

#### Scenario: Reinício em RAM
- **GIVEN** uma execução em RAM com duas contas cadastradas
- **WHEN** o mesmo modo é iniciado em um novo processo
- **THEN** o armazenamento inicial contém 0 contas daquela execução

#### Scenario: Reinício com SQLite
- **GIVEN** uma execução em SQLite com duas contas cadastradas
- **WHEN** o sistema é reiniciado e aponta para o mesmo banco
- **THEN** as 2 contas mantêm os mesmos logins e papéis
