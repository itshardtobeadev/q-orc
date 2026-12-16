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

### Requirement: NF-SEG-02 — Proteger definições de workflow em SQLite

O sistema DEVE armazenar o nome, a descrição e a definição das tarefas de cada workflow em SQLite com criptografia autenticada. A proteção DEVE abranger também a definição anterior usada pelo desfazer. A chave fica fora do banco. Após o primeiro cadastro, o banco DEVE reconhecer a chave configurada mesmo após a exclusão dos workflows. A falta da chave ou a falha de autenticação impede a consulta, o cadastro ou a alteração dos dados protegidos.

**Prioridade:** Essencial
**Casos de uso:** UC06, UC07, UC08, UC09, UC11

#### Scenario: Definição armazenada e reaberta
- **GIVEN** um workflow com dados de teste conhecidos, a chave configurada e o armazenamento SQLite
- **WHEN** o sistema grava a definição e a reabre com a mesma chave
- **THEN** a inspeção do banco encontra 0 ocorrências em texto claro dos marcadores da definição e a consulta autorizada recupera 1 definição igual à original

#### Scenario: Chave ausente, incorreta ou definição alterada
- **GIVEN** um workflow gravado em SQLite e a chave ausente ou incorreta, ou um conteúdo criptografado alterado
- **WHEN** o titular tenta consultar ou alterar a definição afetada
- **THEN** o sistema devolve 0 definições e grava 0 alterações, com uma mensagem segura

#### Scenario: Cadastro com uma chave diferente
- **GIVEN** um banco SQLite já vinculado a uma chave e uma chave configurada diferente da original
- **WHEN** uma conta autenticada tenta cadastrar um workflow
- **THEN** o sistema grava 0 workflows e preserva os dados e o vínculo à chave original, inclusive em um banco que teve seus workflows excluídos

#### Scenario: Definição anterior cifrada no SQLite
- **GIVEN** um workflow atualizado em SQLite com marcadores conhecidos na definição anterior
- **WHEN** o banco é inspecionado e depois a conta titular pede a restauração após adulteração do conteúdo anterior
- **THEN** há 0 ocorrências dos marcadores em texto claro e a restauração grava 0 alterações
