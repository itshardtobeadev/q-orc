# [UC06] Criar workflow

Cadastrar uma definição reutilizável de tarefas quânticas para a própria conta.

| Campo | Valor |
|---|---|
| **Ator** | Titular da conta, administradora ou usuária comum |
| **Prioridade** | Essencial |
| **Requisitos** | RF09, RF14, NF-SEG-02 |
| **Interfaces** | [TL02](../06-interface/README.md#tl02--criar-workflow) |

**Entradas e pré-condições**

- A pessoa tem uma sessão válida e informa o caminho de um arquivo JSON com nome, descrição opcional e ao menos uma tarefa.
- Cada tarefa tem identificador local único, texto do programa em OpenQASM 3.0, número inteiro positivo de shots e dependências opcionais que apontam para precedentes na mesma definição.
- Em SQLite, o processo recebe a chave de workflows e, em um banco já vinculado, usa a mesma chave do primeiro cadastro.

**Saídas e pós-condições**

- Um workflow é criado com identificador gerado, proprietário obtido da sessão e versão 1.
- Se a sessão, o arquivo, a definição ou o armazenamento impedir a operação, nenhum workflow é criado.

## Fluxo principal

1. A pessoa seleciona **6. Criar workflow**.
2. A CLI verifica a sessão e pede o caminho do arquivo JSON.
3. A pessoa informa o caminho e a CLI lê a definição.
4. O sistema valida os campos, as tarefas e o grafo de dependências.
5. O sistema associa a definição à conta da sessão e grava o workflow na versão 1. Em SQLite, o conteúdo é cifrado antes da gravação.
6. A CLI confirma o cadastro e mostra o identificador gerado.

## Fluxos secundários

**FE1 — Sessão indisponível (passo 2 ou 5)**

1. O sistema solicita autenticação e encerra a operação.

**FE2 — Arquivo ou definição inválida (passo 3 ou 4)**

1. Se a leitura ou a interpretação do JSON falhar, a CLI informa o problema. Se os campos ou o grafo forem inválidos, a CLI indica a validação violada.
2. A pessoa pode corrigir o arquivo e selecionar a operação novamente.

**FE3 — Falha de chave ou de armazenamento (passo 5)**

1. A CLI informa a falha sem revelar credenciais ou dados protegidos.
2. Os registros anteriores são preservados.
