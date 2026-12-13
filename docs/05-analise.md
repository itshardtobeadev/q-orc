# Classes de análise

O [diagrama BCE](05-analise.puml) mostra as fronteiras de interação, os controles de cada caso de uso e as entidades envolvidas. As fronteiras recebem as entradas e exibem os resultados. Os controles coordenam as operações. `Usuario` representa a conta, e `Sessao` representa o acesso ativo de uma conta autenticada.

## Rastreabilidade caso de uso → classe de controle

| Caso de uso | Fronteira | Controle | Entidades |
|---|---|---|---|
| UC01 Cadastrar usuário | InterfaceDeUsuarios | CadastroDeUsuario | Usuario, Sessao |
| UC02 Listar usuários | InterfaceDeUsuarios | ListagemDeUsuarios | Usuario, Sessao |
| UC03 Autenticar | InterfaceDeAcesso | Autenticacao | Usuario, Sessao |
| UC04 Encerrar sessão | InterfaceDeAcesso | EncerramentoDeSessao | Sessao |
| UC05 Inicializar administrador | InterfaceDeInicializacao | InicializacaoDeAdministrador | Usuario |

Os papéis diferenciam as permissões das contas. A análise usa uma entidade `Usuario` para ambos os papéis.
