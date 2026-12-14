# rnf/seguranca Specification

## Purpose
Proteger as senhas de autenticação durante a entrada na CLI, no armazenamento e nas saídas do gerenciamento de usuários.

## Requirements

### Requirement: NF-SEG-01 — Proteger senhas e hashes

O sistema DEVE armazenar senhas apenas como hashes Argon2id com salt individual. O sistema NÃO DEVE expor senhas ou hashes em listagens, mensagens de erro, registros de log ou retornos das operações públicas.

**Prioridade:** Essencial
**Casos de uso:** UC01, UC02, UC03, UC05

Decisão de projeto orientada pela [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

#### Scenario: Armazenamento de senha
- **GIVEN** duas contas de teste cadastradas com a mesma senha válida
- **WHEN** o armazenamento configurado é inspecionado
- **THEN** são encontradas 0 senhas em texto claro e 2 hashes Argon2id com salts distintos

#### Scenario: Saídas do gerenciamento de usuários
- **GIVEN** credenciais de teste conhecidas e contas cadastradas
- **WHEN** são inspecionados a listagem, os retornos da API, os erros de validação e autenticação e os logs
- **THEN** aparecem 0 ocorrências dos valores das senhas ou dos hashes armazenados

#### Scenario: Digitação da senha na interface
- **GIVEN** uma operação da CLI que solicita a senha
- **WHEN** a pessoa informa a senha no terminal
- **THEN** a entrada exibe 0 caracteres da senha digitada
