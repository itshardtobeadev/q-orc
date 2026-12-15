# Tarefas

## 1. Modelo, proteção e persistência

- [x] 1. Modelar `Workflow` e suas tarefas imutáveis e cobrir as validações de campos e do grafo com testes.
- [ ] 2. Implementar o CRUD em RAM com testes de sessão, propriedade, versão e concorrência.
- [ ] 3. Implementar o envelope de criptografia autenticada e testar chave ausente ou inválida, adulteração e troca de payload entre linhas.
- [ ] 4. Implementar a coleção SQLite e o verificador de chave do banco em transação, com testes de chave diferente, reabertura, integridade referencial e preservação da base anterior.

## 2. Fachada e CLI

- [ ] 5. Integrar `FacadeSingletonController` à composição do processo, com testes de isolamento e contagem por titular.
- [ ] 6. Expor o CRUD pela CLI e testar entrada de JSON, escopo da conta, conflitos e tratamento de erros.

## 3. Documentação e aceite técnico

- [ ] 7. Atualizar o diagrama geral de casos de uso e detalhar UC03, UC06 e UC08 com seus wireframes.
- [ ] 8. Documentar arquitetura lógica e física, atendimento aos RNFs, classes de projeto e ADR da fachada e da proteção das definições.
- [ ] 9. Conferir os cenários da Entrega 2 e o pacote instalado, validar os deltas e arquivar a change após verificar a implementação.
