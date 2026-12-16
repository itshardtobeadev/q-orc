# Design — Relatório de acessos

## Context

O RF08 registra eventos de autenticação em RAM e SQLite. O relatório usa esse histórico, inclusive eventos de bancos da versão 0.2.0. A sessão continua sendo a origem da autorização administrativa.

## Decisions

### Repository e Abstract Factory

A camada de negócio declara contratos para usuários, workflows e eventos de acesso. O contrato de eventos cobre o registro e a consulta no período. A infraestrutura fornece uma fábrica por modo, cada uma responsável por criar uma família coerente. As coleções SQLite compartilham o mesmo caminho e preservam o esquema e a referência do evento à conta. A família RAM tem duração igual à da aplicação. A composição liga os controles a essas portas e deixa a seleção do modo na entrada da aplicação.

### Template Method e Adapter

A geração segue a mesma sequência para todos os formatos. O controle exige uma sessão administrativa, consulta o repositório e chama o gerador. O método de negócio transforma os eventos do período em um resumo imutável. O gerador chama o ponto de extensão de renderização com esse resumo e devolve o documento. HTML e PDF são as primeiras implementações. O PDF usa uma biblioteca de geração de documentos. O HTML escapa o conteúdo incluído no documento.

Na conclusão da geração, o controle aciona uma porta de registro de diagnóstico. Um Adapter da infraestrutura mapeia a operação ao logger de Python. A mensagem identifica a geração do relatório. O histórico do RF08 permanece a fonte das estatísticas.

### Uso e extensão

A CLI solicita datas ISO e oferece a exportação em HTML ou PDF. Os dois formatos exibem o mesmo resumo agregado. A composição pública recebe uma fábrica de persistência e um registro de geradores por formato. A aplicação pode registrar uma subclasse que implemente `renderizar(resumo)` e selecioná-la pelo nome do formato na mesma operação da fachada. Um teste vai exercitar essa extensão pela fachada e o guia vai mostrar como reproduzi-la. A composição do negócio segue as decisões da [persistência](../../../../docs/07-arquitetura/adr/0001-persistencia-substituivel.md) e da [fachada](../../../../docs/07-arquitetura/adr/0004-compor-fachada-unica.md).

## Risks / Trade-offs

Datas usam UTC para evitar ambiguidades de fuso e horário de verão. Cada tentativa registrada conta uma vez. A contagem de contas distintas usa identificadores de eventos aceitos. O resumo agrega os eventos no negócio para que as duas persistências e os formatos compartilhem a mesma regra.
