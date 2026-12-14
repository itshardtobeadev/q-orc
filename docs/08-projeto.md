# Projeto detalhado

## 1. Divisão de pacotes

| Pacote | Responsabilidade |
|---|---|
| `qorc.ui` | Menu, leitura das entradas e apresentação dos dados na CLI. |
| `qorc.business.model` | Representação de usuário, papel, identidade verificada e dados de listagem. |
| `qorc.business.control` | Cadastro, consulta de usuários e verificação de credenciais. |
| `qorc.infra` | Coleções de usuários em RAM e SQLite. |

Os testes ficam em `tests/`. A CLI usa as operações da camada de negócio, que recebe as operações da coleção na inicialização.

## 2. Diagrama de classes de projeto

O [diagrama](08-projeto.puml) mostra os controles, as exceções e as coleções de usuários disponíveis. O controle recebe as operações da coleção escolhida pela CLI, conforme o [ADR-0001](07-arquitetura/adr/0001-persistencia-substituivel.md).

## 3. Verificação de credenciais

O controle recebe a operação de busca por login da coleção. Ele aplica o mesmo tratamento de login do cadastro e verifica a senha original com Argon2id. Em caso de sucesso, devolve o identificador, o login e o papel da conta. Login inexistente e senha incorreta recebem a mesma mensagem. O uso pela CLI depende da integração com sessão e permissões.

## Dependências

- `argon2-cffi` 25.1.0 verifica senhas, calcula hashes Argon2id e gera o salt individual de cada senha.
- `pytest` 9.2.0 e `ruff` 0.17.7 são usados nas verificações de desenvolvimento.
