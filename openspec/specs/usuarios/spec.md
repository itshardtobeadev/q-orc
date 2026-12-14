# usuarios Specification

## Purpose

Gerenciar contas do q-orc, da criação do primeiro administrador ao cadastro, à consulta e ao encerramento de sessões. As permissões identificam quais operações cada papel pode executar.

[Política padrão do AWS IAM](https://docs.aws.amazon.com/pt_br/IAM/latest/UserGuide/id_credentials_passwords_account-policy.html#default-policy-details) · [Cronograma da disciplina](../../../docs/00-entregas.md)

## Requirements

### Requirement: RF01 — Cadastrar usuário

O sistema DEVE permitir que um administrador autenticado cadastre uma conta com login, senha e papel `ADMIN` ou `USER`. O login DEVE ser único no armazenamento selecionado. O cadastro DEVE seguir RF02 e RF03.

**Prioridade:** Essencial
**Casos de uso:** UC01

#### Scenario: Cadastro válido
- **GIVEN** um administrador autenticado e um login disponível
- **WHEN** ele cadastra uma conta com dados válidos e papel USER
- **THEN** o sistema registra a conta com papel USER e confirma o cadastro

#### Scenario: Login já cadastrado
- **GIVEN** que já existe uma conta no armazenamento com o mesmo login após o tratamento do RF02
- **WHEN** um administrador tenta cadastrar outra conta com esse login
- **THEN** o sistema informa que o login já está em uso e preserva a conta cadastrada

#### Scenario: Cadastro por usuário comum
- **GIVEN** uma sessão ativa de usuário comum
- **WHEN** ele solicita o cadastro de uma conta
- **THEN** o sistema informa que a operação é restrita a administradores e mantém o cadastro de contas

### Requirement: RF02 — Validar login

O sistema DEVE remover espaços em branco das extremidades e aplicar normalização Unicode NFC ao login. O login resultante DEVE ter entre 1 e 12 caracteres Unicode e não pode conter caracteres numéricos Unicode. A comparação de logins usa o valor tratado e distingue maiúsculas de minúsculas.

**Prioridade:** Essencial
**Casos de uso:** UC01, UC05

#### Scenario: Login vazio após remover espaços
- **GIVEN** um cadastro com login vazio ou composto apenas de espaços em branco
- **WHEN** o sistema valida o login
- **THEN** o sistema recusa o cadastro por ausência de login

#### Scenario: Login com doze caracteres
- **GIVEN** um login com 12 caracteres e sem números após o tratamento
- **WHEN** o sistema valida o login
- **THEN** o sistema aceita o login quanto ao formato

#### Scenario: Login com mais de doze caracteres
- **GIVEN** um login com 13 caracteres sem números após o tratamento
- **WHEN** o sistema valida o login
- **THEN** o sistema recusa o cadastro por exceder o limite de 12 caracteres

#### Scenario: Login com caractere numérico
- **GIVEN** um login de tamanho válido contendo um caractere numérico
- **WHEN** o sistema valida o login
- **THEN** o sistema recusa o cadastro e informa que o login não pode conter números

#### Scenario: Login com acento Unicode
- **GIVEN** um login com letra acentuada em forma decomposta e espaços nas extremidades
- **WHEN** o sistema valida o login
- **THEN** o sistema usa a forma NFC sem os espaços das extremidades

### Requirement: RF03 — Validar senha

O sistema DEVE aceitar senhas de 8 a 128 caracteres Unicode com pelo menos três tipos entre maiúsculas, minúsculas, dígitos decimais e símbolos. A senha DEVE ser diferente do login tratado, comparados em Unicode NFC.

**Prioridade:** Essencial
**Casos de uso:** UC01, UC05

Símbolos aceitos na composição: `! @ # $ % ^ & * ( ) _ + - = [ ] { } | '`. A comparação em NFC se aplica somente à igualdade com o login. A senha é preservada como digitada para verificação criptográfica.

#### Scenario: Senha com sete caracteres
- **GIVEN** uma senha com 7 caracteres e pelo menos três tipos válidos
- **WHEN** o sistema valida a senha
- **THEN** o sistema recusa o cadastro e informa que a senha precisa de pelo menos 8 caracteres

#### Scenario: Senha com oito caracteres
- **GIVEN** uma senha com 8 caracteres, exatamente três tipos válidos e diferente do login
- **WHEN** o sistema valida a senha
- **THEN** o sistema aceita a senha quanto às regras de cadastro

#### Scenario: Senha com cento e vinte e oito caracteres
- **GIVEN** uma senha com 128 caracteres que cumpre as demais regras
- **WHEN** o sistema valida a senha
- **THEN** o sistema aceita a senha quanto ao limite máximo

#### Scenario: Senha com mais de cento e vinte e oito caracteres
- **GIVEN** uma senha com 129 caracteres que cumpre as demais regras
- **WHEN** o sistema valida a senha
- **THEN** o sistema recusa o cadastro e informa o limite de 128 caracteres

#### Scenario: Senha com dois tipos válidos
- **GIVEN** uma senha de tamanho válido com maiúsculas, minúsculas e um caractere fora da lista de símbolos
- **WHEN** o sistema valida a senha
- **THEN** o sistema recusa o cadastro por reconhecer apenas dois tipos válidos

#### Scenario: Senha igual ao login
- **GIVEN** uma senha que cumpre as regras de tamanho e composição, equivalente em NFC ao login tratado
- **WHEN** o sistema valida a senha
- **THEN** o sistema recusa o cadastro e informa que a senha deve ser diferente do login

### Requirement: RF04 — Listar usuários

O sistema DEVE permitir que um administrador autenticado liste todas as contas do armazenamento atual, exibindo o login e o papel de cada conta.

**Prioridade:** Essencial
**Casos de uso:** UC02

#### Scenario: Listagem por administrador
- **GIVEN** um administrador autenticado e três contas cadastradas, incluindo a sua
- **WHEN** ele lista os usuários
- **THEN** o sistema exibe o login e o papel das três contas

#### Scenario: Listagem por usuário comum
- **GIVEN** um usuário comum autenticado
- **WHEN** ele solicita a listagem de usuários
- **THEN** o sistema recusa a operação e não retorna dados das contas

### Requirement: RF05 — Autenticar usuário

O sistema DEVE verificar login e senha, estabelecer uma sessão em caso de sucesso e vincular o papel à conta autenticada. Uma tentativa rejeitada DEVE receber a mesma mensagem para login inexistente e senha incorreta.

**Prioridade:** Essencial
**Casos de uso:** UC03

#### Scenario: Credenciais válidas
- **GIVEN** uma conta cadastrada com papel USER
- **WHEN** a pessoa informa o login e a senha corretos
- **THEN** o sistema abre uma sessão para a conta com papel USER

#### Scenario: Credenciais rejeitadas
- **GIVEN** uma tentativa com login inexistente e outra com senha incorreta para um login existente
- **WHEN** o sistema verifica as tentativas
- **THEN** o sistema recusa ambas com a mensagem «Login ou senha inválidos» e não inicia uma sessão

#### Scenario: Operação protegida sem sessão
- **GIVEN** uma pessoa sem sessão ativa
- **WHEN** ela tenta cadastrar ou listar usuários pela CLI ou pela API
- **THEN** o sistema recusa a operação e solicita autenticação

### Requirement: RF06 — Encerrar sessão

O sistema DEVE encerrar a sessão ativa a pedido da pessoa autenticada e rejeitar seu uso em operações posteriores.

**Prioridade:** Essencial
**Casos de uso:** UC04

#### Scenario: Acesso após sair
- **GIVEN** um administrador com uma sessão ativa
- **WHEN** ele encerra a sessão e tenta listar usuários com a sessão encerrada
- **THEN** o sistema recusa a listagem e exige nova autenticação

### Requirement: RF07 — Inicializar administrador

O sistema DEVE oferecer um procedimento local explícito para criar a primeira conta ADMIN em um armazenamento vazio. O operador informa as credenciais, com a entrada da senha sem eco na CLI. O cadastro inicial DEVE seguir RF02 e RF03.

**Prioridade:** Essencial
**Casos de uso:** UC05

#### Scenario: Primeiro acesso à instalação
- **GIVEN** um armazenamento vazio
- **WHEN** o operador inicia o procedimento e informa credenciais válidas
- **THEN** o sistema cadastra uma conta com papel ADMIN

#### Scenario: Inicialização repetida
- **GIVEN** um armazenamento com uma conta cadastrada
- **WHEN** o operador tenta executar o procedimento inicial outra vez
- **THEN** o sistema recusa o procedimento e preserva as contas já cadastradas

### Requirement: RF08 — Registrar tentativas de autenticação

O sistema DEVE gravar um evento por tentativa de abrir sessão processada com armazenamento disponível. O evento DEVE conter o instante em UTC, a ação de autenticação, o resultado e o identificador da conta quando ela for localizada. O evento NÃO DEVE conter o login informado, a senha, o hash ou o token da sessão.

**Prioridade:** Essencial
**Casos de uso:** UC03

#### Scenario: Autenticação bem-sucedida
- **GIVEN** uma conta cadastrada e o armazenamento de eventos disponível
- **WHEN** a pessoa entra com suas credenciais válidas
- **THEN** o sistema grava 1 evento de sucesso em UTC com o identificador da conta e estabelece a sessão

#### Scenario: Autenticações rejeitadas
- **GIVEN** uma tentativa com senha incorreta de uma conta existente e outra com login inexistente
- **WHEN** o sistema processa as tentativas
- **THEN** são gravados 2 eventos de rejeição, com o identificador apenas para a conta localizada, sem modificar a mensagem genérica de RF05 ou gravar credenciais

#### Scenario: Falha ao gravar evento de autenticação
- **GIVEN** credenciais válidas e uma falha de gravação no armazenamento de eventos
- **WHEN** a pessoa tenta entrar
- **THEN** a operação informa a falha de armazenamento, abre 0 sessões e preserva os eventos já gravados
