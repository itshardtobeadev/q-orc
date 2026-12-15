# q-orc

Framework em desenvolvimento para orquestrar programas em computadores quânticos. O serviço previsto oferecerá uma API para submeter trabalhos, escolher recursos compatíveis, acompanhar a execução e recuperar os resultados. Simuladores locais serão usados no desenvolvimento e nos testes dos backends.

A CLI oferece gerenciamento de contas com autenticação e registro de acessos. Cada conta também pode criar, consultar, atualizar, excluir e contar suas próprias definições de workflows quânticos em RAM ou SQLite.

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

Por padrão, `q-orc` mantém contas e workflows em memória até o fim do processo. Para mantê-los entre execuções, informe um arquivo SQLite ao iniciar:

```sh
q-orc --sqlite usuarios.sqlite3
```

Use o mesmo caminho para reabrir o banco e entre com uma conta existente. O arquivo contém dados de contas e hashes de senha e deve ser mantido fora do Git. Se um banco de versões anteriores só tiver contas `USER`, use um arquivo novo para inicializar um administrador. As contas antigas continuam podendo entrar no banco anterior.

O sistema registra os resultados das tentativas de autenticação no armazenamento selecionado. Cada evento contém a ação, o horário UTC, o resultado e o identificador da conta quando ela é localizada. Em RAM, os eventos duram até o fim do processo. Em SQLite, são recuperáveis ao reabrir o arquivo.

## Workflows

Entre com uma conta e use **Criar workflow**. Informe o caminho de um arquivo JSON com a definição, por exemplo `bell.json`.

```json
{
  "nome": "Medir um par de Bell",
  "descricao": "Medições dos dois qubits na base computacional.",
  "tarefas": [
    {
      "id": "medir",
      "programa_openqasm": "OPENQASM 3.0;\ninclude \"stdgates.inc\";\nqubit[2] q;\nbit[2] c;\nh q[0];\ncx q[0], q[1];\nc = measure q;\n",
      "shots": 128,
      "dependencias": []
    }
  ]
}
```

Uma dependência usa o ID de outra tarefa do mesmo workflow. Use **Listar workflows** para obter o ID e a versão corrente. Ao atualizar, informe a versão que consultou e o arquivo com a definição completa. A exclusão também solicita a versão esperada. Use **Contar workflows** para consultar o total da conta.

Para guardar definições em SQLite, configure `QORC_CHAVE_WORKFLOW` com uma chave de 32 bytes em Base64 URL-safe. Gere a chave uma vez, guarde-a em local seguro fora do projeto e reutilize-a ao abrir o mesmo banco. A primeira gravação vincula o banco a essa chave. O cadastro, a leitura e as alterações das definições usam a chave. A contagem e as operações de contas seguem disponíveis sem ela.

```sh
# Execute uma vez para gerar a chave de um banco novo.
export QORC_CHAVE_WORKFLOW="$(python -c 'from secrets import token_urlsafe; print(token_urlsafe(32))')"
q-orc --sqlite usuarios.sqlite3
```

Os programas ficam guardados como parte da definição. Sua validação de sintaxe e execução pelos backends pertencem à integração de execução.

## Verificação

Para executar as verificações de Python:

```sh
python -m pip install '.[dev]'
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

## Documentação

- [Cronograma da disciplina](docs/00-entregas.md)
- [Visão](docs/01-visao.md) e [glossário](docs/02-glossario.md)
- [Elicitação de requisitos](docs/03-elicitacao.md)
- [Requisitos de usuários](openspec/specs/usuarios/spec.md), [workflows](openspec/specs/workflows/spec.md) e [requisitos não funcionais](openspec/specs/rnf/)
- [Casos de uso](docs/04-casos-de-uso/), [classes de análise](docs/05-analise.md) e [wireframes](docs/06-interface/)
- [Arquitetura](docs/07-arquitetura/) e [classes de projeto](docs/08-projeto.md)
- [Guia de contribuição](CONTRIBUTING.md)

## Equipe

| Integrante | Matrícula | GitHub |
|---|---|---|
| Miguel Lisboa | 20230126790 | [@itshardtobeadev](https://github.com/itshardtobeadev) |
