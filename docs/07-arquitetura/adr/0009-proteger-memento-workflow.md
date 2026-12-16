# ADR-0009 — Proteger e restaurar o memento de workflow atomicamente

- **Status:** aceito
- **Data:** 2026-12-16
- **Requisitos relacionados:** RF11, RF12, RF16, NF-SEG-02, NF-CON-01

## Contexto

O RF16 permite ao titular recuperar a definição imediatamente anterior, inclusive depois de reabrir o SQLite. Uma atualização ou restauração concorrente precisa preservar a relação entre a revisão corrente e seu estado recuperável. A definição anterior contém os mesmos dados protegidos pela criptografia em repouso. [ADR-0005](0005-proteger-definicoes-workflow.md)

## Decisão

`Workflow.criar_memento()` captura a definição imutável em um `MementoWorkflow`. O repositório mantém um memento por workflow. Ao atualizar com sucesso, ele substitui o memento pela definição que estava vigente. Ao desfazer, confere o titular e a versão esperada e chama `Workflow.restaurar(memento)`, que cria a próxima versão com a definição recuperada e a mesma identidade. A mutação grava essa versão e consome o memento. A exclusão do workflow também remove o estado recuperável.

A coleção RAM mantém a verificação e a troca de ambos os estados sob o mesmo lock. A coleção SQLite faz a mudança na mesma transação. A tabela `mementos` guarda o envelope cifrado e a versão restaurável por `workflow_id`, com remoção em cascata ao excluir o workflow. `CodificadorWorkflow` usa AES-256-GCM e a chave de workflows da instalação. Os dados associados do memento contêm uma finalidade própria, o proprietário, o identificador do workflow e a versão corrente em que a restauração é permitida. Na restauração, a coleção autentica a definição corrente e o memento antes de gravar. [RF16](../../../openspec/specs/workflows/spec.md#requirement-rf16--desfazer-a-última-atualização-de-workflow) · [NF-SEG-02](../../../openspec/specs/rnf/seguranca/spec.md#requirement-nf-seg-02--proteger-definições-de-workflow-em-sqlite)

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Histórico de todas as definições | O RF16 pede apenas a última atualização. Um histórico estenderia a retenção de definições sensíveis. |
| Gravar a definição corrente e o memento em etapas independentes | Uma falha ou outra mutação entre as etapas poderia associar uma definição anterior à versão errada. |
| Reutilizar o contexto criptográfico da definição corrente | Um contexto próprio vincula o conteúdo cifrado do memento à sua finalidade e à versão elegível para restauração. |

## Consequências

- Falhas de acesso, conflito de versão e falhas de armazenamento preservam o estado anterior à operação. A primeira atualização bem-sucedida na nova versão disponibiliza um memento para workflows de bancos legados.
- O banco pode guardar uma definição cifrada adicional por workflow. A recuperação continua dependente da chave original da instalação.
