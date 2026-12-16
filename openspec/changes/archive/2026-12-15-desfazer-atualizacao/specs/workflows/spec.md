## ADDED Requirements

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
