# ADR-0006 — Usar Repository e Abstract Factory para a persistência

- **Status:** aceito
- **Data:** 2026-12-16
- **Requisitos relacionados:** RF01, RF04, RF05, RF07, RF08, RF09, RF10, RF11, RF12, RF13, RF15, NF-MAN-01, NF-CON-01

## Contexto

Contas, eventos de acesso e workflows têm operações de armazenamento em RAM e SQLite. Com o RF15, os eventos precisam de consulta por intervalo além da gravação na autenticação. A composição deve selecionar o modo para todas as entidades na inicialização. Bancos da versão 0.2.0 precisam continuar disponíveis para a autenticação e para a leitura de eventos históricos.

## Decisão

`qorc.business.repositorios` declara `RepositorioUsuarios`, `RepositorioEventosAcesso` e `RepositorioWorkflows` como contratos estruturais. As coleções da infraestrutura implementam as operações do seu contrato. O repositório de eventos registra cada tentativa e consulta o intervalo de início inclusivo e fim exclusivo em UTC. Tarefas fazem parte da definição persistida pelo repositório de workflows.

`FabricaRepositoriosRAM` e `FabricaRepositoriosSQLite` realizam o contrato `FabricaRepositorios`. Cada fábrica cria um conjunto `Repositorios` com o mesmo modo. A composição via `compor_aplicacao` injeta as dependências nos controles. A fábrica SQLite fornece um caminho comum às coleções, usa o esquema existente e mantém a configuração de criptografia de workflows no `CodificadorWorkflow`. [ADR-0001](0001-persistencia-substituivel.md) · [ADR-0003](0003-registrar-tentativas-autenticacao.md) · [ADR-0005](0005-proteger-definicoes-workflow.md)

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Conservar uma seleção de coleção por entidade na CLI | A interface teria de combinar os modos e passar a configuração do banco a cada coleção. |
| Um repositório para contas, eventos e workflows | Um único contrato misturaria operações de entidades com ciclos de vida e consultas distintos. |

## Consequências

- Uma mudança no mecanismo de armazenamento é tratada nos repositórios e na fábrica da infraestrutura. O conjunto criado também pode ser fornecido por outra fábrica que realize o mesmo contrato.
- Os contratos precisam evoluir junto com as operações do negócio. Novas operações devem ser exercitadas nas duas famílias para manter sua equivalência.
