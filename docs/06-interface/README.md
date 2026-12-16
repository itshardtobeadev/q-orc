# Interface com o usuário

Os wireframes mostram interações no mesmo terminal do comando `q-orc`. Cada operação termina voltando ao menu. As entradas são exemplos.

## Menu

```text
1. Inicializar administrador
2. Entrar
3. Cadastrar usuário
4. Listar usuários
5. Encerrar sessão
6. Criar workflow
7. Listar workflows
8. Consultar workflow
9. Atualizar workflow
10. Excluir workflow
11. Contar workflows
12. Gerar relatório de acessos
13. Desfazer atualização de workflow
14. Submeter job
15. Consultar job
16. Listar jobs
0. Sair
Opção:
```

O cadastro, a listagem de contas e a geração de relatórios exigem uma sessão administrativa. As opções de workflow exigem sessão e operam sobre a própria conta. A exclusão e o desfazer pedem o identificador seguido da versão esperada. A opção 12 pede a data inicial e a data final exclusiva em `AAAA-MM-DD` (UTC), o formato `html` ou `pdf` e um caminho novo para o arquivo. [UC10 e UC11](../04-casos-de-uso/README.md#índice-e-rastreabilidade)

As opções 14 a 16 exigem sessão e operam no escopo da própria conta. A opção 14 pede o ID do workflow, a opção 15 pede o ID do job e a opção 16 lista os jobs. Use `q-orc --simuladores` para habilitar Aer e Braket. [UC12 a UC14](../04-casos-de-uso/README.md#índice-e-rastreabilidade) · [Executar workflows](../../README.md#executar-workflows)

## TL01 — Entrar

[UC03](../04-casos-de-uso/UC03-autenticar.md) · RF05, RF08, NF-SEG-01

```text
Opção: 2
Login: alice
Senha:
Sessão iniciada.
```

A digitação após `Senha:` fica sem eco. Um login inexistente ou uma senha incorreta produz «Login ou senha inválidos.». Em caso de sessão ativa, a CLI orienta a encerrá-la antes de entrar novamente.

## TL02 — Criar workflow

[UC06](../04-casos-de-uso/UC06-criar-workflow.md) · RF09, RF14, NF-SEG-02

```text
Opção: 6
Arquivo JSON do workflow: bell.json
Workflow criado: 91b69892-8b90-489a-8539-cd784b4d74b8
```

A versão inicial é 1. Sem sessão, a CLI exibe «Autenticação necessária.» antes de pedir o arquivo. Em caso de falha, o terminal informa o problema de leitura, validação ou armazenamento.

O arquivo `bell.json` deste exemplo define uma tarefa com 128 shots.

```json
{
  "nome": "Medição de Bell",
  "descricao": "Prepara e mede um par de qubits.",
  "tarefas": [
    {
      "id": "bell",
      "programa_openqasm": "OPENQASM 3.0;\ninclude \"stdgates.inc\";\nqubit[2] q;\nbit[2] c;\nh q[0];\ncx q[0], q[1];\nc[0] = measure q[0];\nc[1] = measure q[1];",
      "shots": 128,
      "dependencias": []
    }
  ]
}
```

`descricao` e `dependencias` são opcionais. Os elementos de `dependencias` são identificadores de tarefas da mesma definição.

## TL03 — Atualizar workflow

[UC08](../04-casos-de-uso/UC08-atualizar-workflow.md) · RF11, RF14, NF-SEG-02

```text
Opção: 9
ID do workflow: 91b69892-8b90-489a-8539-cd784b4d74b8
Versão esperada: 1
Arquivo JSON com definição atualizada: bell-revisado.json
Workflow atualizado: versão 2.
```

O arquivo contém a definição inteira, no formato de TL02. A versão esperada é informada no menu. Se outra atualização já tiver avançado a versão, o terminal informa o conflito. A pessoa pode usar a opção 7 ou 8 para obter a versão corrente e preparar uma nova tentativa. Um identificador ausente ou de outra conta produz a mesma mensagem de indisponibilidade.
