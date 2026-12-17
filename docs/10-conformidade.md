# Conferência das entregas

A tabela cruza o cronograma da disciplina com o código, a documentação e a verificação do q-orc. As releases registram as datas reais de publicação. O aceite acadêmico é tratado na issue de acompanhamento. [Cronograma](00-entregas.md) · [Acompanhamento](https://github.com/itshardtobeadev/q-orc/issues/4)

| Entrega | Exigência | Artefato | Verificação |
|---|---|---|---|
| 1 | Nome, equipe, motivação e escopo | [README](../README.md) e [visão](01-visao.md) | Identificação do integrante e capacidades previstas. |
| 1 | Glossário | [Glossário](02-glossario.md) | Vocabulário usado nos casos de uso e nas especificações. |
| 1 | Duas técnicas de elicitação | [Registro](03-elicitacao.md) e [anexos](03-elicitacao/anexos/) | Análise documental e prototipação exploratória realizadas. Aceite acadêmico pendente. |
| 1 | Cadastro, regras de login e senha, listagem e RNFs de usuários | [RF01–RF08](../openspec/specs/usuarios/spec.md) e [RNFs](../openspec/specs/rnf/) | Testes de credenciais, papéis, sessão, persistência e eventos de autenticação. |
| 1 | S1.1 e S1.2. Casos de uso de usuários e análise BCE | [Casos de uso](04-casos-de-uso/) e [análise](05-analise.md) | PlantUML com os atores e o fluxo de cadastro. |
| 1 | S1. Pacotes, cadastro, armazenamento em RAM e listagem | [Projeto](08-projeto.md) e [controle de usuários](../src/qorc/business/control/usuarios.py) | Testes de usuários e execução pela CLI. |
| 1 | S2.1. Classes de projeto, exceções e persistências | [Classes](08-projeto.puml) e [ADR-0001](07-arquitetura/adr/0001-persistencia-substituivel.md) | Diagrama e testes de contrato dos dois modos. |
| 1 | S2.2. Exceções e testes para login e senha | [Credenciais](../src/qorc/business/model/credenciais.py) e [controle de usuários](../src/qorc/business/control/usuarios.py) | Casos aceitos, limites, login inválido e rejeição da senha. |
| 1 | S2.3. SQLite selecionável e falha tratada | [Coleção](../src/qorc/infra/usuarios_sqlite.py) e [CLI](../src/qorc/ui/cli.py) | Operações em RAM e SQLite, falhas e reabertura. |
| 1 | Release | [v0.1.0](https://github.com/itshardtobeadev/q-orc/releases/tag/v0.1.0) | Publicada pelo PR #12. |
| 2 | Proposta e arquivamento do CRUD | [Change](../openspec/changes/archive/2026-12-15-crud-workflow/) e [RF09–RF14](../openspec/specs/workflows/spec.md) | OpenSpec, nove tarefas verificadas e cenários incorporados. |
| 2 | Diagrama geral, três casos detalhados e wireframes | [Casos de uso](04-casos-de-uso/) e [telas](06-interface/) | UC03, UC06 e UC08 e seus wireframes correspondentes. |
| 2 | Arquitetura lógica, física e tabela RNF | [Arquitetura](07-arquitetura/) | Diagramas de componentes e implantação. Tabela vincula cada RNF à implementação. |
| 2 | S3.1. Classes e ADR da fachada | [Projeto](08-projeto.puml) e [ADR-0004](07-arquitetura/adr/0004-compor-fachada-unica.md) | Conferência das dependências de negócio e persistência. |
| 2 | S3.2. CRUD vinculado à conta e fachada única com contagem | [Fachada](../src/qorc/business/control/fachada.py) e [controle](../src/qorc/business/control/workflows.py) | Testes de autenticação, propriedade, versão e concorrência. |
| 2 | S3.3. Repositório e release | [v0.2.0](https://github.com/itshardtobeadev/q-orc/releases/tag/v0.2.0) | Publicada pelo PR #16. |
| 4 | Proposta, cenários e arquivamento | [Change](../openspec/changes/archive/2026-12-15-relatorio-de-acessos/) e [RF15](../openspec/specs/relatorios-de-acesso/spec.md) | OpenSpec, sete tarefas verificadas e cinco cenários. |
| 4 | S4.1. Classes de projeto por camada | [Diagrama](08-projeto.puml) | Separa negócio e infraestrutura nas entidades persistentes. |
| 4 | S4.2. Repository e Abstract Factory | [Portas](../src/qorc/business/repositorios.py), [fábricas](../src/qorc/infra/fabrica_repositorios.py) e [ADR-0006](07-arquitetura/adr/0006-usar-repositorios-e-fabricas.md) | Contratos RAM/SQLite e a reabertura de dados legados. |
| 4 | S4.3. Adapter | [Logging](../src/qorc/infra/diagnostico.py) e [ADR-0007](07-arquitetura/adr/0007-adaptar-logging.md) | A CLI emite o diagnóstico com `--verbose`. |
| 4 | S4.4. Template Method e relatórios | [Gerador](../src/qorc/business/control/relatorios.py) e [guia Python](09-guia-python.md) | HTML e PDF com os mesmos totais. Formato adicional exercitado pela fachada. |
| 4 | S4.5. Tabela de padrões e release | [Projeto](08-projeto.md) e [v0.3.0](https://github.com/itshardtobeadev/q-orc/releases/tag/v0.3.0) | Seis padrões na versão publicada pelo PR #19. |
| 5 | Proposta, cenários e arquivamento | [Change](../openspec/changes/archive/2026-12-15-desfazer-atualizacao/) e [RF16](../openspec/specs/workflows/spec.md) | OpenSpec, seis tarefas verificadas e extensão da proteção do memento. |
| 5 | S5.1. Fachada por Command | [Comando](../src/qorc/business/control/comandos.py) e [ADR-0008](07-arquitetura/adr/0008-despachar-operacoes-por-command.md) | A fachada delega as operações aos comandos. |
| 5 | S5.2. Memento da última atualização | [Modelo](../src/qorc/business/model/workflow.py) e [ADR-0009](07-arquitetura/adr/0009-proteger-memento-workflow.md) | RAM e SQLite com consumo único, concorrência, rollback, chave, reabertura e controle de versão. |
| 5 | S5.3. Classes, tabela de padrões e release | [Projeto](08-projeto.md) e [v0.4.0](https://github.com/itshardtobeadev/q-orc/releases/tag/v0.4.0) | Oito padrões na versão publicada pelo PR #22. |
| 6 | Strategy, Observer e State | [ADR-0010](07-arquitetura/adr/0010-orquestrar-jobs-locais.md), [motor](../src/qorc/business/control/jobs.py) e [modelo de job](../src/qorc/business/model/job.py) | Seleção entre backends compatíveis, notificações de progresso e transições de estado testadas. |
| 6 | Inversão de controle e pontos de extensão | [Guia Python](09-guia-python.md) | O motor chama as extensões registradas. Os exemplos exercitam um formato adicional e a orquestração com políticas e observadores. |
| 6 | Dois simuladores e demonstração local | [Adapters](../src/qorc/infra/simuladores.py) e [guia Python](09-guia-python.md) | Aer e Braket executam circuitos determinísticos e Bell, com resultados normalizados. |
| 6 | Identificação dos 11 padrões no C4 | [Arquitetura](07-arquitetura/) e [tabela de padrões](08-projeto.md#3-padrões-de-projeto) | Fontes PlantUML, cores, participantes e finalidade conferidos. |
| 6 | Especificações e changes arquivadas | [OpenSpec](../openspec/) | `openspec validate --all` e lista de changes ativas vazia. |
| 6 | Instalação, verificação e release | [Instalação](../README.md) e [v1.0.0](https://github.com/itshardtobeadev/q-orc/releases/tag/v1.0.0) | A release registra o commit publicado. Os PRs e as verificações da integração ficam na issue de acompanhamento. |

## Reproduzir as verificações

Instale as dependências de desenvolvimento, HTTP, simuladores locais e SDKs de provedores em Python 3.12 ou posterior.

```sh
python -m pip install '.[dev,http,simuladores,provedores]'
python -m pytest
python -m ruff check .
python -m ruff format --check .
openspec validate --all
openspec list
```

O [guia Python](09-guia-python.md) usa o pacote instalado para gerar um relatório adicional, restaurar um workflow e executar o mesmo circuito por Aer e Braket. Use os diagramas em PlantUML para conferir as classes e os contêineres do protótipo.

Na conferência local do candidato `1.0.0`, passaram 463 testes, com cobertura de todas as linhas executáveis e todos os ramos medidos. O OpenSpec validou sete especificações, e os oito diagramas PlantUML foram renderizados. A instalação em ambiente limpo exercitou os dois simuladores, a recuperação de um job interrompido e a reabertura de bancos das versões anteriores.

## Evolução remota

O registro acima corresponde às entregas acadêmicas e à verificação do candidato `1.0.0`. A extensão remota acrescenta as capacidades abaixo. Os marcos e a aceitação das entregas seguem os registros associados ao cronograma. [Cronograma](00-entregas.md) · [Acompanhamento](https://github.com/itshardtobeadev/q-orc/issues/4)

| Capacidade | Artefato | Verificação |
|---|---|---|
| Descobrir dispositivos, selecionar entre compatíveis e registrar resultados | [Contrato](../src/qorc/business/control/provedores.py), [orquestração](../src/qorc/business/control/jobs_remotos.py) e [exemplo de extensão](../examples/extensoes.py) | O exemplo exercita o registro de outro provedor, a seleção e a entrega de notificações pelos pontos de extensão. |
| Usar API, SDK e frota emulada pela rede | [Compose](../compose.yaml), [SDK da aplicação](../src/qorc/cliente.py), [SDK do emulador](../src/qorc_emulador/cliente.py) e [demonstração](../examples/demonstracao.py) | A demonstração percorre as duas fronteiras HTTP e executa circuitos por Aer e Braket Local Simulator. |
| Retomar execução remota em SQLite e proteger contra repetição da submissão | [ADR-0012](07-arquitetura/adr/0012-retomar-jobs-remotos.md) e [repositório SQLite](../src/qorc/infra/jobs_sqlite.py) | Cenários de conferência incluem reinício, reutilização do ID externo e submissão idempotente. |
| SDKs e provedores reais | [IBM Quantum](../src/qorc/infra/provedores/ibm.py) e [Amazon Braket](../src/qorc/infra/provedores/braket.py) | Os cenários usam compilação local com os SDKs oficiais e substitutos controlados nos limites de rede. A execução física depende de credenciais e autorização de cobrança. |
| Consistência dos diagramas e rastreabilidade | [Casos de uso](04-casos-de-uso/), [arquitetura](07-arquitetura/) e [tabela de padrões](08-projeto.md#3-padrões-de-projeto) | Diagramas PlantUML e referências aos 11 padrões com cores e participantes. |

A demonstração percorreu serviços HTTP independentes com três dispositivos e preservou os resultados após reiniciar ambos os processos. O workflow Python também executa o perfil de demonstração com Docker Compose.

A suíte da evolução passou em 515 testes. O relatório combinado cobriu 3.079 de 3.320 linhas e 706 de 826 ramos, com 91% no total. As linhas executáveis que permaneceram iguais à versão anterior seguiram cobertas. O Ruff passou, o OpenSpec validou sete especificações e os oito diagramas PlantUML foram renderizados.
