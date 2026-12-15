# [UC08] Atualizar workflow

Substituir a definição completa de um workflow próprio com controle de versão.

| Campo | Valor |
|---|---|
| **Ator** | Titular da conta, administradora ou usuária comum |
| **Prioridade** | Essencial |
| **Requisitos** | RF11, RF14, NF-SEG-02 |
| **Interfaces** | [TL03](../06-interface/README.md#tl03--atualizar-workflow) |

**Entradas e pré-condições**

- A pessoa tem sessão válida e informa identificador, versão esperada e caminho de um arquivo JSON com a nova definição completa.
- Em SQLite, o processo recebe a chave que protege a definição armazenada.

**Saídas e pós-condições**

- Uma atualização bem-sucedida mantém o identificador e o proprietário e incrementa a versão em 1.
- Uma recusa preserva a definição e a versão gravadas.

## Fluxo principal

1. A pessoa seleciona **9. Atualizar workflow**.
2. A CLI verifica a sessão e solicita identificador, versão esperada e caminho do JSON, nessa ordem.
3. A pessoa informa os dados e a CLI lê a definição.
4. O sistema valida os campos e o grafo da nova definição.
5. O sistema localiza o workflow no escopo da conta, compara a versão atual com a esperada e grava a nova definição com incremento de versão na mesma operação atômica. Em SQLite, a operação autentica o conteúdo anterior e cifra a nova versão.
6. A CLI confirma a atualização e mostra a nova versão.

## Fluxos secundários

**FE1 — Sessão indisponível (passo 2 ou 5)**

1. O sistema solicita autenticação e encerra a operação.

**FE2 — Entrada ou definição inválida (passos 2 a 4)**

1. A CLI informa o erro de leitura, de formato ou de validação.
2. A pessoa pode corrigir a entrada e selecionar a opção novamente.

**FE3 — Workflow indisponível (passo 5)**

1. A CLI apresenta a mesma indisponibilidade para um identificador inexistente e um workflow de outra conta.

**FE4 — Conflito de versão (passo 5)**

1. O sistema informa o conflito e mantém a gravação mais recente.
2. A pessoa pode listar ou consultar os próprios workflows para conferir a versão corrente antes de tentar atualizar novamente.

**FE5 — Falha de chave, integridade ou armazenamento (passo 5)**

1. A CLI informa que a operação falhou. O armazenamento preserva a definição gravada.
