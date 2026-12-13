# rnf/confiabilidade Specification

## Purpose
Preservar as contas já gravadas quando operações sobre o armazenamento permanente falham.

## Requirements

### Requirement: NF-CON-01 — Tratar falhas de armazenamento

O sistema DEVE tratar falhas de leitura ou gravação no armazenamento permanente, informar que a operação falhou e preservar as contas gravadas antes da falha.

**Prioridade:** Essencial
**Casos de uso:** UC01, UC02, UC05

#### Scenario: Falha durante o cadastro
- **GIVEN** uma conta administrativa e duas contas já gravadas em SQLite e uma falha de gravação
- **WHEN** um administrador tenta cadastrar outra conta e o armazenamento volta a funcionar
- **THEN** a operação reporta 1 erro, deixa 0 novos cadastros e preserva as 3 contas já gravadas

#### Scenario: Falha durante a listagem
- **GIVEN** uma sessão administrativa ativa e o armazenamento SQLite indisponível para leitura
- **WHEN** o administrador solicita a listagem de contas
- **THEN** a operação reporta 1 erro de leitura e produz 0 listagens de sucesso
