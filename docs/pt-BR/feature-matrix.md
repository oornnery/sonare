# Matriz de funcionalidades

Estado em 0.0.15.

**Plataformas**: tudo abaixo foi testado só em Linux. Windows x86_64 e macOS arm64 têm wheel do
simple-phone e do PySide6, mas nenhum teste.

Estados: **feito** (com teste automático), **parcial**, **falta**, **bloqueado** (depende de outra
biblioteca). A engine é o simple-phone 0.1.32.

## Contas

| Funcionalidade                                                        | Estado    | Testes                         | Limitações                                                                              |
| --------------------------------------------------------------------- | --------- | ------------------------------ | --------------------------------------------------------------------------------------- |
| Várias contas simultâneas: Registro, Por IP, Local                    | feito     | `test_engine`, `test_accounts` | 64 contas por processo                                                                  |
| Registrar e remover o registro                                        | parcial   | `test_app` (eventos)           | Sem teste contra um registrar de verdade                                                |
| Chamada direta por IP ou URI                                          | feito     | `test_app`                     |                                                                                         |
| Lista com busca, filtros por estado e por tipo                        | feito     | `test_accounts`                |                                                                                         |
| Testar (REGISTER de novo e OPTIONS)                                   | feito     | `test_accounts`                | Sem credenciais: 401/407 quer dizer "vivo"                                              |
| Não perturbe por conta e em todas; conta padrão; duplicar             | feito     | `test_accounts`                |                                                                                         |
| Importar e exportar JSON                                              | feito     | `test_diagnostics`             | A exportação não leva senhas; entram desligadas e sem auto-atender                      |
| Importar sem id ou sem senha                                          | feito     | `test_accounts`                | A senha vira a variável secreta `${ROTULO_PASSWORD}`, preenchida em Ajustes > Variáveis |
| Edição em lote das contas marcadas                                    | feito     | `test_accounts`                | Servidor, domínio, porta, senha, ligada/desligada                                       |
| Editor em página, com prévia de discagem                              | feito     | `test_accounts`                |                                                                                         |
| Dial plan, regras, prefixo e sufixo                                   | feito     | `test_units`                   |                                                                                         |
| Headers extras com `${var}`, limite de chamadas, chamadas por segundo | feito     | `test_accounts`                |                                                                                         |
| Ocupado se em chamada, auto-atender                                   | feito     | `test_diagnostics`             |                                                                                         |
| Atender depois de N s (0 a 30), cancelado se a chamada acaba antes    | feito     | `test_incoming`, `test_engine` | Toca durante a espera                                                                   |
| Modo DTMF por conta: RFC 4733, SIP INFO ou in-band                    | feito     | `test_incoming`, `test_engine` | O in-band depende do áudio real, não conferido                                          |
| Toque por conta: padrão, silencioso ou um WAV                         | parcial   | `test_incoming`, `test_engine` | Áudio real não conferido; WAV que sumiu cai no padrão                                   |
| Codecs no editor da conta                                             | feito     | `test_incoming`                | Do endpoint: é a lista de Ajustes, vale para todas                                      |
| Keep alive por OPTIONS, com latência                                  | feito     | `test_accounts`                |                                                                                         |
| Porta SIP local por conta                                             | feito     | `test_engine`                  |                                                                                         |
| Transporte, STUN, IP público, bind, User-Agent por conta              | bloqueado |                                | São do endpoint: ficam em Ajustes                                                       |
| AMD e RTT por conta                                                   | falta     |                                | Ainda não ligados na conta                                                              |
| TLS                                                                   | parcial   |                                | Registro testado no Linux; falta uma ligação com SRTP e um PBX real                     |

## Chamadas e áudio

| Funcionalidade                                           | Estado  | Testes                              | Limitações                                                                                                                            |
| -------------------------------------------------------- | ------- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Telefone flutuante: teclado, contatos, repetir           | feito   | `test_desk`, `test_app`             | Teclado sem as letras sob os números                                                                                                  |
| Originar, atender, recusar, desligar                     | feito   | `test_engine`, `test_desk`          |                                                                                                                                       |
| Espera e mudo                                            | feito   | `test_engine`, `test_desk`          | Sem teste com áudio real                                                                                                              |
| DTMF                                                     | feito   | `test_desk`, `test_engine`          | O método é da conta (ver Contas)                                                                                                      |
| Toque das chamadas recebidas, em loop até atender        | parcial | `test_incoming`, `test_engine`      | Áudio real não conferido; sem toque com mídia silent                                                                                  |
| Tom nas teclas do discador (Ajustes > Áudio)             | parcial | `test_incoming`, `test_engine`      | Desligado por padrão; áudio real não conferido                                                                                        |
| Mídia antecipada: 183 com SDP antes de atender           | feito   | `test_incoming`, `test_engine`      | Ajustes > Áudio; desligada por padrão                                                                                                 |
| Recusar com 486 (ocupado) ou 480 (indisponível)          | feito   | `test_incoming`, `test_engine`      | Menu ao lado de Recusar                                                                                                               |
| Várias chamadas ao mesmo tempo                           | feito   | `test_app`                          |                                                                                                                                       |
| Transferência cega                                       | feito   | `test_diagnostics`                  | Conferida à mão com três contas locais                                                                                                |
| Transferência assistida                                  | parcial | `test_diagnostics` (comando)        | Sem conferência com três pontas reais                                                                                                 |
| Conferência                                              | feito   | `test_diagnostics`                  | Mistura local; conferida à mão                                                                                                        |
| Gravação manual e automática                             | feito   | `test_diagnostics`, `test_settings` | WAV; automática desligada por padrão                                                                                                  |
| Ouvir a gravação: `<audio>` da página (`media_url`)      | parcial | `test_player`                       | Só na pasta de gravações; em `--web` sem `Range` (buscar em arquivo longo pode falhar); janela nativa (`file://`) sem teste na janela |
| Dispositivos, ganho, tom de teste, eco, ordem dos codecs | parcial | `test_settings`                     | Áudio real não conferido; sem medidor de nível                                                                                        |
| Aviso de mudança de rede                                 | parcial |                                     | Manual, por botão                                                                                                                     |
| Notificação do sistema, bandeja                          | feito   | `desktop.py`                        | No Wayland a bandeja precisa do PyGObject                                                                                             |
| Sair enquanto a engine para                              | parcial |                                     | A janela não espera a engine; não conferido no Windows                                                                                |

## Início e Histórico

| Funcionalidade                                                          | Estado | Testes                                  | Limitações                                      |
| ----------------------------------------------------------------------- | ------ | --------------------------------------- | ----------------------------------------------- |
| Início: resumo do dia, recentes, contas, keep alive, contatos           | feito  | `test_desk`, `test_home`                | Personalizar muda ordem, coluna e esconde       |
| Avisos no Início, cada um com o botão do conserto                       | feito  | `test_home_cards`                       | Disco: 1 GiB; só Linux e Windows medem a pasta  |
| Qualidade no Início: MOS, jitter, perda, codecs, 24 h e 7 dias          | feito  | `test_home_cards`                       | Jitter e perda vêm do RTP guardado da chamada   |
| Modo no Início: Não perturbe, Atender automático, Gravar                | feito  | `test_home_cards`                       | Os dois primeiros são da conta de saída         |
| Scripts fixados no Início                                               | feito  | `test_automation`                       |                                                 |
| Histórico persistente com busca e filtros                               | feito  | `test_desk`, `test_units`               | Teto de 5000 chamadas                           |
| Notas e etiquetas por chamada, na busca e na lista                      | feito  | `test_history_notes`                    | 4000 caracteres; 20 etiquetas de 32             |
| Filtro Scripts: chamadas discadas por um script                         | feito  | `test_history_notes`, `test_automation` | Só as que o script discou; as atendidas não     |
| Período: Hoje, Ontem, 7 dias, 30 dias, Tudo e datas                     | feito  | `test_history_notes`                    | Dia local, de meia-noite a meia-noite           |
| Limpar o histórico: mais antigas que 7, 30, 90 dias ou tudo             | feito  | `test_history_notes`                    | Sem cópia de segurança; apaga as gravações      |
| Copiar resumo da chamada                                                | feito  | `test_history_notes`                    | Texto simples, sem notas                        |
| Chamada em andamento no topo da lista                                   | feito  | `test_desk`                             |                                                 |
| Cartão da chamada: métricas e controles                                 | feito  | `test_desk`, `test_diagnostics`         | Sem AMD                                         |
| Sinalização e RTP guardados por chamada                                 | feito  | `test_diagnostics`                      |                                                 |
| Ladder SIP: bruta, cabeçalhos, SDP, diferenças                          | feito  | `test_diagnostics`                      | Só o que a engine viu; sem linhas de RTP e DTMF |
| PDD e "Encerrada por" no cartão da chamada                              | feito  | `test_player`                           | Da engine; do rastro SIP nas chamadas antigas   |
| Relatório RTP: TX e RX, gráficos                                        | feito  | `test_diagnostics`                      | Lado TX depende do RTCP do outro lado           |
| Exportar escada, mensagens e relatório                                  | feito  | `test_diagnostics`                      | Sem credenciais; com números e IPs              |
| Estatísticas sob os cartões do Início: taxas, MOS, gráficos por período | feito  | `test_tools`                            | Substitui a página Painel, removida na 0.0.15   |
| PCAP                                                                    | falta  |                                         | Ver ADR 0003                                    |

## Contatos e mensagens

| Funcionalidade                                            | Estado    | Testes                    | Limitações                                              |
| --------------------------------------------------------- | --------- | ------------------------- | ------------------------------------------------------- |
| Lista por letra, busca, contador                          | feito     | `test_contacts`           |                                                         |
| Contato aberto: Detalhes, Mensagens, Chamadas             | feito     | `test_contacts`           |                                                         |
| Vários números com rótulo, conta preferida, notas         | feito     | `test_contacts`           |                                                         |
| BLF por SUBSCRIBE (livre ou ocupado)                      | feito     | `test_contacts`           | Sem servidor real                                       |
| BLF tocando e em chamada                                  | bloqueado |                           | A engine não repassa o estado do diálogo                |
| Mensagens SIP no contato, com estado de entrega           | feito     | `test_contacts`           | Teto de 500 por interlocutor                            |
| Página Mensagens: busca, não lidas, conversa aberta       | feito     | `test_messages`           | Selo de não lidas na barra lateral; corpo em texto puro |
| Tentar de novo uma mensagem não entregue                  | feito     | `test_messages`           | Reenvia pela mesma conta                                |
| Contato ↔ conversa ↔ Histórico (links)                    | feito     | `test_messages`           | O Histórico filtra só pelo 1º número                    |
| Importar vCard 2.1, 3.0 e 4.0; CSV do Google e do Outlook | feito     | `test_contacts`           | Pula duplicados                                         |
| Duplicar contato                                          | parcial   | `test_contacts`           | Abre a cópia sem números: número é único                |
| Correio de voz (MWI)                                      | parcial   | `test_contacts` (eventos) | Sem servidor real                                       |
| Atalhos Ctrl+N e Ctrl+F em Contatos                       | feito     | `test_commands`           | Valem em qualquer página                                |

## Scripts

| Funcionalidade                                             | Estado    | Testes            | Limitações                                                                          |
| ---------------------------------------------------------- | --------- | ----------------- | ----------------------------------------------------------------------------------- |
| Lista com busca, filtros, fixar, ativo, rodar, última vez  | feito     | `test_automation` |                                                                                     |
| Editor de fluxo em cartões, blocos, propriedades, desfazer | feito     | `test_automation` |                                                                                     |
| Arrastar para o fluxo, zoom e organizar                    | bloqueado |                   | O Ardor não tem canvas de nós                                                       |
| 26 tipos de passo e 10 modelos                             | feito     | `test_automation` |                                                                                     |
| Gatilhos manual, intervalo, cron e chamada recebida        | feito     | `test_automation` | Só com Ativo ligado                                                                 |
| Gatilhos "registro" e "depois de" (script ou abertura)     | feito     | `test_voice`      | Uma execução por vez, os outros esperam; cadeia até 5                               |
| Passos notificar e webhook                                 | feito     | `test_automation` | O webhook falha a etapa se a resposta não for 2xx                                   |
| Entradas perguntadas ao rodar                              | feito     | `test_automation` |                                                                                     |
| Resumo por número, gráficos e CSV                          | feito     | `test_automation` |                                                                                     |
| Ouvir (STT) e falar (TTS), em Ajustes › Voz                | parcial   | `test_voice`      | Extra `voz`; modelo e voz do usuário, nada é baixado; só testado com motores falsos |
| Limites e destinos autorizados                             | feito     | `test_automation` | Até 100 chamadas por execução                                                       |

## Logs e ferramentas

| Funcionalidade                                                          | Estado    | Testes       | Limitações                                                 |
| ----------------------------------------------------------------------- | --------- | ------------ | ---------------------------------------------------------- |
| Logs: Tudo, Erros, SIP, RTP, DTMF; busca; conta; pausar; copiar; limpar | feito     | `test_logs`  | Últimas 500 linhas na tela                                 |
| Mensagem SIP inteira, causa provável, Ver a chamada                     | feito     | `test_logs`  |                                                            |
| Logs: erros e avisos do PJSIP (origem `pjsip`)                          | feito     | `test_logs`  | Só níveis 1 e 2; é onde aparece o certificado TLS recusado |
| Logs: AMD                                                               | bloqueado |              | A engine não entrega                                       |
| Logs: rolar para cima pausa                                             | bloqueado |              | O Ardor não avisa a rolagem                                |
| OPTIONS avulso                                                          | feito     | `test_tools` | Resultados só na memória                                   |
| Calculadoras: banda por codec; troncos para uma carga (Erlang B)        | feito     | `test_tools` |                                                            |
| Inspetores de URI, SDP e mensagem                                       | feito     | `test_tools` | Não confere Content-Length                                 |
| Referência de códigos SIP                                               | feito     | `test_tools` |                                                            |
| Testador do plano de discagem                                           | feito     | `test_tools` |                                                            |
| DNS A/AAAA, SRV e teste TCP                                             | feito     | `test_tools` | Sem SRV no Windows                                         |
| Diagnóstico de NAT                                                      | parcial   |              | Precisa de um servidor STUN salvo; sem teste               |
| Editor de mensagens SIP arbitrárias                                     | falta     |              | Fora de propósito: risco de abuso                          |

## Ajustes

| Funcionalidade                                                                      | Estado | Testes                         | Limitações                                                                |
| ----------------------------------------------------------------------------------- | ------ | ------------------------------ | ------------------------------------------------------------------------- |
| Variáveis com ambientes e segredos no cofre                                         | feito  | `test_settings`                | Sem `${env.X}`; cartão Ambiente e tabela com valores na linha             |
| Rede e NAT: portas, interface, transporte, User-Agent, STUN, IP público             | feito  | `test_settings`, `test_engine` | Mudar reinicia a engine                                                   |
| Gravação: quando, pasta, nome, retenção                                             | feito  | `test_settings`                |                                                                           |
| Webhooks com HMAC-SHA256                                                            | feito  | `test_settings`                |                                                                           |
| Aparência: tema, cor, raio, escala                                                  | feito  | `test_settings`                |                                                                           |
| Exportar e importar a configuração em .zip (TOML); abrir e recarregar `config.toml` | feito  | `test_bundle`, `test_settings` | Junta por id, nada apagado, cópia antes; botões no fim da lista de seções |
| Senhas cifradas no .zip                                                             | falta  |                                | Sem biblioteca de cifra entre as dependências                             |

## Plataforma

| Funcionalidade                                                                                      | Estado  | Testes                            | Limitações                                                                                                                        |
| --------------------------------------------------------------------------------------------------- | ------- | --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Menu, barra recolhível, Ctrl+K, atalhos                                                             | feito   | `test_desk`, visual               |                                                                                                                                   |
| Paleta: páginas, seções de Ajustes, chamada ativa                                                   | feito   | `test_commands`                   | O que se digita sem casar com um comando vira "Ligar para <texto>" (o mesmo caminho do discador)                                  |
| Atalhos de chamada: atender, desligar, mudo, espera, transferir, rediscar                           | feito   | `test_commands`                   | Agem sobre a chamada ativa; sem chamada, nada                                                                                     |
| Menus: Arquivo, Exibir, Chamada, Ajuda; Sobre; Reconectar contas                                    | feito   | `test_commands`                   | Tela cheia e Sempre no topo só na janela do app, sem teste na janela                                                              |
| Janela em Ajustes › Geral: iniciar com o sistema, minimizado, fechar para a bandeja, sempre no topo | parcial | `test_home_cards`, `test_desktop` | Windows só por código, sem teste; macOS não faz; fechar para a bandeja só com a bandeja ativa, sem teste na janela nativa         |
| Zoom (Ctrl+=, Ctrl+-, Ctrl+0)                                                                       | feito   | `test_commands`                   | Anda pelas escalas do painel Aparência: 90, 100, 110, 125                                                                         |
| Idiomas: mecanismo e catálogos                                                                      | parcial | `test_i18n`                       | Inglês é o padrão; textos fixos do Ardor (rodapé da paleta, cores base) ainda em inglês no pt-BR; vale na próxima abertura        |
| Instância única                                                                                     | feito   | `test_units`                      |                                                                                                                                   |
| `sip:` e `tel:` pela linha de comando                                                               | feito   | `test_units`, `test_diagnostics`  | Só preenche o discador                                                                                                            |
| Senhas no cofre do sistema                                                                          | feito   | `test_app`, `test_units`          | Cofre real sem teste automático                                                                                                   |
| Atalhos globais: atender, desligar, mostrar a janela (Ajustes > Geral)                              | parcial | `test_desktop`                    | Desligados por padrão; não no Wayland; usa o pynput; nunca testados com outro app em foco                                         |
| IA opcional                                                                                         | falta   |                                   | Não começada                                                                                                                      |
| Release por tag (workflow `publish`)                                                                | parcial |                                   | Conferido numa execução de teste; a primeira release de verdade é a 0.0.13                                                        |
| Instalador de Windows (.msi, Briefcase)                                                             | parcial |                                   | Gerado no GitHub; nunca instalado nem aberto num Windows; não abre o app depois de instalar; sem assinatura (o SmartScreen avisa) |
| Zip portátil de Windows                                                                             | parcial |                                   | Gerado no GitHub; nunca rodado num Windows; sem assinatura                                                                        |
| Aviso de versão nova, "Verificar agora" e Ajuda > Verificar atualizações                            | feito   | `test_updates`                    | Aviso desligado por padrão; só avisa e abre a página, não instala                                                                 |
| AppImage de Linux (`packaging/appimage.sh`)                                                         | parcial |                                   | Nunca gerado no GitHub nem rodado em outra máquina; só a pasta desempacotada abriu aqui                                           |
| AUR                                                                                                 | falta   |                                   |                                                                                                                                   |
