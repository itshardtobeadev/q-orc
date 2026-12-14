# ADR-0003 — Registrar tentativas de autenticação

- **Status:** aceito
- **Data:** 2026-12-14
- **Requisitos relacionados:** RF05, RF08, NF-SEG-01, NF-CON-01

## Contexto

Os relatórios de acesso da S4 vão contar autenticações aceitas e rejeitadas e usuários autenticados distintos. Esses dados passam a ser registrados na abertura de sessões.

## Decisão

O controle de autenticação recebe do armazenamento a busca da conta e a gravação de eventos. Ele grava o resultado antes de abrir a sessão. O evento guarda a ação, o instante em UTC, o resultado e, quando a busca localiza uma conta, seu identificador. A CLI apresenta a mesma mensagem para login inexistente e senha incorreta. Se a gravação falhar, a operação informa a falha de armazenamento e a sessão fica fechada.

Em RAM, os eventos duram até o encerramento do processo. Em SQLite, os eventos ficam em uma tabela no banco das contas. A referência à conta é opcional e validada no SQLite durante a gravação.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Contar mensagens da CLI | O registro ficaria dependente da interface e perderia os dados ao encerrar o processo. |
| Gravar o login informado | O identificador da conta localizada basta para calcular os relatórios. |

## Consequências

- Na reabertura do SQLite, os eventos anteriores continuam associados às contas pelo identificador.
- A abertura de sessão depende da disponibilidade do armazenamento de eventos.
