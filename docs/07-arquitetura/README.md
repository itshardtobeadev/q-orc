# Arquitetura

## 9.1 Contexto

A Sprint 3 entrega uma aplicação Python local para administração de contas, autenticação e gerenciamento de workflows. O operador inicia a instalação. A pessoa com conta usa a CLI para autenticar e gerenciar definições próprias. O administrador também cadastra e lista contas. A API HTTP, a execução em simuladores e a integração com recursos remotos fazem parte da evolução descrita na [visão do sistema](../01-visao.md).

## 9.2 Arquitetura lógica

[Diagrama de componentes em PlantUML](logica.puml)

O q-orc é um monólito modular. A CLI reúne entradas, lê o arquivo JSON e apresenta os resultados. Passa o token da sessão e os dados da operação para `FacadeSingletonController`, que delega aos controles. A autenticação valida a sessão e fornece a identidade e o papel. O controle de usuários usa o papel administrativo nas operações protegidas de contas. O controle de workflows usa o identificador da conta para definir propriedade e restringir listagem, consulta, atualização, exclusão e contagem. [ADR da fachada](adr/0004-compor-fachada-unica.md)

As regras de definição e as exceções do domínio ficam no negócio. Na composição, os controles recebem as operações das coleções concretas selecionadas. A infraestrutura implementa o armazenamento em RAM ou SQLite. A coleção SQLite de workflows usa `CodificadorWorkflow` para cifrar e autenticar definições. [Projeto detalhado](../08-projeto.md) · [ADR da proteção](adr/0005-proteger-definicoes-workflow.md)

## 9.3 Arquitetura física

[Diagrama de implantação em PlantUML](fisica.puml)

O comando `q-orc` inicia um processo Python no computador em que a pessoa usa o terminal. Fachada, sessão, controles e bibliotecas rodam nesse processo. O armazenamento em RAM dura até a saída. O modo `--sqlite CAMINHO` usa um arquivo acessado localmente pela biblioteca SQLite, com tabelas para contas, eventos de autenticação, workflows e o verificador da chave. O arquivo indicado pela pessoa para criar ou atualizar um workflow é lido pela CLI e pode conter a definição em claro. A proteção em repouso descrita nesta entrega abrange o conteúdo da definição gravada no SQLite.

O operador fornece a chave de workflows ao processo pela variável de ambiente `QORC_CHAVE_WORKFLOW` e protege o ambiente de execução e os arquivos com as permissões do sistema operacional. Reabrir o banco recupera os dados persistidos e exige nova autenticação para abrir uma sessão. [Configuração do modo SQLite e da chave](../../README.md)

## 9.4 Como cada requisito não funcional é atendido

| RNF | Atendimento | Onde |
|---|---|---|
| NF-SEG-01 — Proteger senhas e hashes | Digitação sem eco e armazenamento de senha como hash Argon2id com salt individual. As saídas públicas de contas e os eventos de autenticação excluem senha e hash. | `qorc.ui.cli`, `ControleAutenticacao`, `ControleUsuarios` e [TL01](../06-interface/README.md#tl01--entrar) |
| NF-SEG-02 — Proteger definições de workflow em SQLite | AES-256-GCM com chave de 32 bytes fora do banco, nonce novo por cifra e dados associados que vinculam finalidade, proprietário, ID e versão. Um verificador persistente protege o vínculo do banco com a primeira chave. | `ColecaoWorkflowsSQLite`, `CodificadorWorkflow` e [ADR-0005](adr/0005-proteger-definicoes-workflow.md) |
| NF-CON-01 — Tratar falhas de armazenamento | A coleção SQLite usa transações para gravação e converte falhas de leitura e escrita em `FalhaArmazenamento`. A CLI informa a falha e as gravações anteriores são preservadas. As mutações de workflows também são transacionais. | Infraestrutura SQLite, CLI e [ADR-0001](adr/0001-persistencia-substituivel.md) |
| NF-MAN-01 — Selecionar o armazenamento na inicialização | A CLI seleciona RAM ou SQLite na partida. Os controles recebem as coleções selecionadas e aplicam as mesmas regras de negócio aos dois modos. A seleção vale para contas, eventos e workflows. | Composição da fachada e [ADR-0001](adr/0001-persistencia-substituivel.md) |
| NF-USA-01 — Listar contas em uma ação | A opção 4 lista contas diretamente a partir do menu quando a sessão tem o papel `ADMIN`. | [Menu da CLI](../06-interface/README.md#menu) |
