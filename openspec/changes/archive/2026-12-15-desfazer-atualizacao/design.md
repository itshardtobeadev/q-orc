# Design — Command e Memento para restauração de Workflow

## Context

O RF11 protege atualizações concorrentes com uma versão esperada. A Sprint 5 aplica a mesma condição à recuperação da definição anterior. A fachada reúne as operações de contas, workflows e relatórios.

## Decisions

### Command na fachada

A fachada transforma a chamada em um objeto que representa a operação e seus argumentos e despacha o comando ao respectivo controle. Os métodos públicos continuam sendo os pontos de entrada para a CLI e para aplicações Python. A fachada verifica a composição ativa e os receptores mantêm as verificações de sessão e autorização. Tokens e argumentos existem durante a invocação.

### Memento de Workflow

O workflow fornece um memento imutável da definição anterior. Atualização bem-sucedida substitui o memento, preserva a identidade e incrementa a versão. Uma restauração exige o identificador e a versão corrente, recupera o memento, grava a definição como a próxima versão e consome o memento. Um segundo desfazer requer outra atualização bem-sucedida.

Em RAM, o repositório valida o estado e troca a definição e o memento protegidos pelo mesmo lock. Em SQLite, o repositório faz a alteração de ambos em uma transação. A definição anterior fica cifrada e autenticada com contexto de memento vinculado ao proprietário, ao workflow e à versão na qual é possível usá-la. Na restauração, a transação verifica a chave e autentica a definição corrente e o memento antes de gravar. Alteração, exclusão e restauração preservam o estado anterior quando a transação falha. A exclusão remove o memento associado.

### Compatibilidade

Um banco legado conserva as revisões atuais e passa a oferecer o desfazer após a primeira atualização bem-sucedida na nova versão. O desenho preserva a chave de workflow da instalação e o envelope usado para as definições correntes. [Persistência](../../../../docs/07-arquitetura/adr/0006-usar-repositorios-e-fabricas.md) · [Proteção das definições](../../../../docs/07-arquitetura/adr/0005-proteger-definicoes-workflow.md)

## Risks / Trade-offs

A recuperação cobre uma única revisão anterior. Cada mutação usa a versão esperada para resolver concorrência. Erros de sessão, propriedade, versão, ausência de memento e autenticação do conteúdo impedem a restauração.
