# Elicitação de requisitos

## 4.1 Análise documental

| Campo | Registro |
|---|---|
| Data | 13/12/2026 (UTC) |
| Ambiente | Consulta remota ao repositório da disciplina e à documentação oficial de AWS IAM, OWASP, Qiskit e Amazon Braket |
| Responsável | Miguel Lisboa, responsável pelo projeto |
| Registro | [Fontes e achados](03-elicitacao/anexos/analise-documental.md) |

A análise documental serviu para separar as exigências da primeira entrega das decisões do q-orc. Foram lidos o cronograma, o modelo de requisito e as políticas de senha. Em seguida, as APIs e a documentação das duas bibliotecas orientaram a escolha dos circuitos e dos dados a observar no experimento.

O cronograma exige cadastro, listagem, validações e persistência selecionável. A análise também confirmou quais símbolos entram na regra de senha e apontou que os simuladores fornecem resultados com contratos próprios.

## 4.2 Prototipação exploratória

| Campo | Registro |
|---|---|
| Data | 13/12/2026 (UTC) |
| Ambiente | Terminal Linux x86-64, Python em ambiente virtual isolado, simulação em CPU |
| Responsável | Miguel Lisboa, responsável pelo projeto |
| Registro | [Procedimento e resultados](03-elicitacao/anexos/prototipacao-exploratoria.md) |

O experimento conferiu o que cada simulador devolve para circuitos equivalentes. Foram submetidos dois circuitos de dois qubits por simulador, com 128 shots por circuito e medições explícitas. Também foi testada a construção de um circuito com índice inválido em cada biblioteca.

Ao inverter um único qubit, os simuladores devolveram chaves de contagem em ordens diferentes. A inversão dos qubits nos dois casos de teste permitiu associar cada caractere ao qubit medido. As duas bibliotecas também rejeitaram os índices inválidos.

A execução e a coleta de resultados ocorreram em terminal com assistência automatizada, sem participantes externos. A aceitação da prototipação como segunda técnica permanece pendente de confirmação pelo professor.

## 4.3 Considerações finais

As fontes da disciplina definem o núcleo a especificar na primeira entrega. O experimento delimitou o que uma futura integração de simuladores terá de normalizar. Os resultados técnicos não medem usabilidade nem validam necessidades com usuários.

### Rastreabilidade problema → requisito

| Problema | Requisitos ou escopo relacionados |
|---|---|
| P1 — Atribuição e restrição de operações administrativas | RF01, RF04, RF05, RF06, RF07 e NF-USA-01 |
| P2 — Tratamento de credenciais | RF02, RF03, RF05 e NF-SEG-01 |
| P3 — Escolha de armazenamento e tratamento de falhas | NF-CON-01 e NF-MAN-01 |
| P4 — Diferenças no resultado dos simuladores | [Visão geral, §2.3](01-visao.md#23-visão-geral-do-sistema) e [prototipação exploratória](03-elicitacao/anexos/prototipacao-exploratoria.md) |

Os IDs apontam para as [especificações do q-orc](../openspec/specs/).

## Apêndice da evolução remota

A consulta técnica de 17/12/2026 (UTC) ampliou a análise documental para incluir orquestradores e SDKs de execução remota. Os achados sobre catálogo, submissão e recuperação por identificador fundamentam o problema P5 da visão. [Referências da orquestração remota](03-elicitacao/anexos/referencias-orquestracao-remota.md) · [Visão do sistema](01-visao.md#22-problemas-identificados)
