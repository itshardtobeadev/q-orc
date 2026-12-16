# ADR-0008 — Despachar as operações da fachada por Command

- **Status:** aceito
- **Data:** 2026-12-16
- **Requisitos relacionados:** RF05, RF06, RF09, RF10, RF11, RF12, RF13, RF15, RF16

## Contexto

`FacadeSingletonController` recebe chamadas da CLI e de aplicações Python para autenticação, usuários, workflows e relatórios. A Sprint 5 acrescenta a restauração da definição anterior de workflow e aplica Command ao despacho das operações existentes e da nova operação. [ADR-0004](0004-compor-fachada-unica.md)

## Decisão

Cada método público que aciona uma operação de negócio passa ao método interno `_despachar` o receptor, a operação e os argumentos da chamada. A fachada usa `ComandoAplicacao` para encapsular o método do controle e os argumentos. A fachada atua como invocadora na composição ativa e chama `executar()`, que devolve o resultado da operação. A autenticação, as permissões e as regras de cada operação ficam nos controles e no modelo.

A CLI e os programas Python usam os métodos públicos da fachada e passam o token nas operações protegidas. O comando é executado de forma síncrona e dura o tempo da chamada. Para desfazer, `desfazer_atualizacao_workflow` despacha ao controle de workflows uma nova solicitação, que restaura o memento persistido mediante o token, o ID do workflow e a versão esperada. [ADR-0009](0009-proteger-memento-workflow.md)

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Chamada direta da fachada a cada método dos controles | Os argumentos e o receptor ficariam dispersos nas delegações dos métodos da fachada. |
| Fila persistente de comandos | O produto local responde de forma síncrona. Uma fila acrescentaria armazenamento, expiração de tokens e tratamento de reexecução. |

## Consequências

- A fachada centraliza o ciclo de invocação. Os controles seguem responsáveis pelas operações e por suas verificações de acesso.
- Cada operação aloca um objeto de curta duração. Comandos e argumentos de autenticação ficam na memória durante a invocação.
