# Changelog

## 0.0.38

- Numa chamada, dígitos in-band e RFC 4733 enviados em sequência rápida chegam todos. Antes alguns se perdiam.
  simple-phone 0.1.38.
- **Ligar de novo** no Histórico, o botão de ligar de um contato no Início e os contatos do discador discam aquele
  número. Eles discavam o último número que você tinha chamado.
- Ajustes > Geral > Idioma mostra o idioma escolhido enquanto o antigo ainda está em uso.
- Ardor 0.0.58.

## 0.0.37

- Contatos, Mensagens, Logs, Contas, Scripts e Ajustes > Variáveis: sem nada para mostrar, a mensagem fica no fundo da
  página, sem o cartão cinza, como no Histórico. Em Contas e Scripts ela ocupa a página inteira.
- Ferramentas: todas ficam num menu só, à esquerda, com as calculadoras como um grupo dele. As abas de cima saíram.
- O Histórico abre mais rápido: a lista desenha 60 chamadas e acrescenta mais conforme se rola.
- Enter responde os diálogos que pedem um texto, como Nova conversa. Antes ele cancelava.
- Ardor 0.0.55.

## 0.0.36

- Exportar a configuração: **Levar as senhas junto** põe as senhas no `.zip`, cifradas com uma frase secreta. A
  importação pede a frase e preenche as senhas que faltam nesta máquina. Vem desligado.
- Windows: o ícone da bandeja é o do Ardor.
- Ardor 0.0.53.

## 0.0.35

- Ajustes > Gravação: **Esconder os dígitos digitados na chamada** troca cada dígito DTMF por "x" no relatório e no
  `.zip`. Vem desligado.
- Janela estreita: o ícone do Sonare fica no topo e abre o menu do app, e o menu de baixo tem mais espaço em volta dos
  itens.
- Histórico: em janela média, a lista ou a chamada aberta ocupa a página inteira. Antes as duas dividiam a página, e a
  lista ficava cortada.
- AppImage: abre num desktop X11 que não tem as bibliotecas da família `libxcb-cursor`. Agora elas vêm dentro dele.
- AppImage: iniciar com o sistema e trocar de perfil abrem o arquivo `.AppImage`. Antes apontavam para a pasta
  temporária de onde ele roda.
- Windows: com "Fechar para a bandeja" ligado, fechar a janela travava o Sonare. Agora ela vai para a bandeja.
- Windows: os atalhos globais funcionam, também com o Sonare na bandeja ou minimizado, e o app em foco não recebe mais
  essas teclas. Quando outro app já usa um deles, o aviso diz isso.
- Windows: "Iniciar com o sistema" agora abre o app instalado e o do `.zip` portátil.
- Windows: Arquivo > Sair e trocar de perfil travavam o Sonare. Os dois funcionam, com o Ardor 0.0.52.
- Uma conta em porta diferente da 5060, ou em TCP ou TLS, liga pelo servidor, pela porta e pelo transporte dela. Antes
  as chamadas iam para a porta 5060 por UDP. Um proxy de saída preenchido só por isso pode sair. simple-phone 0.1.37.

## 0.0.34

- Histórico: a ladder mostra cada dígito DTMF, enviado e recebido, com o método (RFC 4733, SIP INFO ou in-band) e
  quanto durou. Os dígitos enviados por um script também aparecem.
- O relatório e o `.zip` de uma chamada listam esses dígitos. Uma senha digitada durante a chamada vai junto.
- Histórico: **Exportar como PCAP (com áudio)** grava o SIP e o RTP da chamada num arquivo só, e o Wireshark o toca.
  Ligue antes "Guardar os pacotes de áudio de cada chamada" em Ajustes > Gravação. Vem desligado e guarda as 5
  últimas chamadas na memória até o Sonare fechar.
- simple-phone 0.1.36. Um áudio tocando na chamada continua depois da espera, e o áudio volta quando os dois lados
  tinham posto a chamada em espera.
- Ardor 0.0.51. No Linux as notificações também são as do Ardor, com Atender e Recusar.
- Histórico: limpar as chamadas antigas também tira da memória os pacotes de áudio delas.

## 0.0.33

- Janela estreita: o Sonare funciona a partir de 360 px de largura. Abaixo de 768 px o menu vai para baixo: Início,
  Histórico, Telefone, Contatos e Mais, que tem o perfil e as outras páginas.
- Janela estreita: o telefone ocupa a tela inteira. Uma chamada tocando ou outra página aparece na frente dele.
- Telefone: durante a chamada ele mostra com quem é e o estado dela. Um clique abre a chamada.
- Janela estreita: o Histórico mostra a lista ou a chamada aberta, uma por vez.
- Ardor 0.0.50. No Linux a bandeja é a do Ardor, e instalar não pede mais as bibliotecas cairo e GObject.
- A notificação de uma chamada tocando sai da tela quando o Sonare fecha.
- Linux: Não perturbe, na bandeja, fica desativado enquanto não há conta ativa.
- O cartão da chamada que toca continua à vista com a página rolada, também com mais de uma tocando.
- Histórico: um nome longo na linha da chamada atual não passa mais por baixo do estado dela.

## 0.0.32

- Scripts: o CSV de uma execução segue o idioma da interface, nas colunas e nos números. Em inglês passa a ter
  vírgula entre as colunas e ponto decimal; em português continua com `;` e vírgula decimal.
- Scripts: esse arquivo agora se chama `sonare-run-N.csv`, e a coluna de resultado diz Atendida ou Não atendida.
- Scripts: o texto de exemplo do passo Falar segue o idioma da interface.
- Scripts: texto que vem da rede não vira mais fórmula nesse CSV.
- Ajustes: a mensagem de servidor STUN que não responde aparece em inglês com a interface em inglês.

## 0.0.31

- Ardor 0.0.48. Menus maiores que a janela rolam, então dá para chegar aos últimos itens. Texto maior que a
  coluna da tabela termina em "…".
- Windows: o instalador e o zip portátil não levam mais o Qt, que o Sonare não usa lá.
- Ferramentas > Códigos: "Causa provável" aparece em inglês com a interface em inglês.
- README: uma seção de ferramentas.

## 0.0.30

- O Sonare está no PyPI: `uvx sonare` abre, `uv tool install sonare` instala.
- Ferramentas > Calculadoras: uma calculadora por vez, escolhida numa lista à esquerda. Cada uma tem um botão
  **Calcular**, e o Enter também funciona.
- As notificações mostram o ícone do Sonare, não o do Python. A bandeja usa o mesmo ícone.
- Imagens novas no README e na documentação.

## 0.0.29

- Ardor 0.0.46. A barra de menus, a barra lateral com o menu do Sonare, o painel do conteúdo e a barra de
  status agora são do próprio Ardor. Tudo continua no mesmo lugar.

## 0.0.28

- Chamadas: **Tocar áudio** envia um WAV para o outro lado durante a chamada, e **Parar áudio** encerra.
- Chamadas: nova aba **Texto** para o texto em tempo real (RTT). O que o outro lado digita aparece enquanto
  ele digita, e você pode responder. Ligue o Texto em tempo real na conta.
- Mensagens: a conversa mostra "digitando…" enquanto o outro lado escreve, e avisa o outro lado quando você
  escreve. Desligue o seu aviso em Ajustes > Geral.
- Scripts: nova aba **Comparar** em uma execução. Escolha outra execução do script e veja o que mudou no
  resultado, na qualidade e nos passos.
- Ajustes > Áudio: **Simular perda de pacotes** descarta parte do áudio recebido ou enviado, para ouvir uma
  rede ruim. Um aviso fica no cabeçalho enquanto estiver ligado.
- Ajustes > config.toml: o editor colore o texto e sugere tabelas, opções e seus valores enquanto você
  digita, ou com Ctrl+Espaço.
- Início: o botão do aviso "Não perturbe ligado" dizia "Desligar" no sentido de encerrar chamada em inglês
  ("Hang up"). Agora diz "Turn off".
- Segurança: o trace SIP, suas cópias e exportações, e os logs agora também escondem as chaves SRTP, a
  senha do ICE e uma resposta de autenticação dentro de uma linha de log. Antes, elas ficavam lá. Se você
  compartilhou um relatório, um .zip ou um .pcap de uma chamada, procure por `a=crypto` e `a=ice-pwd`.
- Os valores medidos (MOS, jitter, perda, tempos) seguem o idioma do app: 4.20 em inglês, 4,20 em
  português.
- Ardor 0.0.45.

## 0.0.27

- Toda página tem um título no topo, com as ações ao lado. As linhas das tabelas respondem ao mouse, e os
  dígitos do teclado mostram as letras.
- Contas: uma conta nova pede servidor, usuário e senha. O resto fica em **Avançado**, que diz quantas
  opções você mudou.
- As gravações guardam cada lado em um canal. No Histórico, o player desenha uma faixa por lado: clique
  para ir ao ponto, silencie o lado que quiser.
- Histórico: durante a chamada, barras mostram o nível de cada lado, com o **Volume** ao lado. Conta,
  período e direção foram para **Filtros**. A lista pode ser salva em CSV.
- Ajustes: edite o **config.toml** dentro do Sonare. O erro é marcado na linha, e salvar pergunta antes e
  guarda uma cópia.
- Transferência assistida: a chamada que a transferência abre agora aparece no Sonare, dos dois lados,
  com a ladder e o Desligar. Ela não toca, porque chega já atendida.
- Contas: uma conexão TLS recusada mostra o motivo na conta, como certificado inválido, em vez de só
  503.
- simple-phone 0.1.35.

## 0.0.26

- Histórico: nova aba **Comparar** em uma chamada encerrada. Escolha outra chamada e veja as duas
  ladders lado a lado, com uma tabela do que difere.
- Histórico: nova aba **SDP**. Cada oferta ao lado da resposta: codecs, tempo de pacote, direção,
  endereço, porta e protocolo, com destaque para o que mudou.
- Histórico: **Exportar tudo em um .zip** junta resumo, ladder, mensagens SIP, `.pcap`, log e relatório
  de uma chamada em um arquivo, sem credenciais.
- Histórico: a aba Log de uma chamada avisa quando algo no caminho reescreve o SIP, como o SIP ALG de
  um roteador.
- Ferramentas > Trace: abre `.pcapng` também, e lê SIP sobre TCP e sobre IPv6.

## 0.0.25

- Histórico: uma chamada encerrada exporta as mensagens SIP como um `.pcap` que o Wireshark abre.
  Traz o que o Sonare viu, sem credenciais; não é uma captura de rede.
- Histórico: a aba Log de uma chamada lista o que chama atenção: retransmissões, endereço privado no
  SDP enviado a um destino público, autenticação repetida, a recusa, demora para começar a chamar.
- Histórico: uma chamada encerrada exporta como cenário SIPp.
- Ferramentas: nova aba **Trace**. Cole mensagens SIP do sngrep, do ngrep ou de um log do Asterisk,
  ou abra um `.pcap`, e veja a ladder.
- Ferramentas > Rede: **Testar TLS** (o certificado, ou por que foi recusado) e **Testar NAT** (como
  um servidor STUN vê esta máquina).
- Ferramentas > Calculadoras: MOS para um atraso, jitter e perda; timers SIP; resposta digest;
  sub-rede; uma tabela de todos os codecs.
- Contas: a ajuda do SRTP diz que ele precisa de transporte TLS. Sem TLS a chamada é recusada.
- Ardor 0.0.43.
- `packaging/aur/PKGBUILD` para um pacote do AUR que instala o AppImage.

## 0.0.24

- Contas: duas opções novas, desligadas por padrão. **Detectar quem atendeu (AMD)** escreve em
  Logs o veredito de uma chamada feita; **Texto em tempo real (RTT)** oferece um canal de texto e
  mostra em Logs o que chegou, quando a chamada termina.
- A última tela do instalador de Windows oferece abrir o Sonare.

## 0.0.23

- Scripts: arraste o cartão de um passo sobre outro para reordenar o fluxo.
- Corrigido: num Linux sem display o Sonare termina com uma mensagem que aponta o `--web`, em vez
  de cair; com `QT_QPA_PLATFORM=offscreen` a janela não cai mais.
- A bandeja se desliga em silêncio quando não há display.
- Corrigido: ao sair, a biblioteca da bandeja imprimia um traceback no Linux.

## 0.0.22

- Corrigido: trocar de perfil reabre o Sonare com as mesmas opções da linha de comando (`--web`, `--port`).
- Corrigido: dar valor a uma variável secreta registra de novo as contas cuja senha é ela.
- Contas: o checkbox de cada linha tem nome para leitor de tela.

## 0.0.21

- Ardor 0.0.42 e simple-phone 0.1.34.

## 0.0.20

- Ardor 0.0.41. O gráfico "MOS por dia" do Início mostra os valores no eixo Y.

## 0.0.19

- O nome do app na barra lateral ganhou um ícone de setas: ele abre o menu.
- Docs: saíram as notas sobre o que não foi testado; as tarefas abertas estão nas issues.

## 0.0.18

- A auditoria de dependências ignora o CVE-2026-137940 (`ImageMath` do Pillow): não há Pillow
  corrigido e o Sonare não usa essa função. Ele barrou a release 0.0.17.

## 0.0.17 · com tag, sem release (a auditoria falhou)

- Corrigido: passar o mouse no nome do app na barra lateral destacava só uma parte.
- simple-phone 0.1.33, a versão que os pacotes da 0.0.16 já levavam.
- O AppImage e os pacotes de Windows instalam as versões travadas, as mesmas dos testes.

## 0.0.16

- Perfis: conjuntos separados de contas, contatos, ajustes, histórico e gravações, trocados pelo
  menu do nome do app. As senhas no cofre do sistema ficam separadas por perfil.
- Histórico: um endereço longo é cortado em vez de passar por cima da hora.
- Imagens do README com contas e dados, o escuro primeiro.
- Ardor 0.0.40: a janela e a barra de tarefas mostram o ícone do Sonare; os números seguem o idioma
  da interface; fechar a janela não trava mais quando havia mensagem a caminho da página.

## 0.0.15

- Início: as estatísticas são cartões como os outros (sucesso e qualidade, códigos SIP finais,
  MOS por dia), no mesmo arrastar e soltar; MOS por conta e por destino entram pelo Adicionar. Um
  seletor de período no topo vale para todos.
- Corrigido: arrastar um cartão do Início podia deixá-lo duplicado ou na coluna errada.
- O nome do app na barra lateral abre um menu com os comandos do dia a dia. Sair fica em vermelho.
- Corrigido: um teste que dependia da versão do Python barrou a release 0.0.14.
- simple-phone 0.1.32.

## 0.0.14 · com tag, sem release (um teste falhou no Python 3.14)

- Teclado do telefone: teclas planas, sem borda e maiores; as teclas e o botão redondo crescem sob
  o ponteiro.
- Início e Painel viraram uma página só: as estatísticas ficam abaixo dos cartões do Início.
- Contas: importa arquivos sem id ou sem senha (cria uma variável secreta `${NOME_PASSWORD}` para
  preencher depois); edita várias contas de uma vez.
- Ajustes: Exportar, Importar e Abrir config.toml no fim da lista de seções; página de Variáveis
  nova; "Verificar agora" para versão nova.
- Ferramentas › Calculadoras: banda por codec e troncos para uma carga (Erlang B).
- Atalhos globais (desligados por padrão): atender, desligar e mostrar a janela de qualquer app.
- AppImage para Linux e zip portátil para Windows em cada release.
- Sair não congela mais a janela enquanto o motor SIP para.
- Linhas, abas e itens de menu sublinham sob o ponteiro e afundam ao clicar.
- Corrigido: "Contas prontas" contava só as registradas; MOS por conta e por destino mostravam
  um cartão vazio; Ajustes › Voz pedia para instalar um extra já instalado.

## 0.0.13

A primeira release com arquivos: instalador de Windows (.msi), wheel e sdist.

- Documentação primeiro em inglês, com imagens no README; a de português fica em `docs/pt-BR/`.
- O rótulo da conta direta segue o idioma da interface (aparecia em português com o app em inglês).
- Um arquivo de contas com níveis demais é recusado em qualquer versão do Python.
- O workflow `publish` roda no GitHub: bibliotecas de sistema para a verificação, o arquivo de
  licença e uma dependência só em código-fonte para o instalador.

## 0.0.12 · com tag, sem release (o workflow falhou)

- Aviso de versão nova, desligado por padrão (Ajustes › Geral): mostra no Início e abre a página.
- Instalador de Windows (.msi) e release pelo GitHub a cada tag `vX.Y.Z` (workflow `publish`).
- Painel no menu lateral (taxa de sucesso, MOS, gráficos por período).
- Logs mostra os erros e avisos do PJSIP; um certificado TLS recusado aparece com a causa.
- Ajustes › Rede só oferece os transportes que a simple-phone instalada suporta.
- pt-BR: gênero e número certos ("Todas as chamadas", "Todos os scripts", conta "Desligada").
- simple-phone 0.1.31: motor SIP novo (PJSIP 2.18, desde a 0.1.30); nada muda no uso do Sonare.
- Extra `voz` instala em qualquer Python; no 3.15 vem sem os motores de voz, até o ONNX Runtime
  publicar a wheel.
- Ferramentas › Engine mostra os transportes do build. A documentação dizia que não havia TLS; há.
- simple-phone 0.1.29: fechar e reabrir a mesma conta rápido funciona direto; saiu o contorno do
  Sonare.

## 0.0.11

- Código em inglês: textos da interface, comentários, docstrings, logs e erros técnicos. O
  português passou a ser o catálogo `locale/pt-BR`.
- `t(texto, ctx=...)`: o mesmo inglês com traduções diferentes ("Perdida" num selo, "Perdidas" no
  total; "Chamada" e "Ligar").
- Logs, erros técnicos e nomes de comando da engine sempre em inglês, qualquer que seja o
  idioma da tela (origens: account, call, register, command, ringtone, recording).
- Scripts: passos Notificar (notificação do sistema) e Webhook (POST com JSON, assinado com
  HMAC quando há segredo; a etapa falha se a resposta não for 2xx).
- Início: no Personalizar, os cartões se arrastam entre as colunas, no lugar das setas.
- Escada SIP estreita: a seta mostra só o método (o endereço fica na mensagem), sem texto
  cortado.
- Scripts: o gatilho Registro mostra o nome da conta, não o id.
- Contatos: o cartão Monitorados mostra uma bolinha com o estado, sem repetir o número e sem
  quebrar a linha.
- Histórico em janela estreita: a escada SIP e a mensagem, uma sob a outra, têm altura própria
  e o detalhe rola, em vez de as duas se espremerem na mesma altura.
- simple-phone 0.1.28: mudar os codecs vale da próxima chamada, sem reconectar nem derrubar
  chamadas; PDD e "Encerrada por" vêm do simple-phone (certos também entre duas contas do mesmo
  app) e ficam guardados no histórico; a faixa de RTP de cada conta é a do simple-phone.

## 0.0.10 · ainda sem release

- Ardor 0.0.36: contagem de não lidas em Mensagens na barra lateral, Fechar para a bandeja,
  gravação tocando na própria página, mensagens SIP em texto puro, nome inteiro ao passar o mouse.
- simple-phone 0.1.26: salvar, desligar ou remover uma conta fecha só ela; as chamadas das outras
  contas seguem.

## 0.0.9 · ainda sem release

- Ardor 0.0.32 (`pyardor`): Ctrl+K liga para o que foi digitado, itens de menu com chave, Abrir
  pasta (gravações e dados), avisos embaixo no meio, divisórias que empilham sozinhas, telefone
  fixo com largura salva, Logs pausam ao rolar para cima, painel Aparência traduzido.
- Inglês é o idioma padrão; português segue nos Ajustes.
- Chamadas antigas pela conta direta mostram o rótulo no idioma atual.

## 0.0.8 · ainda sem release

- Contatos e Mensagens: mesmo cabeçalho de lista, busca e filtro Não lidas em Mensagens, contagem
  de não lidas, balões nos dois lados com dia e hora, mensagem não entregue com motivo e Tentar de
  novo, links entre contato, conversa e Histórico.
- Correções: conta de envio errada, não lidas contadas na conversa aberta, conversa apagada que
  ficava aberta, contato com número sem host tratado como desconhecido.
- Janela estreita: o painel aberto enche a altura, sem moldura dupla na conversa.

## 0.0.7 · ainda sem release

- Scripts: passos Falar (TTS) e Ouvir (STT, com "deve conter"), gatilhos Registro e Depois de.
- Ajustes › Voz: voz do Piper, modelo do Whisper e idioma; nada é baixado sozinho.
- Extra opcional `voz` (`simple-phone[stt,tts]`).
- Bandeja no Linux só com AppIndicator.

## 0.0.6 · ainda sem release

- Gravação: player com tocar, pausar, parar e posição.
- Chamada: PDD e "Encerrada por" na faixa, no relatório e no resumo.
- Início: cartões Avisos, Qualidade e Modo.
- Ajustes › Geral: iniciar com o sistema (Linux e Windows), iniciar minimizado, sempre no topo salvo.
- Discador: tom nas teclas ligado de fábrica, tocado na hora pela tela.
- Histórico: filtro de direção com "Ambas", sem cortar.

## 0.0.5 · ainda sem release

- Histórico: notas e etiquetas por chamada (entram na busca), filtro Scripts, período (Hoje, Ontem,
  7 e 30 dias, datas), limpar por idade e Copiar resumo.
- Atalhos de chamada (Ctrl+Enter, Ctrl+E, Ctrl+M, Ctrl+H, Ctrl+T, Ctrl+Shift+R, Ctrl+N, Ctrl+F), lista
  de Atalhos tirada das teclas reais.
- Ctrl+K: Ligar para um número, comandos da chamada ao vivo e seções de Ajustes.
- Menus: Novo contato e script, Importar contatos, Reconectar contas, zoom, tela cheia, sempre no
  topo, menu Chamada completo e Sobre o Sonare.
- Bandeja no Wayland pelo PyGObject (precisa do AppIndicator do sistema).

## 0.0.4 · ainda sem release

- Cabeçalho: sino de Não perturbe em todas as contas (mostra quantas estão), claro/escuro e tema em
  botões separados.
- Chamada: ao ligar ou atender, o Histórico abre na chamada com a escada; Ligar vira Desligar.
- Divisórias arrastáveis em Contatos, Histórico, Mensagens, Logs e entre escada e mensagem SIP; o
  tamanho fica salvo. O telefone fixo na lateral alarga arrastando o canto.
- Histórico: mensagem SIP com realce (linha inicial, cabeçalhos, SDP), avatar e margens alinhados,
  chamada encerrada só com os botões que funcionam.
- Contas: codecs no editor, método de DTMF (RFC 4733, SIP INFO, na banda), toque de chamada
  (padrão, mudo ou WAV), atender depois de N segundos. Salvar uma conta aberta não falha mais.
- Chamada recebida: recusar com 486 ou 480, mídia antecipada (183), tom nas teclas, notificação do
  sistema com Atender e Recusar, ícone na bandeja (Abrir, Não perturbe, Sair).
- Exportar e importar tudo num arquivo só, com `config.toml`, contatos e scripts; valida antes, faz
  cópia de segurança e não leva senhas. Também no menu Arquivo.
- Scripts: modelos só no Novo script. Mensagens, Logs e Ferramentas com o cabeçalho das outras
  páginas. Avisos embaixo, no meio, sem cobrir botões.
- Idioma: o escolhido em Ajustes vence o `SONARE_LANG`; ao trocar, o app oferece fechar.

## 0.0.3 · ainda sem release

- Histórico: escada e mensagem SIP lado a lado (uma embaixo da outra em cartão estreito), mensagem em
  Tabela ou Raw com copiar, linhas de RTP e DTMF, botões da chamada sempre visíveis, gravar à vista e
  relatório RTP que não espreme em janela estreita.
- Telefone: DND, Auto e Gravar abaixo do Ligar, botão de mensagem, modo fixo na lateral e cronômetro
  no cabeçalho.
- Aparência: o botão de tema abre o painel com modo, cor base, destaque, raio, escala e animações.
- Início: Personalizar (ordem, coluna e cartões escondidos), nome do contato nos recentes, estado e
  conta de saída no cartão de contas, Ctrl+1…9 troca a conta de saída.
- Sair no menu Arquivo, na busca e em Ctrl+Q; pergunta antes se houver chamada.
- Ajustes, editor de conta e editor de script: barra de salvar sempre visível.
- Contatos, Contas, Scripts e Logs: telas que não quebram em janela estreita; logs mais densos, com
  copiar e "Ver a chamada"; zoom no editor de script.
- Botões e campos lisos em todo o app.

## 0.0.2 · ainda sem release

- Início: aba Keep alive com estado, latência, histórico de OPTIONS, botão de OPTIONS agora e chave do monitor por conta.

## 0.0.1 · ainda sem release

Primeira versão.

- Contas SIP: Registro, Por IP e Local, várias ao mesmo tempo; chamada direta por IP ou URI; dial plan,
  regras de discagem, headers extras, keep alive, teste por OPTIONS, duplicar, importar e exportar sem
  senhas.
- Chamadas: telefone flutuante, atender, recusar, espera, mudo, DTMF, transferência cega e assistida,
  conferência, gravação, ganho e escolha de dispositivos.
- Histórico em SQLite com a sinalização e as estatísticas RTP de cada chamada: escada SIP, log e
  relatório RTP ao lado da lista.
- Contatos (CSV e vCard) com BLF, mensagens SIP e chamadas por contato; página de Mensagens.
- Scripts de teste com editor de fluxo, modelos, gatilhos, entradas e resumo.
- Logs com causa provável, ferramentas e painel.
- Ajustes por seção: variáveis, áudio, rede e NAT, gravação, webhooks (HMAC-SHA256), aparência;
  configuração exportada em .zip sem senhas.
- Idiomas: português no código e catálogos de tradução por pasta.
- Senhas no cofre do sistema; nada sai do computador sem o usuário pedir.
- Uma só janela por usuário; `sonare sip:...` e `tel:...` preenchem o discador.
