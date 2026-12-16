# ADR-0005 — Cifrar e autenticar as definições de workflow em SQLite

- **Status:** aceito
- **Data:** 2026-12-15
- **Requisitos relacionados:** RF09, RF10, RF11, RF12, RF13, NF-SEG-02

A Sprint 5 protege também a definição anterior usada para desfazer a última atualização. [ADR-0009](0009-proteger-memento-workflow.md)

## Contexto

O arquivo SQLite contém dados das contas e definições que incluem programas OpenQASM. Uma cópia do banco deve proteger o conteúdo das definições e uma abertura com a chave errada precisa falhar sem gravar dados. O banco também precisa manter seu vínculo com a chave se todos os workflows forem excluídos.

## Decisão

`CodificadorWorkflow` usa AES-256-GCM, da biblioteca `cryptography`, para cifrar o JSON com nome, descrição e tarefas. O envelope é versionado e usa um nonce novo a cada cifra. Os dados associados autenticam a finalidade, o proprietário, o identificador e a versão. Identificador, proprietário e versão também ficam em colunas consultáveis para seleção e controle de concorrência.

O operador fornece `QORC_CHAVE_WORKFLOW` fora do arquivo SQLite, com 32 bytes codificados em Base64 URL-safe. O primeiro cadastro grava o workflow e um verificador único de chave na mesma transação. O verificador contém um valor conhecido cifrado com uma finalidade própria, permanece após a exclusão do último workflow e é autenticado antes de um novo cadastro em banco vinculado. Assim, vale para todas as contas da instalação.

A leitura e as mutações que usam a definição exigem a chave e autenticam os dados. A versão e o proprietário são conferidos na mesma transação da alteração ou exclusão. A contagem usa apenas as colunas de seleção, no escopo da conta. As operações de contas e a contagem podem ser usadas sem a chave.

## Alternativas consideradas

| Alternativa | Motivo para descartar |
|---|---|
| Proteger o arquivo apenas por permissões do sistema operacional | Uma cópia obtida do arquivo conteria o conteúdo das definições em claro. |
| Colocar a chave no próprio banco | Uma cópia do banco incluiria os dados e a chave de recuperação. |
| Validar a chave usando apenas o primeiro workflow disponível | O banco perderia o vínculo com a chave quando o último workflow fosse excluído. |

## Consequências

- A recuperação das definições depende da chave original. O operador conserva a chave separadamente do banco e das suas cópias de segurança. [Procedimento de configuração](../../../README.md)
- Identificador, proprietário, versão e demais metadados consultáveis ficam visíveis no arquivo. As definições ficam em claro na memória durante seu processamento e nos arquivos JSON fornecidos pela pessoa.
- Falhas de chave ou de autenticação de conteúdo impedem a operação protegida. A troca de chave fica para uma etapa posterior. [AES-GCM em `cryptography`](https://cryptography.io/en/latest/hazmat/primitives/aead/#cryptography.hazmat.primitives.ciphers.aead.AESGCM)
