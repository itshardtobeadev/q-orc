# Casos de uso

## 6.1 Diagrama de casos de uso

[Diagrama geral em PlantUML](casos-de-uso.puml)

O operador da instalação pode inicializar o primeiro administrador com o armazenamento vazio. As operações protegidas exigem sessão. Administradores cadastram e listam contas e emitem relatórios de acesso. Administradores e usuários comuns gerenciam os próprios workflows e podem submetê-los como jobs, listar os próprios jobs e consultar seus estados e resultados.

Na API HTTP, a pessoa autenticada também pode consultar os dispositivos configurados. O catálogo e as execuções remotas usam a fronteira do provedor. No modo remoto, a submissão aceita retorna o registro do job. O titular pode acompanhar a execução e obter os resultados com o identificador recebido. [Visão do sistema](../01-visao.md)

## Índice e rastreabilidade

| Caso de uso | Ator principal | Requisitos | Descrição detalhada |
|---|---|---|---|
| UC01 Cadastrar usuário | Administrador | RF01, RF02, RF03, NF-SEG-01, NF-CON-01, NF-MAN-01 | — |
| UC02 Listar usuários | Administrador | RF04, NF-SEG-01, NF-CON-01, NF-MAN-01, NF-USA-01 | — |
| UC03 Autenticar | Pessoa com conta | RF05, RF08, NF-SEG-01 | [UC03](UC03-autenticar.md) |
| UC04 Encerrar sessão | Pessoa com conta | RF06 | — |
| UC05 Inicializar administrador | Operador da instalação | RF02, RF03, RF07, NF-SEG-01, NF-CON-01, NF-MAN-01 | — |
| UC06 Criar workflow | Pessoa com conta | RF09, RF14, NF-SEG-02 | [UC06](UC06-criar-workflow.md) |
| UC07 Consultar workflows | Pessoa com conta | RF10, RF13, NF-SEG-02 | — |
| UC08 Atualizar workflow | Pessoa com conta | RF11, RF14, NF-SEG-02 | [UC08](UC08-atualizar-workflow.md) |
| UC09 Excluir workflow | Pessoa com conta | RF12, NF-SEG-02 | — |
| UC10 Gerar relatório de estatísticas de acesso | Administrador | [RF15](../../openspec/specs/relatorios-de-acesso/spec.md), RF08 | — |
| UC11 Desfazer a última atualização de workflow | Pessoa com conta | [RF16](../../openspec/specs/workflows/spec.md#requirement-rf16--desfazer-a-última-atualização-de-workflow), NF-SEG-02 | — |
| UC12 Submeter job | Pessoa com conta | [Visão da execução](../01-visao.md#23-visão-geral-do-sistema) | — |
| UC13 Consultar estado e resultados do job | Pessoa com conta | [Visão da execução](../01-visao.md#23-visão-geral-do-sistema) | — |
| UC14 Listar jobs | Pessoa com conta | [Visão da execução](../01-visao.md#23-visão-geral-do-sistema) | — |
| UC15 Consultar catálogo de dispositivos | Pessoa com conta | [Visão da execução](../01-visao.md#23-visão-geral-do-sistema) | — |

UC07 reúne a listagem, a consulta detalhada e a contagem no escopo da conta autenticada. Os [requisitos e cenários de aceitação](../../openspec/specs/) ficam no OpenSpec.
