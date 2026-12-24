# Matriz de funcionalidades

Estado em 0.0.35.

Estados: **feito** (com teste automático), **parcial**, **falta**, **bloqueado** (depende de outra
biblioteca). A engine é o simple-phone 0.1.38.

## Contas

| Funcionalidade                                                        | Estado    | Testes                         | Limitações                                                                              |
| --------------------------------------------------------------------- | --------- | ------------------------------ | --------------------------------------------------------------------------------------- |
| Várias contas simultâneas: Registro, Por IP, Local                    | feito     | `test_engine`, `test_accounts` | 64 contas por processo                                                                  |
| Registrar e remover o registro                                        | parcial   | `test_app` (eventos)           |                                                                                         |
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
| Modo DTMF por conta: RFC 4733, SIP INFO ou in-band                    | feito     | `test_incoming`, `test_engine` |                                                                                         |
| Toque por conta: padrão, silencioso ou um WAV                         | parcial   | `test_incoming`, `test_engine` | WAV que sumiu cai no padrão                                                             |
| Codecs no editor da conta                                             | feito     | `test_incoming`                | Do endpoint: é a lista de Ajustes, vale para todas                                      |
| Keep alive por OPTIONS, com latência                                  | feito     | `test_accounts`                |                                                                                         |
| Porta SIP local por conta                                             | feito     | `test_engine`                  |                                                                                         |
| Transporte, STUN, IP público, bind, User-Agent por conta              | bloqueado |                                | São do endpoint: ficam em Ajustes                                                       |
| AMD e RTT por conta                                                   | feito     | `test_live`, `test_engine`     | O veredito do AMD vai para Logs; o texto da chamada fica até o Sonare fechar            |
| TLS                                                                   | parcial   |                                |                                                                                         |

## Chamadas e áudio

| Funcionalidade                                           | Estado  | Testes                              | Limitações                                                                             |
| -------------------------------------------------------- | ------- | ----------------------------------- | -------------------------------------------------------------------------------------- |
| Telefone flutuante: teclado, contatos, repetir           | feito   | `test_desk`, `test_app`             |                                                                                        |
| Janela estreita: menu embaixo, telefone em tela cheia    | feito   | `test_narrow`                       |                                                                                        |
| Originar, atender, recusar, desligar                     | feito   | `test_engine`, `test_desk`          |                                                                                        |
| Espera e mudo                                            | feito   | `test_engine`, `test_desk`          |                                                                                        |
| DTMF                                                     | feito   | `test_desk`, `test_engine`          | O método é da conta (ver Contas)                                                       |
| Toque das chamadas recebidas, em loop até atender        | parcial | `test_incoming`, `test_engine`      | Sem toque com mídia silent                                                             |
| Tom nas teclas do discador (Ajustes > Áudio)             | parcial | `test_incoming`, `test_engine`      | Desligado por padrão                                                                   |
| Mídia antecipada: 183 com SDP antes de atender           | feito   | `test_incoming`, `test_engine`      | Ajustes > Áudio; desligada por padrão                                                  |
| Recusar com 486 (ocupado) ou 480 (indisponível)          | feito   | `test_incoming`, `test_engine`      | Menu ao lado de Recusar                                                                |
| Várias chamadas ao mesmo tempo                           | feito   | `test_app`                          |                                                                                        |
| Transferência cega                                       | feito   | `test_diagnostics`                  |                                                                                        |
| Transferência assistida                                  | feito   | `test_engine`, `test_desk`          |                                                                                        |
| Conferência                                              | feito   | `test_diagnostics`                  | Mistura local                                                                          |
| Gravação manual e automática                             | feito   | `test_diagnostics`, `test_settings` | WAV; automática desligada por padrão                                                   |
| Ouvir a gravação, uma faixa por lado                     | parcial | `test_player`                       | Só na pasta de gravações; em `--web` sem `Range` (buscar em arquivo longo pode falhar) |
| Dispositivos, ganho, tom de teste, eco, ordem dos codecs | parcial | `test_settings`                     | Níveis e volume durante a chamada                                                      |
| Tocar um WAV na chamada                                  | feito   | `test_live`, `test_engine`          | Só WAV                                                                                 |
| Simular perda de pacotes, recebidos e enviados           | feito   | `test_live`                         | A mesma para todas as contas                                                           |
| Aviso de mudança de rede                                 | parcial |                                     | Manual, por botão                                                                      |
| Notificação do sistema, bandeja                          | feito   | `test_desktop`                      |                                                                                        |
| Sair enquanto a engine para                              | parcial |                                     | A janela não espera a engine                                                           |

## Início e Histórico

| Funcionalidade                                                        | Estado  | Testes                                  | Limitações                                                       |
| --------------------------------------------------------------------- | ------- | --------------------------------------- | ---------------------------------------------------------------- |
| Início: resumo do dia, recentes, contas, keep alive, contatos         | feito   | `test_desk`, `test_home`                | Personalizar muda ordem, coluna e esconde                        |
| Avisos no Início, cada um com o botão do conserto                     | feito   | `test_home_cards`                       | Disco: 1 GiB; só Linux e Windows medem a pasta                   |
| Qualidade no Início: MOS, jitter, perda, codecs, 24 h e 7 dias        | feito   | `test_home_cards`                       | Jitter e perda vêm do RTP guardado da chamada                    |
| Modo no Início: Não perturbe, Atender automático, Gravar              | feito   | `test_home_cards`                       | Os dois primeiros são da conta de saída                          |
| Scripts fixados no Início                                             | feito   | `test_automation`                       |                                                                  |
| Histórico persistente com busca e filtros                             | feito   | `test_desk`, `test_units`               | Teto de 5000 chamadas                                            |
| Notas e etiquetas por chamada, na busca e na lista                    | feito   | `test_history_notes`                    | 4000 caracteres; 20 etiquetas de 32                              |
| Filtro Scripts: chamadas discadas por um script                       | feito   | `test_history_notes`, `test_automation` | Só as que o script discou; as atendidas não                      |
| Período: Hoje, Ontem, 7 dias, 30 dias, Tudo e datas                   | feito   | `test_history_notes`                    | Dia local, de meia-noite a meia-noite                            |
| Limpar o histórico: mais antigas que 7, 30, 90 dias ou tudo           | feito   | `test_history_notes`                    | Sem cópia de segurança; apaga as gravações                       |
| Copiar resumo da chamada                                              | feito   | `test_history_notes`                    | Texto simples, sem notas                                         |
| Chamada em andamento no topo da lista                                 | feito   | `test_desk`                             |                                                                  |
| Cartão da chamada: métricas e controles                               | feito   | `test_desk`, `test_diagnostics`         | Sem AMD                                                          |
| Sinalização e RTP guardados por chamada                               | feito   | `test_diagnostics`                      |                                                                  |
| Ladder SIP: bruta, cabeçalhos, SDP, diferenças                        | feito   | `test_diagnostics`                      | O que a engine viu, com linhas de RTP e DTMF                     |
| PDD e "Encerrada por" no cartão da chamada                            | feito   | `test_player`                           | Da engine; do rastro SIP nas chamadas antigas                    |
| Relatório RTP: TX e RX, gráficos                                      | feito   | `test_diagnostics`                      | Lado TX depende do RTCP do outro lado                            |
| Exportar escada, mensagens e relatório                                | feito   | `test_diagnostics`                      | Sem credenciais; com números e IPs                               |
| Estatísticas como cartões do Início: taxas, MOS, gráficos por período | feito   | `test_tools`                            | Substitui a página Painel, removida na 0.0.15                    |
| PCAP                                                                  | parcial | `test_diagnostics`                      | SIP, e o RTP com o ajuste ligado; sem captura de rede (ADR 0003) |

## Contatos e mensagens

| Funcionalidade                                            | Estado    | Testes                     | Limitações                                              |
| --------------------------------------------------------- | --------- | -------------------------- | ------------------------------------------------------- |
| Lista por letra, busca, contador                          | feito     | `test_contacts`            |                                                         |
| Contato aberto: Detalhes, Mensagens, Chamadas             | feito     | `test_contacts`            |                                                         |
| Vários números com rótulo, conta preferida, notas         | feito     | `test_contacts`            |                                                         |
| BLF por SUBSCRIBE (livre ou ocupado)                      | feito     | `test_contacts`            |                                                         |
| BLF tocando e em chamada                                  | bloqueado |                            | A engine não repassa o estado do diálogo                |
| Mensagens SIP no contato, com estado de entrega           | feito     | `test_contacts`            | Teto de 500 por interlocutor                            |
| Página Mensagens: busca, não lidas, conversa aberta       | feito     | `test_messages`            | Selo de não lidas na barra lateral; corpo em texto puro |
| Aviso de digitação, nos dois sentidos (RFC 3994)          | feito     | `test_live`, `test_engine` | O seu pode ser desligado                                |
| Tentar de novo uma mensagem não entregue                  | feito     | `test_messages`            | Reenvia pela mesma conta                                |
| Contato ↔ conversa ↔ Histórico (links)                    | feito     | `test_messages`            | O Histórico filtra só pelo 1º número                    |
| Importar vCard 2.1, 3.0 e 4.0; CSV do Google e do Outlook | feito     | `test_contacts`            | Pula duplicados                                         |
| Duplicar contato                                          | parcial   | `test_contacts`            | Abre a cópia sem números: número é único                |
| Correio de voz (MWI)                                      | parcial   | `test_contacts` (eventos)  |                                                         |
| Atalhos Ctrl+N e Ctrl+F em Contatos                       | feito     | `test_commands`            | Valem em qualquer página                                |

## Scripts

| Funcionalidade                                                                               | Estado    | Testes            | Limitações                                            |
| -------------------------------------------------------------------------------------------- | --------- | ----------------- | ----------------------------------------------------- |
| Lista com busca, filtros, fixar, ativo, rodar, última vez                                    | feito     | `test_automation` |                                                       |
| Editor de fluxo em cartões: blocos, propriedades, desfazer, arrastar um passo para reordenar | feito     | `test_automation` |                                                       |
| Zoom do fluxo: aumentar, diminuir e tamanho real                                             | feito     | `test_automation` | De 50% a 150%                                         |
| 26 tipos de passo e 10 modelos                                                               | feito     | `test_automation` |                                                       |
| Gatilhos manual, intervalo, cron e chamada recebida                                          | feito     | `test_automation` | Só com Ativo ligado                                   |
| Gatilhos "registro" e "depois de" (script ou abertura)                                       | feito     | `test_voice`      | Uma execução por vez, os outros esperam; cadeia até 5 |
| Passos notificar e webhook                                                                   | feito     | `test_automation` | O webhook falha a etapa se a resposta não for 2xx     |
| Entradas perguntadas ao rodar                                                                | feito     | `test_automation` |                                                       |
| Resumo por número, gráficos e CSV                                                            | feito     | `test_automation` |                                                       |
| Comparar duas execuções de um script                                                         | feito     | `test_automation` | Só execuções terminadas                               |
| Ouvir (STT) e falar (TTS), em Ajustes › Voz                                                  | parcial   | `test_voice`      | Extra `voz`; modelo e voz do usuário, nada é baixado  |
| Limites e destinos autorizados                                                               | feito     | `test_automation` | Até 100 chamadas por execução                         |

## Logs e ferramentas

| Funcionalidade                                                              | Estado    | Testes                           | Limitações                                                 |
| --------------------------------------------------------------------------- | --------- | -------------------------------- | ---------------------------------------------------------- |
| Logs: Tudo, Erros, SIP, RTP, DTMF; busca; conta; pausar; copiar; limpar     | feito     | `test_logs`                      | Últimas 500 linhas na tela                                 |
| Mensagem SIP inteira, causa provável, Ver a chamada                         | feito     | `test_logs`                      |                                                            |
| Logs: erros e avisos do PJSIP (origem `pjsip`)                              | feito     | `test_logs`                      | Só níveis 1 e 2; é onde aparece o certificado TLS recusado |
| Logs: AMD                                                                   | bloqueado |                                  | A engine não entrega                                       |
| Logs: rolar para cima pausa                                                 | bloqueado |                                  | O Ardor não avisa a rolagem                                |
| OPTIONS avulso                                                              | feito     | `test_tools`                     | Resultados só na memória                                   |
| Calculadoras: banda por codec; troncos para uma carga (Erlang B)            | feito     | `test_tools`                     |                                                            |
| Inspetores de URI, SDP e mensagem                                           | feito     | `test_tools`                     | Não confere Content-Length                                 |
| Referência de códigos SIP                                                   | feito     | `test_tools`                     |                                                            |
| Testador do plano de discagem                                               | feito     | `test_tools`                     |                                                            |
| DNS A/AAAA, SRV e teste TCP                                                 | feito     | `test_tools`                     | Sem SRV no Windows                                         |
| Teste de TLS: certificado, validade, por que foi recusado                   | parcial   | `test_tools`                     | Certificado recusado mostra o motivo, não os campos        |
| Teste STUN: o endereço visto de fora                                        | feito     | `test_tools`                     | IPv4; não testa se a porta RTP responde                    |
| Calculadoras: MOS (E-model), timers SIP, digest, sub-rede, tabela de codecs | feito     | `test_tools`                     | O MOS é uma estimativa, para cinco codecs                  |
| Trace de fora: texto colado, `.pcap` ou `.pcapng`, como ladder              | feito     | `test_diagnostics`, `test_tools` | UDP e TCP, IPv4 e IPv6; sem TLS, sem fragmentos IP         |
| Comparar duas chamadas lado a lado                                          | feito     | `test_diagnostics`               | Só chamadas do histórico                                   |
| Oferta SDP ao lado da resposta                                              | feito     | `test_diagnostics`               | Só áudio                                                   |
| Pacote da chamada em um `.zip`                                              | feito     | `test_diagnostics`               | Só SIP no `.pcap`; log só desta sessão                     |
| Aviso de SIP reescrito (SIP ALG)                                            | feito     | `test_diagnostics`               | Pelo Via das respostas                                     |
| Achados na chamada                                                          | feito     | `test_diagnostics`               |                                                            |
| Exportar a chamada como cenário SIPp                                        | parcial   | `test_diagnostics`               | Só o lado que enviou                                       |
| Diagnóstico de NAT                                                          | parcial   |                                  | Precisa de um servidor STUN salvo                          |
| Editor de mensagens SIP arbitrárias                                         | falta     |                                  | Fora de propósito: risco de abuso                          |

## Ajustes

| Funcionalidade                                                                               | Estado | Testes                         | Limitações                                                    |
| -------------------------------------------------------------------------------------------- | ------ | ------------------------------ | ------------------------------------------------------------- |
| Variáveis com ambientes e segredos no cofre                                                  | feito  | `test_settings`                | Sem `${env.X}`; cartão Ambiente e tabela com valores na linha |
| Rede e NAT: portas, interface, transporte, User-Agent, STUN, IP público                      | feito  | `test_settings`, `test_engine` | Mudar reinicia a engine                                       |
| Gravação: quando, pasta, nome, retenção                                                      | feito  | `test_settings`                |                                                               |
| Webhooks com HMAC-SHA256                                                                     | feito  | `test_settings`                |                                                               |
| Aparência: tema, cor, raio, escala                                                           | feito  | `test_settings`                |                                                               |
| Exportar e importar a configuração em .zip (TOML); editar o `config.toml` no app ou em outro | feito  | `test_bundle`, `test_settings` | Junta por id, nada apagado, cópia antes                       |
| Senhas cifradas no .zip                                                                      | feito  | `test_bundle`, `test_settings` | Só preenche as que faltam na outra máquina                    |

## Plataforma

| Funcionalidade                                                                                      | Estado  | Testes                            | Limitações                                                                                                                 |
| --------------------------------------------------------------------------------------------------- | ------- | --------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Menu, barra recolhível, Ctrl+K, atalhos                                                             | feito   | `test_desk`, visual               |                                                                                                                            |
| Paleta: páginas, seções de Ajustes, chamada ativa                                                   | feito   | `test_commands`                   | O que se digita sem casar com um comando vira "Ligar para <texto>" (o mesmo caminho do discador)                           |
| Atalhos de chamada: atender, desligar, mudo, espera, transferir, rediscar                           | feito   | `test_commands`                   | Agem sobre a chamada ativa; sem chamada, nada                                                                              |
| Menus: Arquivo, Exibir, Chamada, Ajuda; Sobre; Reconectar contas                                    | feito   | `test_commands`                   | Tela cheia e Sempre no topo só na janela do app                                                                            |
| Janela em Ajustes › Geral: iniciar com o sistema, minimizado, fechar para a bandeja, sempre no topo | parcial | `test_home_cards`, `test_desktop` | O macOS não faz; fechar para a bandeja só com a bandeja ativa                                                              |
| Zoom (Ctrl+=, Ctrl+-, Ctrl+0)                                                                       | feito   | `test_commands`                   | Anda pelas escalas do painel Aparência: 90, 100, 110, 125                                                                  |
| Idiomas: mecanismo e catálogos                                                                      | parcial | `test_i18n`                       | Inglês é o padrão; textos fixos do Ardor (rodapé da paleta, cores base) ainda em inglês no pt-BR; vale na próxima abertura |
| Instância única                                                                                     | feito   | `test_units`                      |                                                                                                                            |
| `sip:` e `tel:` pela linha de comando                                                               | feito   | `test_units`, `test_diagnostics`  | Só preenche o discador                                                                                                     |
| Senhas no cofre do sistema                                                                          | feito   | `test_app`, `test_units`          |                                                                                                                            |
| Atalhos globais: atender, desligar, mostrar a janela (Ajustes > Geral)                              | parcial | `test_desktop`                    | Desligados por padrão; não no Wayland; usa o pynput                                                                        |
| IA opcional                                                                                         | falta   |                                   | RFC 0002, rascunho                                                                                                         |
| Release por tag (workflow `publish`)                                                                | parcial |                                   |                                                                                                                            |
| Instalador de Windows (.msi, Briefcase)                                                             | parcial |                                   | Sem assinatura (o SmartScreen avisa)                                                                                       |
| Zip portátil de Windows                                                                             | parcial |                                   | Sem assinatura                                                                                                             |
| Aviso de versão nova, "Verificar agora" e Ajuda > Verificar atualizações                            | feito   | `test_updates`                    | Aviso desligado por padrão; só avisa e abre a página, não instala                                                          |
| AppImage de Linux (`packaging/appimage.sh`)                                                         | parcial |                                   |                                                                                                                            |
| AUR                                                                                                 | falta   |                                   |                                                                                                                            |
