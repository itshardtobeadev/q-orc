# Glossário

| Termo | Definição |
|---|---|
| Administrador | Usuário com papel `ADMIN`, autorizado a cadastrar e listar contas e a gerar relatórios de acesso. |
| Autenticação | Verificação da identidade declarada por uma conta, por meio das suas credenciais. |
| Autorização | Verificação de que uma identidade autenticada tem permissão para executar uma operação. |
| Backend | Implementação da interface que recebe tarefas de execução e fornece seu estado e resultado. |
| Circuito quântico | Sequência de operações e medições aplicadas a qubits. |
| Dispositivo | Recurso de execução acessível por um backend. Pode ser hardware ou simulador. |
| Escalonador | Componente que decide a alocação e a ordem das tarefas conforme os requisitos e os recursos disponíveis. |
| Evento de acesso | Registro do instante e do resultado de uma tentativa de autenticação, com o identificador da conta localizada. |
| Hash de senha | Valor derivado da senha por um algoritmo de armazenamento de senhas. Permite verificar uma tentativa de autenticação. |
| Job | Instância submetida de um workflow, com estado e resultados próprios. |
| Login | Identificador único usado para entrar no sistema. As regras de formato estão no RF02. |
| Memento de workflow | Estado imutável com a definição anterior à última atualização bem-sucedida. A restauração consome esse estado. |
| OpenQASM | Linguagem para descrever programas quânticos. As tarefas do q-orc guardam o texto da definição no formato OpenQASM 3.0. |
| Orquestrador | Componente que coordena o ciclo de vida dos jobs e das tarefas. |
| Papel | Conjunto de permissões de uma conta. Os papéis iniciais são `ADMIN` e `USER`. |
| Provedor | Serviço que oferece acesso a recursos de computação quântica. O fabricante é quem produz o hardware. |
| QPU | Unidade de processamento quântico. |
| Qubit | Unidade de informação quântica. Sua medição na base computacional produz um bit clássico. |
| Relatório de acessos | Documento administrativo com o período em UTC e os totais de autenticações aceitas, rejeitadas e contas distintas autenticadas. |
| Sessão | Estado mantido após autenticação que permite associar operações à conta enquanto o acesso estiver ativo. |
| Shot | Uma execução de um circuito para obter uma amostra de medição. |
| Simulador | Recurso de software que simula operações e medições quânticas em um computador clássico. |
| Tarefa | Unidade de trabalho definida em um workflow. |
| Token de sessão | Identificador opaco usado para vincular uma operação à sessão ativa. |
| Usuário comum | Usuário com papel `USER`, com acesso às operações da sua conta. |
| Versão de workflow | Número que identifica a revisão corrente de uma definição e permite detectar alterações feitas após uma consulta. |
| Workflow | Definição reutilizável de trabalho quântico com proprietário, tarefas com programas e shots, e dependências entre tarefas. |
