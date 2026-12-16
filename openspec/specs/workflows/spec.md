# Gerenciamento de workflows

## Purpose

Gerenciar definições reutilizáveis de trabalho quântico por conta autenticada, com tarefas em OpenQASM, dependências e controle de versão.

## Requirements

### Requirement: RF09 — Cadastrar workflow

O sistema DEVE cadastrar um workflow com nome, descrição opcional, tarefas e dependências válidas. A sessão determina o proprietário. O sistema gera um identificador e inicia a versão em 1.

**Prioridade:** Essencial
**Casos de uso:** UC06

#### Scenario: Cadastro de um workflow quântico
- **GIVEN** uma sessão válida e duas tarefas válidas, em que a segunda depende da primeira
- **WHEN** o titular cadastra a definição
- **THEN** o sistema grava 1 workflow associado à conta da sessão, com identificador próprio, versão 1 e as duas tarefas

#### Scenario: Cadastro sem sessão
- **GIVEN** uma pessoa sem sessão válida
- **WHEN** ela tenta cadastrar um workflow
- **THEN** o sistema exige autenticação e grava 0 workflows

### Requirement: RF10 — Consultar workflows da própria conta

O sistema DEVE listar os workflows do titular da sessão com identificador, nome e versão, e exibir a definição completa na consulta por identificador do titular. A consulta de um identificador inexistente ou pertencente a outra conta DEVE devolver a mesma indisponibilidade.

**Prioridade:** Essencial
**Casos de uso:** UC07

#### Scenario: Listagem e consulta pelo titular
- **GIVEN** uma conta com dois workflows e outra com um workflow
- **WHEN** o titular da primeira conta lista seus workflows e consulta um deles
- **THEN** a lista tem 2 workflows da própria conta e a consulta devolve a definição selecionada

#### Scenario: Consulta fora do escopo da conta
- **GIVEN** uma sessão de administrador e um workflow de outra conta
- **WHEN** o administrador consulta esse identificador e um identificador inexistente
- **THEN** ambas as consultas produzem a mesma mensagem e devolvem 0 definições

### Requirement: RF11 — Atualizar workflow com controle de versão

O sistema DEVE permitir que o titular atualize a definição inteira usando o identificador e a versão esperada. Uma atualização válida preserva identificador e proprietário e incrementa a versão em 1. Versão desatualizada, sessão inválida e acesso fora da conta impedem a alteração.

**Prioridade:** Essencial
**Casos de uso:** UC08

#### Scenario: Atualização da versão corrente
- **GIVEN** uma sessão do titular e um workflow na versão 1
- **WHEN** o titular envia uma definição válida com versão esperada 1
- **THEN** o sistema substitui a definição, preserva a identidade e devolve a versão 2

#### Scenario: Atualização concorrente
- **GIVEN** dois pedidos válidos de atualização da mesma conta para a versão 1 do mesmo workflow
- **WHEN** o sistema processa os pedidos
- **THEN** 1 atualização é gravada e a outra recebe conflito de versão, preservando a definição gravada na versão 2

#### Scenario: Atualização de workflow alheio
- **GIVEN** uma sessão válida e um identificador de outra conta
- **WHEN** a sessão solicita a atualização
- **THEN** o sistema devolve a mesma indisponibilidade de um identificador inexistente e grava 0 alterações

### Requirement: RF12 — Excluir workflow da própria conta

O sistema DEVE permitir que o titular exclua um workflow pelo identificador e pela versão esperada. A exclusão só ocorre com sessão válida, vínculo à conta e versão atual.

**Prioridade:** Essencial
**Casos de uso:** UC09

#### Scenario: Exclusão pelo titular
- **GIVEN** uma sessão válida do titular e um workflow na versão informada
- **WHEN** o titular solicita a exclusão
- **THEN** a consulta do identificador retorna indisponibilidade e o workflow sai da lista da conta

#### Scenario: Exclusão fora do escopo ou desatualizada
- **GIVEN** um identificador de outra conta e um workflow próprio com versão mais recente que a esperada
- **WHEN** a sessão solicita a exclusão de cada um
- **THEN** o primeiro pedido devolve indisponibilidade, o segundo devolve conflito de versão e ambos preservam os registros existentes

### Requirement: RF13 — Contar workflows da própria conta

O sistema DEVE retornar pela fachada a quantidade de workflows existentes do titular da sessão. A contagem inclui cada workflow uma vez, independentemente da versão e do número de tarefas.

**Prioridade:** Essencial
**Casos de uso:** UC07

#### Scenario: Contagem de uma conta
- **GIVEN** uma sessão com dois workflows, um deles com várias tarefas e atualizado, e outra conta com um workflow
- **WHEN** a pessoa consulta a contagem pela fachada
- **THEN** o sistema retorna 2

#### Scenario: Contagem após exclusão
- **GIVEN** a sessão do titular de um único workflow
- **WHEN** o titular exclui o workflow e consulta a contagem
- **THEN** o sistema retorna 0

### Requirement: RF14 — Validar tarefas e dependências

O sistema DEVE aceitar uma definição com nome preenchido e ao menos uma tarefa. Cada tarefa deve ter identificador único no workflow, fonte declarada em OpenQASM 3.0 com texto não vazio e número inteiro positivo de shots. As dependências referenciam tarefas existentes, sem duplicatas, autorreferências ou ciclos.

**Prioridade:** Essencial
**Casos de uso:** UC06, UC08

#### Scenario: Tarefa incompleta ou inválida
- **GIVEN** uma definição sem tarefas, com identificador repetido, fonte vazia ou shots inválidos
- **WHEN** a sessão cadastra ou atualiza o workflow
- **THEN** o sistema indica a validação violada e grava 0 alterações

#### Scenario: Dependência inválida
- **GIVEN** uma tarefa com dependência inexistente, repetida, para si mesma ou parte de um ciclo
- **WHEN** a sessão cadastra ou atualiza o workflow
- **THEN** o sistema indica o problema nas dependências e preserva o estado anterior

### Requirement: RF16 — Desfazer a última atualização de workflow

O sistema DEVE restaurar, para o titular autenticado e com a versão esperada corrente, a definição anterior à última atualização bem-sucedida do workflow. A restauração preserva o identificador e o proprietário, incrementa a versão em 1 e consome o estado anterior. Uma falha na atualização ou na restauração preserva a definição e o estado recuperável.

**Prioridade:** Essencial
**Casos de uso:** UC11

#### Scenario: Restaurar a última atualização
- **GIVEN** um workflow próprio atualizado da versão 1 para a versão 2
- **WHEN** o titular desfaz a atualização informando a versão 2
- **THEN** o sistema grava a definição da versão 1 como versão 3, preservando identificador e proprietário

#### Scenario: Usar apenas a última atualização bem-sucedida
- **GIVEN** um workflow próprio atualizado sucessivamente para as versões 2 e 3 e uma tentativa de atualização recusada
- **WHEN** o titular desfaz a versão 3 e solicita outro desfazer na nova versão
- **THEN** a primeira operação restaura a definição da versão 2 como versão 4 e a segunda grava 0 alterações

#### Scenario: Recusar acesso ou versão inválidos
- **GIVEN** um workflow com estado anterior disponível
- **WHEN** a restauração é pedida sem sessão válida, por outra conta ou pelo titular com versão desatualizada
- **THEN** o sistema recusa cada pedido, grava 0 alterações e preserva o estado recuperável

#### Scenario: Restaurar após reabrir o SQLite
- **GIVEN** um workflow atualizado em SQLite e o banco reaberto com a mesma chave
- **WHEN** o titular desfaz a atualização com a versão corrente
- **THEN** o sistema restaura 1 definição anterior e consome o estado recuperável
