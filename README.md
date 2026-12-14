# q-orc

Framework para orquestrar a execução de programas quânticos. O q-orc coordena a submissão e o acompanhamento de tarefas, a escolha de recursos compatíveis e a recuperação de resultados. A primeira versão usa simuladores locais.

Projeto da disciplina de Métodos e Projeto de Software, no Centro de Informática da UFPB.

## Uso

Com Python 3.12 ou posterior, instale e execute em um terminal:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
q-orc
```

Use o menu para cadastrar ou listar usuários. Digite a senha quando a CLI solicitar. A lista exibe apenas login e papel. A CLI informa qual [regra de cadastro](openspec/specs/usuarios/spec.md) foi violada.

Por padrão, `q-orc` mantém as contas em memória até o fim do processo. Para mantê-las entre execuções, informe um arquivo SQLite ao iniciar:

```sh
q-orc --sqlite usuarios.sqlite3
```

Use o mesmo caminho para reabrir o banco. O arquivo contém dados de contas e hashes de senha e deve ser mantido fora do Git. A CLI é operada localmente enquanto a autenticação está em desenvolvimento.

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
- [Requisitos de usuários](openspec/specs/usuarios/spec.md) e [requisitos não funcionais](openspec/specs/rnf/)
- [Casos de uso de usuários](docs/04-casos-de-uso/) e [classes de análise](docs/05-analise.md)
- [Estrutura dos pacotes](docs/08-projeto.md)
- [Guia de contribuição](CONTRIBUTING.md)

## Equipe

| Integrante | Matrícula | GitHub |
|---|---|---|
| Miguel Lisboa | 20230126790 | [@itshardtobeadev](https://github.com/itshardtobeadev) |
