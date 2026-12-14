# rnf/usabilidade Specification

## Purpose
Facilitar a consulta de contas cadastradas na interface de linha de comando.

## Requirements

### Requirement: NF-USA-01 — Listar contas em uma ação

O sistema DEVE oferecer uma opção direta para listar contas na CLI após o acesso administrativo.

**Prioridade:** Importante
**Casos de uso:** UC02

#### Scenario: Acesso à listagem após autenticação
- **GIVEN** um administrador autenticado com acesso às opções administrativas
- **WHEN** ele seleciona a listagem de usuários
- **THEN** a CLI exibe a lista em no máximo 1 ação de seleção
