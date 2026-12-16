# ADR-0004 — Compor uma fachada única por processo

- **Status:** aceito
- **Data:** 2026-12-15
- **Requisitos relacionados:** RF05, RF06, RF09, RF10, RF11, RF12, RF13, NF-MAN-01

A Sprint 4 compõe a fachada com `compor_aplicacao` e inclui o controle de relatórios. [Projeto detalhado](../../08-projeto.md)

A Sprint 5 mantém o ciclo de vida da fachada e despacha as operações de negócio por Command. [ADR-0008](0008-despachar-operacoes-por-command.md)

## Contexto

A Sprint 3 reúne autenticação, operações de contas e operações de workflows. A interface precisa de um ponto de entrada comum. A mesma identificação de sessão deve ser usada pelos controles, com armazenamento escolhido na inicialização.

## Decisão

`FacadeSingletonController` combina Facade e Singleton. Expõe as operações de autenticação, contas e workflows e delega aos três controles. A CLI configura as coleções RAM ou SQLite e abre a composição com `FacadeSingletonController.compor(autenticacao, controle_usuarios, controle_workflows)`. O gerenciador de contexto permite uma única composição ativa no processo e a libera ao sair, inclusive quando ocorre uma exceção.

Cada operação protegida recebe o token explicitamente. O controle de autenticação detém o registro de sessões. O controle de usuários aplica a autorização administrativa e o de workflows obtém a identidade ativa para delimitar a operação ao titular. A fachada retorna a contagem por titular com `contar_workflows(token)`.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| CLI chamar cada controle diretamente | Cada interface teria de conhecer os controles e coordenar suas chamadas. |
| Criar a fachada como efeito da importação do módulo | A inicialização precisa receber modo de armazenamento, controles e configuração explicitamente. |
| Manter a sessão corrente como estado da fachada | Chamadas de pessoas diferentes precisariam compartilhar um token implícito. |

## Consequências

- A CLI usa uma instância de fachada durante a execução. Uma composição posterior pode fornecer controles e coleções novos.
- Os testes podem montar composições independentes e verificar delegação sem compartilhar sessões.
- A unicidade vale para o processo local. Processos distintos que usam o mesmo SQLite mantêm sessões próprias e dependem das transações para coordenar gravações.
