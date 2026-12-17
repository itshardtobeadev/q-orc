# Referências para a orquestração remota

Consulta documental em 17/12/2026 (UTC), no ambiente de desenvolvimento. Miguel Lisboa é o responsável pelo projeto. Foram consultados repositórios dos autores, artigo e documentação oficial. As fontes orientam o contrato de execução e as fronteiras HTTP.

## Trabalhos e ferramentas relacionadas

- **Qunicorn Core**, seções de endpoints e configuração. A API separa provedores, dispositivos, implantações e jobs. O envio de job é assíncrono e uma consulta por identificador recupera detalhes e resultados. Essa divisão orienta a separação do catálogo e do ciclo de execução no q-orc. [1]
- **Qonductor**, resumo do artigo de Giortamis et al. O sistema oferece uma API independente do hardware, combinada com estimador de recursos e escalonador para aplicações híbridas em infraestrutura heterogênea. A referência motiva separar política de escolha e acompanhamento. A estimativa de recursos híbridos fica fora do q-orc. [2]
- **qBraid SDK**, visão e componentes do runtime. `QuantumProvider` obtém metadados, `QuantumDevice` descreve e valida o alvo, e `QuantumJob` representa uma execução consultável. A documentação distingue descoberta, submissão e recuperação de estado ou resultado. O q-orc adota essa distinção no contrato e mantém o próprio modelo de workflow. [3][4]
- **Covalent**, seção *What is Covalent?*. Plugins de execução direcionam funções Python a diferentes infraestruturas. O ponto de extensão do q-orc segue o mesmo princípio de isolar detalhes da infraestrutura e recebe tarefas em OpenQASM. [5]

## Contratos dos serviços de referência

| Fonte consultada | Achado e aplicação no q-orc |
|---|---|
| IBM Quantum, `QiskitRuntimeService.backends()`, `job()`, código de `SamplerV2` e acompanhamento de jobs | O SDK descobre backends, submete circuitos via Sampler e recupera o job pelo seu identificador. O adaptador traduz disponibilidade e fila, mantém o identificador e normaliza estados e contagens. Submissões IBM de confirmação incerta exigem tratamento conservador. [6][7][8] |
| Amazon Braket SDK, `AwsDevice`, `AwsQuantumTask` e API `CreateQuantumTask` | O dispositivo é endereçado por ARN. A tarefa tem ARN, estado e resultado próprios. A operação de criação aceita `clientToken`. A recuperação de uma execução com ARN usa a consulta da tarefa. [9][10][11] |

As referências descrevem o comportamento publicado por seus autores. As evidências do q-orc com execução de circuitos correspondem à simulação no ambiente local. A modalidade de demonstração remota usa HTTP com emulação clássica. [Experimento local](prototipacao-exploratoria.md) · [Matriz de conformidade](../../10-conformidade.md)

## Sources

[1] https://github.com/qunicorn/qunicorn-core
[2] https://arxiv.org/abs/2408.04312
[3] https://docs.qbraid.com/v2/sdk/user-guide/overview
[4] https://docs.qbraid.com/v2/sdk/user-guide/runtime/components
[5] https://github.com/AgnostiqHQ/covalent
[6] https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/qiskit-runtime-service
[7] https://github.com/Qiskit/qiskit-ibm-runtime/blob/main/qiskit_ibm_runtime/sampler.py
[8] https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/monitor-job
[9] https://amazon-braket-sdk-python.readthedocs.io/en/latest/_apidoc/braket.aws.aws_device.html
[10] https://amazon-braket-sdk-python.readthedocs.io/en/latest/_apidoc/braket.aws.aws_quantum_task.html
[11] https://docs.aws.amazon.com/braket/latest/APIReference/API_CreateQuantumTask.html
