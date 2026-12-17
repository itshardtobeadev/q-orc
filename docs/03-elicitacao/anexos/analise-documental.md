# Análise documental

**Consulta em 13/12/2026 (UTC).** Miguel Lisboa é o responsável pelo projeto. A consulta remota examinou as seções abaixo e registrou o efeito de cada fonte sobre o escopo antes da implementação.

| Fonte | Seção consultada | Achado e aplicação |
|---|---|---|
| [Cronograma de entregas — MPS 2026.2](https://github.com/rkulesza/mps-modelo/blob/a5cf8d008a741b936d340fb1da0f5cdc56eb62aa/docs/00-entregas.md) | Princípio dos 20% essenciais e Entrega 1 | O núcleo da primeira entrega cobre cadastro, regras de login e senha, listagem e escolha entre RAM e persistência permanente. Orientou RF01 a RF04, NF-SEG-01, NF-CON-01 e NF-MAN-01. |
| [Modelo de requisito da disciplina](https://github.com/rkulesza/mps-modelo/blob/a5cf8d008a741b936d340fb1da0f5cdc56eb62aa/docs/_modelos/requisito.md) | Estrutura da spec, requisitos, cenários e RNFs | O modelo pede ID estável, prioridade e cenários. O `THEN` de um RNF tem critério mensurável. Orientou as cinco specs da linha de base. |
| [Definição de uma política de senhas da conta do IAM](https://docs.aws.amazon.com/pt_br/IAM/latest/UserGuide/id_credentials_passwords_account-policy.html#default-policy-details) | Política de senha padrão | O padrão usa 8 a 128 caracteres, com pelo menos três de quatro tipos. O RF03 usa a lista oficial de símbolos. A comparação com o login é definida pelo cronograma da disciplina. |
| [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) | Salting e Argon2id | A OWASP recomenda Argon2id e explica o uso de salt individual. O NF-SEG-01 usa essa recomendação como decisão de proteção das credenciais. |
| [Qiskit Aer — AerSimulator](https://qiskit.github.io/qiskit-aer/stubs/qiskit_aer.AerSimulator.html) | Métodos de simulação e opções do simulador | O Aer permite escolher o método `statevector`. A prototipação usa esse método em CPU e recolhe a contagem de medições do resultado. |
| [IBM Quantum — Bit ordering](https://quantum.cloud.ibm.com/docs/en/guides/bit-ordering) | Strings | Nas cadeias de bits do Qiskit, o bit 0 fica à direita. Isso orientou a escolha de circuitos assimétricos para verificar P4. |
| [Amazon Braket SDK — LocalSimulator](https://amazon-braket-sdk-python.readthedocs.io/en/latest/_apidoc/braket.devices.local_simulator.html) | Classe `LocalSimulator` e método `run` | A configuração usa um simulador local com número de shots explícito. Foi possível comparar os mesmos circuitos sem submeter tarefas a um dispositivo remoto. |
| [Amazon Braket SDK — GateModelQuantumTaskResult](https://amazon-braket-sdk-python.readthedocs.io/en/latest/_apidoc/braket.tasks.gate_model_quantum_task_result.html) | `measurement_counts` e `measured_qubits` | O resultado inclui contagens e a ordem dos qubits medidos. A prototipação coletou os dois campos para testar a correspondência entre posições e qubits. |

## Exigências e escolhas do projeto

O cronograma exige as regras de senha, os dois modos de armazenamento e o tratamento das falhas de persistência. A distinção entre papéis `ADMIN` e `USER`, a normalização de login, a autenticação de sessão, o uso de SQLite e o armazenamento protegido com Argon2id são escolhas do q-orc para atender ao domínio. Os detalhes observados dos simuladores orientam a visão do produto e ficam fora das specs de gerenciamento de usuários.

## Ampliação da análise documental

Em 17/12/2026 (UTC), a consulta técnica ampliou as fontes para incluir trabalhos e SDKs de execução remota. Ela fundamentou a identificação composta dos dispositivos, a separação entre submissão e consulta por ID e as decisões para lidar com confirmações incertas. A ampliação integra a análise documental e preserva o registro da prototipação anterior. [Referências da orquestração remota](referencias-orquestracao-remota.md)
