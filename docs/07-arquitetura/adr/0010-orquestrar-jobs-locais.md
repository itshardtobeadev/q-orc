# ADR-0010 — Orquestrar jobs locais com extensões de execução

- **Status:** aceito
- **Data:** 2026-12-16
- **Casos de uso relacionados:** UC12, UC13 e UC14

## Contexto

Um workflow pode ser editado ou excluído depois de ser submetido. Cada job precisa manter o vínculo com a versão que executou e guardar seus próprios resultados. Aer e Braket expõem identificadores e convenções de medição distintos. A política de escolha do backend e os consumidores de progresso também variam entre composições. [Visão](../../01-visao.md#23-visão-geral-do-sistema)

## Decisão

O controle de jobs captura o workflow imutável no momento da submissão e grava o job antes de executar as tarefas. Ele usa uma ordenação topológica para respeitar as dependências e aguarda a coleta de cada tarefa antes de avançar. O modelo `Job` delega as transições aos objetos de estado. Os repositórios RAM e SQLite guardam o histórico de jobs por titular e verificam a revisão a cada atualização. O SQLite cifra e autentica a definição submetida e os resultados com a chave da instalação. A autenticação do envelope vincula finalidade, titular, ID e revisão do job.

A composição recebe backends, uma estratégia de seleção e observadores opcionais. O controle filtra por compatibilidade antes de consultar a Strategy e valida sua escolha. `BackendExecucao` separa a verificação de compatibilidade da submissão que devolve um identificador e uma função de coleta. `BackendAer` e `BackendBraket` implementam o contrato para um subconjunto comum de OpenQASM 3.0 e normalizam a ordem dos bits das contagens. O motor registra o identificador externo recebido antes de chamar a coleta. O controle publica eventos de progresso com identificadores e estado. O repositório mantém o registro do job. [Guia Python](../../09-guia-python.md#executar-um-workflow-com-aer-e-braket)

A plataforma mantém as regras de sessão e titularidade, a captura da versão, a precedência das tarefas, a filtragem por compatibilidade, as transições e a persistência. A Strategy, os observadores e os adaptadores de backend são pontos de extensão.

Cada repositório serializa submissões. No SQLite, `guardar_execucao` usa uma trava em um arquivo adjacente `<banco>.execucao.sqlite3`, dedicado à coordenação. O banco principal continua disponível para leitura do progresso. Ao consultar ou listar um job pendente ou em execução, o controle tenta adquirir a mesma trava sem esperar. Uma execução ativa mantém a trava. Se o controle obtiver a trava e o job continuar em estado não terminal, ele registra `INTERROMPIDO` e preserva o progresso já gravado.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Executar a definição corrente a cada consulta ao job | A atualização ou a exclusão do workflow impediria identificar a definição executada. |
| Entregar todos os backends à política de seleção | A compatibilidade precisa valer em qualquer composição, inclusive com uma política externa. |
| Processar os jobs em uma fila com workers | A execução de referência é local e sequencial. Uma fila exigiria regras de despacho, retomada e deduplicação entre processos. |

## Consequências

- A submissão local é síncrona. Cada resultado concluído e o estado terminal persistem conforme o armazenamento escolhido. A execução para na primeira falha. O controle registra interrupções capturadas ou recuperadas, preserva os resultados disponíveis e evita o reenvio automático de tarefas.
- Os simuladores são dependências opcionais. Ambos podem ser usados no mesmo processo e seus resultados seguem a mesma ordem de bits.
- O código dos plugins Python roda no processo da aplicação. A cópia da definição por job aumenta o volume do banco e depende da chave original para ser recuperada.

## Evolução do modo remoto

Este ADR registra o ciclo local síncrono. A composição com provedores usa os contratos e a recuperação dos ADRs seguintes. [ADR-0011](0011-isolar-provedores-e-fronteiras-http.md) · [ADR-0012](0012-retomar-jobs-remotos.md)
