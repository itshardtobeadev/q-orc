# Relatórios de acesso

## Purpose

Apresentar estatísticas agregadas das tentativas de autenticação no período escolhido por uma sessão administrativa.

## Requirements

### Requirement: RF15 — Gerar relatório de estatísticas de acesso

O sistema DEVE permitir que uma sessão administrativa gere um relatório HTML ou PDF por período em UTC, da meia-noite inicial (inclusiva) à meia-noite final (exclusiva). O documento DEVE indicar as datas e apenas os totais de autenticações aceitas, de rejeitadas (inclusive sem conta identificada) e de contas distintas com ao menos uma autenticação aceita.

**Prioridade:** Essencial
**Casos de uso:** UC10

#### Scenario: Estatísticas no intervalo solicitado
- **GIVEN** um administrador autenticado, duas autenticações aceitas da mesma conta e uma de outra conta no intervalo, além de duas rejeições no intervalo, uma delas sem conta identificada
- **WHEN** o administrador gera o relatório em HTML e PDF
- **THEN** os dois documentos indicam o período em UTC e mostram 3 autenticações aceitas, 2 rejeitadas e 2 contas distintas autenticadas

#### Scenario: Limites do período em UTC
- **GIVEN** uma tentativa imediatamente anterior à data inicial, uma na meia-noite inicial e uma na meia-noite final em UTC
- **WHEN** o administrador gera o relatório
- **THEN** somente a tentativa da meia-noite inicial entra nas estatísticas

#### Scenario: Período sem tentativas
- **GIVEN** um intervalo válido sem eventos de autenticação
- **WHEN** o administrador gera o relatório
- **THEN** o documento apresenta 0 autenticações aceitas, 0 rejeitadas e 0 contas distintas autenticadas

#### Scenario: Sessão sem permissão
- **GIVEN** uma pessoa sem sessão válida ou com sessão de usuário comum
- **WHEN** ela tenta gerar o relatório
- **THEN** o sistema recusa a operação, consulta 0 eventos e gera 0 documentos

#### Scenario: Período ou formato inválido
- **GIVEN** uma sessão administrativa e uma data inválida, um intervalo vazio ou invertido, ou um formato sem suporte na interface
- **WHEN** a pessoa solicita o relatório
- **THEN** o sistema informa o erro e gera 0 documentos
