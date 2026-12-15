# [UC03] Autenticar

Abrir uma sessão local vinculada à conta e ao papel da pessoa.

| Campo | Valor |
|---|---|
| **Ator** | Pessoa com conta, administradora ou usuária comum |
| **Prioridade** | Essencial |
| **Requisitos** | RF05, RF08, NF-SEG-01 |
| **Interfaces** | [TL01](../06-interface/README.md#tl01--entrar) |

**Entradas e pré-condições**

- O menu está aberto e a pessoa informa login e senha de uma conta cadastrada.
- Para abrir uma sessão, a CLI precisa estar sem sessão ativa e o terminal precisa permitir digitar a senha sem eco.

**Saídas e pós-condições**

- Em caso de sucesso, o sistema registra o evento em UTC e a CLI guarda o token da sessão em memória.
- Uma tentativa processada com credenciais inválidas registra a rejeição e mantém a sessão fechada. Uma falha de armazenamento impede a abertura.

## Fluxo principal

1. A pessoa seleciona **2. Entrar** no menu.
2. O sistema solicita login e senha com digitação da senha sem eco.
3. A pessoa informa as credenciais.
4. O sistema verifica as credenciais e identifica a conta e seu papel.
5. O sistema grava um evento de autenticação com instante UTC, resultado e identificador da conta.
6. O sistema abre a sessão. A CLI confirma a entrada e retorna ao menu.

## Fluxos secundários

**FA1 — Sessão ativa (passo 1)**

1. A CLI orienta a encerrar a sessão atual antes de entrar novamente e retorna ao menu.

**FE1 — Entrada de senha indisponível (passo 2)**

1. Se o terminal impedir a digitação segura, a CLI informa o problema, recusa a operação e retorna ao menu.

**FE2 — Credenciais rejeitadas (passo 4)**

1. O sistema registra o evento de rejeição, com o identificador apenas se a conta foi localizada.
2. A CLI exibe «Login ou senha inválidos.» tanto para login inexistente quanto para senha incorreta e retorna ao menu.

**FE3 — Falha de armazenamento (passo 4, passo 5 ou FE2)**

1. A CLI informa a falha. A sessão fica fechada e os eventos já gravados são preservados.
