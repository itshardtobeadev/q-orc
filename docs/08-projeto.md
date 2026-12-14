# Projeto detalhado

## 1. Divisão de pacotes

| Pacote | Responsabilidade |
|---|---|
| `qorc.ui` | Menu, leitura das entradas e apresentação dos dados na CLI. |
| `qorc.business.model` | Representação de contas, identidades autenticadas e eventos de acesso. |
| `qorc.business.control` | Autenticação, sessões, cadastro e consulta de usuários. |
| `qorc.infra` | Armazenamento de contas e eventos de acesso em RAM e SQLite. |

Os testes ficam em `tests/`. A CLI usa as operações da camada de negócio, que recebe as operações da coleção na inicialização.

## 2. Diagrama de classes de projeto

O [diagrama](08-projeto.puml) mostra os controles, as exceções e as coleções de usuários disponíveis. O controle recebe as operações da coleção escolhida pela CLI, conforme o [ADR-0001](07-arquitetura/adr/0001-persistencia-substituivel.md).

## 3. Sessão e acesso administrativo

O controle de autenticação usa o mesmo tratamento de login do cadastro e verifica a senha original com Argon2id. Login inexistente e senha incorreta recebem a mesma mensagem. Quando a pessoa entra, a CLI guarda o token da sessão em memória e o apresenta nas operações administrativas.

O controle de usuários confere a sessão e o papel da conta antes de cadastrar ou listar. Cada coleção grava o primeiro administrador apenas enquanto estiver vazia, conforme o [ADR-0002](07-arquitetura/adr/0002-sessao-administrativa-local.md).

## 4. Eventos de acesso

O controle de autenticação entrega o evento ao armazenamento selecionado antes de abrir uma sessão. Os eventos gravados em SQLite podem ser recuperados em outro processo. A gravação e os dados usados estão descritos no [ADR-0003](07-arquitetura/adr/0003-registrar-tentativas-autenticacao.md).

## Dependências

- `argon2-cffi` 25.1.0 verifica senhas, calcula hashes Argon2id e gera o salt individual de cada senha.
- `pytest` 9.2.0 e `ruff` 0.17.7 são usados nas verificações de desenvolvimento.
