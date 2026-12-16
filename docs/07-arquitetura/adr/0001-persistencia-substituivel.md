# ADR-0001 — Selecionar a persistência de usuários na inicialização

- **Status:** aceito
- **Data:** 2026-12-14
- **Requisitos relacionados:** RF01, RF04, NF-SEG-01, NF-MAN-01, NF-CON-01

A Sprint 4 aplica a seleção inicial a uma família de repositórios. [ADR-0006](0006-usar-repositorios-e-fabricas.md)

## Contexto

O cadastro precisa servir tanto a execuções descartáveis quanto a instalações que conservam contas entre processos. Os dois modos devem usar as mesmas regras de negócio e devolver os mesmos dados de listagem.

## Decisão

A CLI seleciona a coleção em RAM por padrão e a coleção SQLite quando recebe `--sqlite` com um caminho de arquivo. O controle recebe as operações de cadastro e consulta na inicialização. A infraestrutura SQLite abre e fecha as conexões por operação, usa consultas parametrizadas e grava em transação. Falhas de armazenamento chegam à CLI como exceções de aplicação com a causa original preservada.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Apenas SQLite | A execução descartável em RAM faz parte do cronograma. |
| Consultas SQLite no controle | As regras de cadastro dependeriam do banco. |

## Consequências

- O mesmo cadastro é exercitado nos dois modos, inclusive a unicidade do login e o armazenamento de hashes de senhas.
- O arquivo SQLite precisa de proteção pelo sistema de arquivos e de um caminho estável para ser reaberto.
- O esquema atual cobre contas. Novas tabelas e migrações serão introduzidas conforme as operações que as utilizam.
