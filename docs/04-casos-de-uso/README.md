# Casos de uso de gerenciamento de usuários

## 6.1 Diagrama de casos de uso

[Diagrama UML em PlantUML](casos-de-uso.puml)

Usuário comum e administrador podem autenticar e encerrar a própria sessão. Cadastro e listagem exigem papel administrativo. A inicialização é uma operação local separada, disponível enquanto o armazenamento selecionado estiver vazio.

## Índice e rastreabilidade

| Caso de uso | Ator principal | Requisitos |
|---|---|---|
| UC01 Cadastrar usuário | Administrador | RF01, RF02, RF03, NF-SEG-01, NF-CON-01, NF-MAN-01 |
| UC02 Listar usuários | Administrador | RF04, NF-SEG-01, NF-CON-01, NF-MAN-01, NF-USA-01 |
| UC03 Autenticar | Administrador, usuário comum | RF05, RF08, NF-SEG-01 |
| UC04 Encerrar sessão | Administrador, usuário comum | RF06 |
| UC05 Inicializar administrador | Operador da instalação | RF02, RF03, RF07, NF-SEG-01, NF-CON-01, NF-MAN-01 |

Cadastro e listagem são o núcleo da S1. A CLI da S2 acrescenta a inicialização do administrador, o login e o encerramento da sessão. A listagem é acessível em uma seleção do menu após a autenticação administrativa.
