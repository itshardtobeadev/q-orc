# ADR-0011 — Isolar provedores por contrato e separar as fronteiras HTTP

- **Status:** aceito
- **Data:** 2026-12-17
- **Casos de uso relacionados:** UC03, UC06, UC08, UC12, UC13, UC14 e UC15

## Contexto

O q-orc precisa submeter o mesmo workflow a dispositivos de origens distintas e recuperar cada execução pelo ID fornecido no envio. A aplicação cliente precisa ter acesso remoto às operações do q-orc, com as mesmas regras de sessão, autorização e titularidade da CLI. A descoberta, a autenticação e os dados de execução de cada provedor têm contratos próprios. [Referências](../../03-elicitacao/anexos/referencias-orquestracao-remota.md)

## Decisão

A API FastAPI delega operações à `FacadeSingletonController`. A sessão de uma conta do q-orc autoriza chamadas via Bearer. As regras de negócio e os repositórios continuam disponíveis para a CLI e a composição Python. `ClienteQorc` usa essa API. Os adaptadores do q-orc usam as credenciais e SDKs de cada provedor. Programas de clientes submetem workflows ao q-orc sem precisar configurar esses SDKs.

`ProvedorExecucao` expõe `id`, `idempotente`, `listar_dispositivos()`, `compativel(dispositivo, tarefa)`, `submeter(dispositivo, tarefa, chave)` e `consultar(execucao_id)`. A submissão retorna um ID. A consulta retorna `ExecucaoRemota`, com o estado e, ao concluir com sucesso, as contagens. `RegistroProvedores` registra instâncias por ID. `Dispositivo.nome` combina `provedor_id/id` e o catálogo inclui tipo, disponibilidade, número de qubits, limites de shots, portas e pendências. O controle filtra os candidatos elegíveis, chama a Strategy e registra o resultado normalizado. [Recuperação assíncrona](0012-retomar-jobs-remotos.md)

`qorc_emulador` roda como serviço HTTP separado, com token de serviço, catálogo, fila e SQLite próprios. Seu pool fixo de processos atende os dispositivos configurados e aciona Aer ou Braket Local Simulator. `ProvedorEmulado` chama essa API por `ClienteEmulador`. O mesmo SDK permite operar o emulador diretamente com seu token. O serviço recebe somente os dados da tarefa, do dispositivo e da submissão de que precisa.

`ProvedorIBM` e `ProvedorBraket` usam os SDKs oficiais para descoberta, submissão e consulta. A seleção de dispositivos físicos exige configuração explícita do motor e do adaptador. A execução de referência usa emulação e dispensa credenciais de IBM Quantum ou AWS. As definições precisam ser legíveis pelo serviço que as executa.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Importar os SDKs dos provedores diretamente no controle | Os formatos de circuito, as credenciais e os estados dos serviços passariam a determinar o ciclo de vida do job. |
| Expor o token do provedor ao cliente do q-orc | O cliente passaria a gerenciar dois contextos de confiança para submeter um workflow. |
| Simular o provedor no mesmo processo da API do q-orc | A demonstração deixaria de percorrer uma fronteira HTTP real e um ciclo de execução independente. |

## Consequências

- Um provedor adicional pode ser registrado pelo contrato existente. A Strategy continua independente da descoberta e da adaptação de protocolos. [Guia Python](../../09-guia-python.md#registrar-um-provedor-de-execução)
- A instalação gerencia dois endpoints, dois bancos e credenciais distintas no modo emulado. O Compose de demonstração usa HTTP na rede de teste. Em redes externas, os endpoints e as credenciais exigem proteção de transporte e gerenciamento de segredos. [Implantação](../README.md#93-arquitetura-física)
- A referência executa circuitos por Aer e Braket em CPU. A evidência de integração dos adaptadores de nuvem tem escopo próprio. [Conformidade](../../10-conformidade.md#evolução-remota)
