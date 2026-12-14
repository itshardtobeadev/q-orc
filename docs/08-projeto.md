# Projeto detalhado

## 1. Divisão de pacotes

| Pacote | Responsabilidade |
|---|---|
| `qorc.ui` | Menu, leitura das entradas e apresentação dos dados na CLI. |
| `qorc.business.model` | Representação de usuário, papel e dados de listagem. |
| `qorc.business.control` | Cadastro, proteção da senha e consulta dos usuários. |
| `qorc.infra` | Coleções de usuários em RAM e SQLite. |

Os testes ficam em `tests/`. A CLI usa as operações da camada de negócio, que recebe as operações da coleção na inicialização.

## 2. Diagrama de classes de projeto

O [diagrama](08-projeto.puml) mostra os controles, as exceções e as coleções de usuários disponíveis. O controle recebe as operações da coleção escolhida pela CLI, conforme o [ADR-0001](07-arquitetura/adr/0001-persistencia-substituivel.md).

## Dependências

- `argon2-cffi` 25.1.0 implementa o hash Argon2id e gera o salt individual de cada senha.
- `pytest` 9.2.0 e `ruff` 0.17.7 são usados nas verificações de desenvolvimento.
