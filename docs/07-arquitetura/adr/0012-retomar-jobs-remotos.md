# ADR-0012 — Retomar jobs remotos pelo estado persistido

- **Status:** aceito
- **Data:** 2026-12-17
- **Casos de uso relacionados:** UC12, UC13 e UC14

## Contexto

Um provedor pode aceitar uma tarefa antes de a resposta chegar ao q-orc. Após perda de resposta ou reinício, repetir a submissão sem garantia pode criar duas execuções externas para a mesma tarefa. Jobs locais da Sprint 6 usam coleta síncrona e tratam execuções abandonadas como interrompidas. [ADR-0010](0010-orquestrar-jobs-locais.md)

## Decisão

O modo remoto registra um job pendente com a versão imutável do workflow e retorna antes da execução. A chamada HTTP permite a chave de idempotência da conta. Uma repetição da mesma solicitação recupera o job correspondente. A reutilização com uma definição divergente produz erro. A autorização da conta continua nas operações de submissão, consulta e listagem.

O controle assíncrono usa o repositório de jobs para descobrir trabalho pendente e retomar execuções em andamento. O SQLite mantém o estado, os resultados, o alvo ativo e o ID externo, quando já conhecido. O controle respeita a ordem de dependências, pula resultados já gravados e consulta o ID externo existente. Cada resultado é gravado antes de liberar as tarefas dependentes. O controle aplica as transições do modelo `Job` e notifica os observadores configurados. Uma execução informada como interrompida pelo provedor ou uma espera expirada pode encerrar o job como `INTERROMPIDO`, preservando o progresso gravado.

O controle registra o alvo antes de acionar o provedor. A chave da tarefa deriva de identificadores estáveis do job e da tarefa. Se o envio ficar sem confirmação, um adaptador que se declare idempotente pode receber novamente a mesma operação para o mesmo alvo e a mesma chave. Para um adaptador sem essa garantia, o controle evita reenvio automático diante de uma submissão indeterminada. Um provedor que aceite a solicitação e devolva o ID permite retomar pelo ID mesmo quando a consulta falhar temporariamente.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Reexecutar o job após cada falha de transporte | A tarefa pode já ter chegado ao provedor e os resultados parciais podem já ter sido gravados. |
| Manter a solicitação HTTP aberta até todas as tarefas terminarem | A duração do workflow e da fila do provedor pode exceder o tempo de resposta HTTP. |
| Usar uma fila externa de comandos | O repositório existente já conserva a definição, a revisão, o estado e os resultados necessários para a retomada do protótipo. |

## Consequências

- A retomada após reinício usa o mesmo banco SQLite, a chave original e a configuração de provedores capaz de consultar os IDs gravados. O modo RAM perde o estado ao encerrar o processo.
- O progresso persistido é a fonte de consulta do cliente. Observadores oferecem notificações auxiliares, com chamadas no processo do q-orc.
- A política conservadora evita repetir envios cuja confirmação não pode ser reconciliada pelo adaptador. O emulador usa seu SQLite para retomar trabalhos pendentes e marcar como interrompidas as execuções que estavam ativas no momento de seu reinício. [Implantação](../README.md#93-arquitetura-física)
