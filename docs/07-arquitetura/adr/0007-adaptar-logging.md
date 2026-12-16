# ADR-0007 — Adaptar o logging para registrar a geração do relatório

- **Status:** aceito
- **Data:** 2026-12-16
- **Requisitos relacionados:** RF08, RF15

## Contexto

A aplicação precisa emitir um diagnóstico ao concluir a geração do relatório. O controle de relatórios trabalha com uma operação de negócio. A biblioteca `logging` usa um logger, níveis e mensagens. O histórico de tentativas usado pelo RF15 vem do repositório de eventos do RF08. [ADR-0003](0003-registrar-tentativas-autenticacao.md)

## Decisão

O controle de relatórios usa a porta `DiagnosticoRelatorios.relatorio_gerado()` após a renderização. `AdapterLogging` implementa a porta e traduz a chamada para `Logger.info("Relatório de acessos gerado")`. A mensagem identifica somente a operação concluída. A composição da CLI fornece o adaptador. Uma aplicação Python pode escolher a implementação de diagnóstico ao compor a fachada e passar seu `logging.Logger` ao adaptador.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Chamar `logging` no controle | As regras de negócio passariam a conhecer níveis, loggers e mensagens da biblioteca. |
| Registrar a geração como evento de acesso | A coleção do RF08 representa tentativas de autenticação e alimenta as estatísticas. |

## Consequências

- A aplicação pode escolher o destino e o nível de logging na configuração do processo e usar outra implementação da porta quando necessário.
- O diagnóstico indica que o documento foi renderizado. A CLI grava o arquivo de saída depois da chamada à fachada.
