## MODIFIED Requirements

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
