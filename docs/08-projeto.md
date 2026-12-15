# Projeto detalhado

## 1. Divisão de pacotes

| Pacote | Responsabilidade |
|---|---|
| `qorc.ui` | Composição local, menu, leitura de entradas e JSON, apresentação dos resultados e retenção do token em memória. |
| `qorc.business.control` | Fachada, autenticação, sessões, operações administrativas de contas e operações de workflows por titular. |
| `qorc.business.model` | Contas, identidades, eventos de autenticação, definições de workflows e validações. |
| `qorc.infra` | Coleções de contas e workflows em RAM e SQLite, registro de eventos e criptografia autenticada das definições em SQLite. |

Os testes ficam em `tests/`. A CLI seleciona as coleções na inicialização e usa a fachada para chamar o negócio. [Arquitetura](07-arquitetura/)

## 2. Diagrama de classes de projeto

O [diagrama de classes](08-projeto.puml) mostra a fachada, os controles, as entidades, as exceções e as coleções concretas. A composição usa o mesmo modo para contas, eventos e workflows. No modo SQLite, as coleções compartilham o caminho do banco. [ADR-0001](07-arquitetura/adr/0001-persistencia-substituivel.md)

## 3. Fachada, sessão e autorização

A CLI abre uma composição por processo com `FacadeSingletonController.compor`. A fachada delega aos controles e recebe o token em cada operação protegida. O controle de autenticação verifica login e senha e mantém a sessão em memória. O controle de usuários exige o papel `ADMIN` para cadastrar e listar contas. Cada coleção permite inicializar o primeiro administrador enquanto estiver vazia.

O controle de workflows obtém o identificador da conta por `ControleAutenticacao.exigir_identidade(token)`. A criação utiliza essa conta como proprietária, e as outras consultas e mutações usam seu escopo. A indisponibilidade de um identificador é a mesma quando ele está ausente ou pertence a terceiro. Uma conta administrativa acessa os próprios workflows. [ADR-0002](07-arquitetura/adr/0002-sessao-administrativa-local.md) · [ADR-0004](07-arquitetura/adr/0004-compor-fachada-unica.md)

## 4. Eventos de acesso

O controle de autenticação grava o evento antes de abrir a sessão. O evento contém instante em UTC, ação, sucesso e identificador quando a conta é localizada. Os eventos gravados em SQLite persistem ao encerrar o processo. [ADR-0003](07-arquitetura/adr/0003-registrar-tentativas-autenticacao.md)

## 5. Definição e persistência de workflow

`Workflow` possui identificador, proprietário, versão e uma `DefinicaoWorkflow` imutável. A definição contém nome, descrição opcional e uma ou mais `DefinicaoTarefa`. A validação confere campos e dependências e rejeita referências inválidas, duplicatas e ciclos. A execução e a verificação da sintaxe OpenQASM ficam para a integração de backends. A alteração usa `AlteracaoWorkflow` para reunir a versão esperada e a definição inteira que substitui a anterior.

A coleção RAM protege a leitura da versão e a mutação com o mesmo lock. A coleção SQLite usa transações para essas operações e persiste o conteúdo com `CodificadorWorkflow`. Uma alteração aceita incrementa a versão e mantém o identificador e o proprietário. A exclusão remove a definição corrente. A listagem devolve identificador, nome e versão. A contagem usa apenas o escopo da conta e funciona sem a chave de definições. [ADR-0005](07-arquitetura/adr/0005-proteger-definicoes-workflow.md)

## Dependências

- `argon2-cffi` 25.1.0 verifica senhas, calcula hashes Argon2id e gera o salt individual de cada senha.
- `cryptography` 51.0.1 cifra e autentica as definições em SQLite com AES-256-GCM.
- `pytest` 9.2.0 e `ruff` 0.17.7 são usados nas verificações de desenvolvimento.
