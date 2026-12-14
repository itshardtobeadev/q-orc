# ADR-0002 — Validar a sessão no controle de usuários

- **Status:** aceito
- **Data:** 2026-12-14
- **Requisitos relacionados:** RF01, RF04, RF05, RF06, RF07, NF-CON-01, NF-SEG-01

## Contexto

Cadastro e listagem passam a exigir uma conta administrativa. A CLI precisa iniciar uma instalação vazia e encerrar a sessão sem perder as contas.

## Decisão

O controle de autenticação guarda em memória a associação entre um token aleatório e a identidade obtida pela verificação das credenciais. Antes de cadastrar ou listar contas, o controle de usuários pede a revalidação da sessão e do papel `ADMIN` associado à conta. O logout revoga o token.

A CLI oferece a criação explícita do primeiro administrador. Cada coleção verifica se está vazia e grava a conta na mesma operação. A senha segue as regras de cadastro.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Verificar o papel só no menu | Outros pontos de entrada poderiam chamar o controle de usuários diretamente. |
| Persistir as sessões | O ciclo de acesso atual termina com o processo que abriu a sessão. |
| Consultar a coleção antes de gravar o primeiro administrador | Duas execuções poderiam observar o armazenamento vazio e gravar duas contas iniciais. |

## Consequências

- Cada instância mantém suas sessões. Ao reiniciar a CLI com SQLite, as contas são recuperadas e o usuário precisa entrar novamente.
- A instalação usa o arquivo SQLite sob as permissões do sistema operacional. O código que roda no mesmo processo compartilha esse acesso.
