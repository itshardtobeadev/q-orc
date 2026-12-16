# q-orc

Framework Python para orquestrar programas quânticos. A CLI e a interface Python permitem submeter workflows, executar tarefas em simuladores locais e recuperar estados e contagens de medição.

A CLI oferece gerenciamento de contas com autenticação e registro de acessos. Administradores podem exportar estatísticas de acesso em HTML e PDF. Cada conta gerencia seus próprios workflows, pode desfazer a última atualização e consulta os próprios jobs.

Projeto da disciplina de Métodos e Projeto de Software, no Centro de Informática da UFPB.

## Uso

Com Python 3.12 ou posterior, instale e execute em um terminal:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
q-orc
```

Com o armazenamento vazio, selecione **Inicializar administrador** e informe o login e a senha. Depois selecione **Entrar**. Somente sessões de administrador podem cadastrar e listar contas. A listagem exibe login e papel. Para trocar de conta, selecione **Encerrar sessão** antes de entrar novamente. A senha é digitada sem eco.

Por padrão, `q-orc` mantém contas, eventos, workflows e jobs em memória até o fim do processo. Para mantê-los entre execuções, informe um arquivo SQLite ao iniciar:

```sh
q-orc --sqlite usuarios.sqlite3
```

Use o mesmo caminho para reabrir o banco e entre com uma conta existente. O arquivo contém dados de contas e hashes de senha e deve ser mantido fora do Git. Se um banco de versões anteriores só tiver contas `USER`, use um arquivo novo para inicializar um administrador. As contas antigas continuam podendo entrar no banco anterior.

O sistema registra os resultados das tentativas de autenticação no armazenamento selecionado. Cada evento contém a ação, o horário UTC, o resultado e o identificador da conta quando ela é localizada. Em RAM, os eventos duram até o fim do processo. Em SQLite, são recuperáveis ao reabrir o arquivo.

## Relatórios de acesso

Entre com uma conta administrativa e escolha **12. Gerar relatório de acessos**. Informe as datas de início e fim em `AAAA-MM-DD`, digite `html` ou `pdf` e indique um caminho novo para o arquivo de saída. Para incluir todo o dia `2026-12-16`, use início `2026-12-16` e fim `2026-12-17`. O intervalo começa à meia-noite da primeira data e termina imediatamente antes da meia-noite da última, em UTC.

Use `q-orc --verbose` para ver no terminal o diagnóstico de geração do relatório.

Os dois formatos exibem o período, as autenticações aceitas, as rejeitadas, inclusive rejeições sem conta identificada, e as contas distintas com alguma autenticação aceita. Em um período sem tentativas, os três totais são zero. O relatório usa o histórico do armazenamento selecionado. [Guia de uso e extensão em Python](docs/09-guia-python.md)

## Workflows

Entre com uma conta e use **Criar workflow**. Informe o caminho de um arquivo JSON com a definição, por exemplo `bell.json`.

```json
{
  "nome": "Medir um par de Bell",
  "descricao": "Medições dos dois qubits na base computacional.",
  "tarefas": [
    {
      "id": "medir",
      "programa_openqasm": "OPENQASM 3.0;\ninclude \"stdgates.inc\";\nqubit[2] q;\nbit[2] c;\nh q[0];\ncx q[0], q[1];\nc[0] = measure q[0];\nc[1] = measure q[1];\n",
      "shots": 128,
      "dependencias": []
    }
  ]
}
```

Uma dependência usa o ID de outra tarefa do mesmo workflow. Use **Listar workflows** para obter o ID e a versão corrente. Ao atualizar, informe a versão que consultou e o arquivo com a definição completa. A exclusão também solicita a versão esperada. Use **Contar workflows** para consultar o total da conta.

Para recuperar a definição anterior, use **13. Desfazer atualização de workflow** e informe o ID do seu workflow e a versão corrente. Por exemplo, se você atualizou a versão 1 para a 2, informe `2`. O sistema grava a definição da versão 1 como versão 3, com o mesmo ID e proprietário. O próximo desfazer fica disponível após outra atualização bem-sucedida. [Exemplo em Python](docs/09-guia-python.md#desfazer-a-última-atualização-de-um-workflow)

Para guardar definições em SQLite, configure `QORC_CHAVE_WORKFLOW` com uma chave de 32 bytes em Base64 URL-safe. Gere a chave uma vez, guarde-a em local seguro fora do projeto e reutilize-a ao abrir o mesmo banco. A primeira gravação vincula o banco a essa chave. O cadastro, a leitura e as alterações das definições usam a chave. A contagem e as operações de contas seguem disponíveis sem ela.

```sh
# Execute uma vez para gerar a chave de um banco novo.
export QORC_CHAVE_WORKFLOW="$(python -c 'from secrets import token_urlsafe; print(token_urlsafe(32))')"
q-orc --sqlite usuarios.sqlite3
```

Os programas ficam guardados como parte da definição. Os backends verificam a sintaxe e o subconjunto aceito quando o workflow é submetido.

No SQLite, a definição anterior também fica cifrada e pode ser restaurada após reabrir o banco com a mesma chave e entrar na conta titular. Para workflows existentes antes desta versão, uma atualização bem-sucedida passa a disponibilizar a restauração. [RF16](openspec/specs/workflows/spec.md#requirement-rf16--desfazer-a-última-atualização-de-workflow)

## Executar workflows

Instale o extra opcional e habilite os dois simuladores locais na partida. Para persistir os jobs, acrescente `--sqlite usuarios.sqlite3` e reutilize a chave do banco.

```sh
python -m pip install '.[simuladores]'
q-orc --simuladores
```

Entre na conta e crie um workflow, por exemplo com o `bell.json` acima. Use **14. Submeter job** com o ID do workflow. A submissão executa as tarefas sequencialmente, respeitando as dependências, e devolve o job ao terminar. Use **15. Consultar job** com o ID do job para recuperar o estado, os estados das tarefas e as contagens já gravadas. Use **16. Listar jobs** para encontrar os IDs da sua conta. As três operações exibem a saída em JSON.

A CLI usa o primeiro backend compatível na ordem Aer, Braket. Se nenhum backend puder executar uma tarefa, a submissão registra e devolve o job com estado `FALHOU`. Um job preserva a versão que recebeu, inclusive se o workflow for editado ou excluído depois. No SQLite, a definição submetida e os resultados ficam cifrados e autenticados com a chave da instalação. Uma consulta ou listagem após reiniciar pode registrar uma execução anterior como `INTERROMPIDO`. [Subconjunto OpenQASM, exemplo e extensões em Python](docs/09-guia-python.md#executar-um-workflow-com-aer-e-braket)

## Verificação

Para executar as verificações de Python:

```sh
python -m pip install '.[dev,simuladores]'
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

## Documentação

- [Cronograma da disciplina](docs/00-entregas.md)
- [Visão](docs/01-visao.md) e [glossário](docs/02-glossario.md)
- [Elicitação de requisitos](docs/03-elicitacao.md)
- [Requisitos de usuários](openspec/specs/usuarios/spec.md), [workflows](openspec/specs/workflows/spec.md), [relatórios de acesso](openspec/specs/relatorios-de-acesso/spec.md) e [requisitos não funcionais](openspec/specs/rnf/)
- [Casos de uso](docs/04-casos-de-uso/), [classes de análise](docs/05-analise.md) e [wireframes](docs/06-interface/)
- [Arquitetura](docs/07-arquitetura/) e [classes de projeto](docs/08-projeto.md)
- [Guia de contribuição](CONTRIBUTING.md)
- [Conferência das entregas](docs/10-conformidade.md)

## Equipe

| Integrante | Matrícula | GitHub |
|---|---|---|
| Miguel Lisboa | 20230126790 | [@itshardtobeadev](https://github.com/itshardtobeadev) |
