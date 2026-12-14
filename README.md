# q-orc

Framework em desenvolvimento para orquestrar programas em computadores quânticos. O serviço previsto oferecerá uma API para submeter trabalhos, escolher recursos compatíveis, acompanhar a execução e recuperar os resultados. Simuladores locais serão usados no desenvolvimento e nos testes dos backends.

A versão `0.1.0` oferece a base de gerenciamento de usuários pela CLI, com autenticação, permissões administrativas, registros de acesso e armazenamento em RAM ou SQLite.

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

Por padrão, `q-orc` mantém as contas em memória até o fim do processo. Para mantê-las entre execuções, informe um arquivo SQLite ao iniciar:

```sh
q-orc --sqlite usuarios.sqlite3
```

Use o mesmo caminho para reabrir o banco e entre com uma conta existente. O arquivo contém dados de contas e hashes de senha e deve ser mantido fora do Git. Se um banco de versões anteriores só tiver contas `USER`, use um arquivo novo para inicializar um administrador. As contas antigas continuam podendo entrar no banco anterior.

O sistema registra os resultados das tentativas de autenticação no armazenamento selecionado. Cada evento contém a ação, o horário UTC, o resultado e o identificador da conta quando ela é localizada. Em RAM, os eventos duram até o fim do processo. Em SQLite, são recuperáveis ao reabrir o arquivo.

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
