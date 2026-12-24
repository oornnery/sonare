# Guia do usuário

## Início

O resumo do dia (chamadas, atendidas, perdidas, falhas, tempo em linha, MOS médio), os scripts fixados,
as chamadas recentes, as contas (a aba Keep alive mostra o estado, a latência e os últimos 30 OPTIONS de cada conta, manda um
OPTIONS na hora e liga o monitor) e os contatos. Clicar numa conta a escolhe para as próximas chamadas.

As estatísticas também são cartões: sucesso e qualidade, códigos SIP finais e MOS por dia, com um seletor de período no topo. **Personalizar** arrasta qualquer cartão e **Adicionar** traz os que ficaram de fora (MOS por conta, MOS por destino). O nome do app na barra lateral abre um menu com os comandos do dia a dia.

## Perfis

Um perfil é um conjunto separado de contas, contatos, ajustes, histórico e gravações: um para o
trabalho, outro para um laboratório de testes. **Perfil** no menu do nome do app lista os que
existem; **Novo perfil** cria um. Trocar de perfil fecha o Sonare e abre de novo no outro, então
desligue antes. O idioma é o mesmo para todos. O perfil padrão é a própria pasta de dados; os
outros ficam em `profiles/<nome>` dentro dela. Não há excluir no app: apague a pasta.

**Personalizar** arrasta cada cartão para outra posição ou coluna, e o esconde ou traz de volta. Três cartões cuidam do
que pede atenção:

- **Avisos**: só problemas de verdade, cada um com o botão que leva ao conserto: a engine parou
  (Reconectar), contas com falha ou sem registro (abre Contas já filtrada), a pasta das gravações sem
  permissão de escrita ou com menos de 1 GiB livre (abre Ajustes › Gravação) e o Não perturbe ligado
  (Desligar). Sem problemas, mostra "Tudo certo".
- **Qualidade**: das chamadas atendidas nas últimas 24 horas ou 7 dias, o MOS médio, o jitter e a perda
  recebidos (lidos do RTP guardado de cada chamada), quantas ficaram abaixo do alerta de MOS de Ajustes ›
  Geral (3,5 se estiver desligado) e o melhor e o pior codec pelo MOS. "—" quando não há medida; o pior
  codec só aparece com dois ou mais codecs.
- **Modo**: Não perturbe e Atender automático da conta de saída, Gravar todas e o Não perturbe em todas
  as contas (o mesmo do sino do cabeçalho). Os dois primeiros ficam desligados na chamada direta, que
  não tem conta.

## Janela estreita

Abaixo de 768 px de largura o menu fica embaixo: **Início**, **Histórico**, **Telefone**, **Contatos** e **Mais**. Em
Mais estão o perfil, Mensagens, Contas, Scripts, Logs, Ferramentas e Ajustes. Telefone abre o discador sobre a
página inteira; toque de novo para fechar. O ícone do Sonare no topo abre o menu do app.

## Telefone

O botão redondo no canto (Ctrl+D) abre o discador: escolha por onde ligar ("Direto" ou uma conta),
digite o número ou a URI e pressione Enter. A aba Contatos liga com um clique. Ctrl+R repete a última
chamada.
Durante a chamada o discador mostra com quem ela é; um clique ali abre a chamada.

Chamada recebida aparece em qualquer tela com **Atender** e **Recusar**; a seta ao lado de Recusar
escolhe o código: Ocupado (486) ou Indisponível (480). Enquanto a chamada toca, o toque da conta
(Contas > editar > Recursos) repete até você atender, recusar ou quem ligou desistir. Não toca com
Não perturbe, com atendimento automático na hora nem com o toque da conta em Silencioso. Com "Tom nas
teclas" ligado (o padrão; desliga em Ajustes > Áudio), cada tecla do discador toca o seu tom DTMF na hora; com "Mídia antecipada
(183)", quem liga já ouve o seu áudio antes de você atender.

## Histórico

À esquerda, a lista com busca por número, Call-ID, conta, nota ou etiqueta e as abas Todas,
Perdidas, Falhas e Scripts (as chamadas que um script discou, com o selo "script" na linha). **Filtros**
guarda conta, período e direção, e diz quantos estão ligados. O período tem Tudo (o padrão), Hoje, Ontem,
7 dias e 30 dias, que contam o dia de hoje, e "Datas…", com início e fim. As chamadas em andamento ficam
no topo. O ícone de baixar salva as chamadas da lista em CSV.

À direita, a chamada escolhida: cronômetro, codec, MOS, jitter, RTT, perda, PDD e "Encerrada por", os
controles (Mudo, Espera, Teclado, Transferir, Tocar áudio, Desligar e o "…") e as abas Ladder SIP, Log, SDP,
Relatório RTP, Notas e Texto. Durante a chamada, duas barras mostram o nível do microfone e do outro lado, e **Volume** muda os
dois. Chamada encerrada tem "Ligar de novo" e, se houver, a gravação. O "…" dela exporta a ladder, as
mensagens SIP, um `.pcap` e o relatório, tudo sem credenciais. O `.pcap` abre no Wireshark e traz só as
mensagens SIP que o Sonare viu, não o áudio. Para ter o áudio também, ligue "Guardar os pacotes de áudio de cada
chamada" em Ajustes > Gravação antes da chamada. O "…" das 5 últimas chamadas encerradas passa a ter **Exportar como
PCAP (com áudio)**. Quem abre esse arquivo ouve a chamada, mesmo uma com SRTP. Os pacotes ficam na memória até o
Sonare fechar. A ladder também marca cada dígito DTMF de uma chamada desta
sessão, com o método e a duração. O relatório e o `.zip` listam os dígitos, então uma senha digitada na chamada
vai junto. Para trocar cada dígito por "x" nos dois, ligue "Esconder os dígitos digitados na chamada" em Ajustes >
Gravação.

- **Tocar áudio**: escolha um WAV e o outro lado o ouve. **Parar áudio** encerra.
- **Texto**: o texto em tempo real (RTT) da chamada. Ligue **Texto em tempo real (RTT)** na conta; o outro lado
  também precisa dele. O que ele digita aparece letra por letra. O seu sai quando você pressiona Enter. O texto
  fica guardado só até o Sonare fechar.
- **PDD** (post-dial delay): o tempo do INVITE enviado ao primeiro 180 ou 183, só nas chamadas feitas.
  "—" se a chamada não tocou do outro lado ou foi recebida.
- **Encerrada por**: quem mandou o BYE ou o CANCEL ("Você" ou "Outro lado") ou, numa chamada recusada,
  de que lado veio o código de erro, como "Outro lado (486)". Os dois saem do rastro SIP guardado;
  "—" quando o rastro não diz.
- **Gravação**: um player abaixo dos números, com uma faixa para Você e outra para o Outro lado. Clique
  numa faixa para ir àquele ponto e no ícone de som para silenciar aquele lado. Gravações de antes da
  0.0.27 têm uma faixa só. Só abre arquivos da pasta de gravações (a padrão e a
  escolhida em Ajustes › Gravação; depois de trocar a pasta, reabra o Sonare para tocar as novas). No modo
  `--web` o servidor não atende `Range`: ir a outro ponto de uma gravação muito longa pode não funcionar.
- **Notas**: um texto de até 4000 caracteres e até 20 etiquetas de até 32 caracteres, separadas por
  vírgula. **Salvar** guarda com a chamada; as etiquetas aparecem na linha da lista e a busca as
  encontra, e as notas também.
- **Copiar resumo** (no "…"): quem, conta, direção, início, duração, resultado, codec, MOS, jitter,
  perda e Call-ID, em texto simples. O que não foi medido não entra.
- **Limpar o histórico** (a lixeira da lista): escolha apagar as chamadas mais antigas que 7, 30 ou 90
  dias, ou tudo. Saem do computador a sinalização, o RTP, as notas e a gravação de cada uma. Não há
  cópia de segurança nem como desfazer.

## Contatos e mensagens

Contatos com vários números rotulados, favoritos, conta preferida e notas; importação de vCard e de CSV
(Google, Outlook e o do Sonare). "Monitorar" mostra o estado do ramal (BLF) quando o servidor informa.
Dentro do contato: Detalhes (números, última chamada, última mensagem, notas), Mensagens e Chamadas. O
botão Mensagem abre a conversa; "Abrir em Mensagens" leva à página Mensagens e "Ver no Histórico" filtra o
Histórico pelo número do contato. As abas mostram quantas mensagens não foram lidas.

A página Mensagens lista todas as conversas, com busca (nome, número ou texto), filtro "Não lidas",
a hora da última mensagem e a contagem de não lidas, que também aparece como selo no item Mensagens da
barra lateral ("99+" a partir de 100; um ponto na barra recolhida). O texto das mensagens é puro: `*`, `#` e
crases aparecem como vieram, sem Markdown. São SIP MESSAGE, fora de chamada: cada mensagem mostra
a hora, se foi entregue, e as de cada dia ficam sob um rótulo (Hoje, Ontem, a data). Enter envia e
Shift+Enter quebra a linha. A que não foi entregue mostra o motivo e "Tentar de novo". Na conversa, "Ver
contato" leva ao contato; fora da agenda, "Salvar contato" cria um. Em janela estreita aparece a lista
ou a conversa, com a seta para voltar.

"digitando…" aparece enquanto o outro lado escreve, se o telefone dele avisar. O Sonare avisa quando você escreve;
desligue isso em Ajustes › Geral.

## Contas

Veja [fluxos de uso](../user-flows.md). Exportar contas gera um JSON sem senhas; a exportação geral de Ajustes é outra.

Uma conta nova só pede servidor, usuário e senha. O resto fica em **Avançado**, que diz quantas opções
diferem do padrão. Em Avançado:

- **Codecs**: a mesma lista de Ajustes > Áudio. Arraste para mudar a ordem; vale na hora e para todas as
  contas, porque o simple-phone só aceita codecs no endpoint inteiro (mexer reconecta). Sem nenhum
  escolhido, valem PCMA e PCMU.
- **DTMF**: como os dígitos saem na chamada: RFC 4733 (o mais aceito), SIP INFO ou in-band (tons no
  próprio áudio).
- **Toque**: o do app (gerado pelo Sonare), Silencioso ou um arquivo WAV seu. Se o arquivo sumir, vale o
  toque do app.
- **Atender depois de (s)**, de 0 a 30: com "Atender automaticamente" ligado, a chamada toca esse tempo
  e então é atendida; se quem ligou desistir antes, nada é atendido. 0 atende na hora.

Ao importar contas, um DTMF desconhecido volta para RFC 4733 e um WAV que não existe volta para o toque
do app.

A importação aceita contas sem id ou sem senha. Cada uma ganha um id novo. A senha de uma conta Register vira uma
variável: o `${NOME}` do arquivo, ou uma com o nome da conta (`Alfa Support` vira `${ALFA_SUPPORT_PASSWORD}`). Uma
variável que não existe é criada secreta e vazia: preencha em Ajustes > Variáveis. A mensagem da importação diz quantas
contas ainda aguardam. A senha digitada no editor também pode ser um `${NOME}`. Quando a conta abre, uma senha guardada
que é exatamente um `${NOME}` é trocada por essa variável.

Para editar várias contas, marque-as na lista (ou **Selecionar todas** para o que o filtro mostra) e use **Editar
selecionadas**. Servidor, domínio, porta, senha e ligada/desligada valem para todas; um campo vazio mantém o valor de
cada conta. As contas reconectam como depois de uma edição.

## Scripts

Fluxos de teste montados com passos (ligar, esperar, DTMF, verificar qualidade, repetir...). Rodam à mão,
por intervalo, por cron, quando chega uma chamada, quando uma conta registra ou depois de outro script, e
só discam para destinos autorizados. No editor, arraste o cartão de um passo sobre outro para mudar a
ordem; o gatilho fica sempre em primeiro.

### Gatilhos

| Modo      | Quando roda                                                                                         |
| --------- | --------------------------------------------------------------------------------------------------- |
| Registro  | Uma vez cada vez que a conta escolhida (ou qualquer uma) registra; renovar o registro não conta     |
| Depois de | Depois que o script nomeado termina (e passou, a menos que você desligue), esperando N segundos     |

Em **Depois de**, o campo do script vazio faz o script rodar depois que o Sonare abre. Quem estiver
esperando a vez fica na fila: só uma execução roda por vez. Uma cadeia de **Depois de** para depois de
5 scripts seguidos, para um laço (A depois de B, B depois de A) não rodar para sempre.

### Comparar execuções

Abra uma execução e a aba **Comparar** dela, depois escolha outra execução do mesmo script. A tabela mostra resultado,
duração, chamadas, qualidade e cada passo lado a lado, com destaque para as linhas que diferem.

### Falar e Ouvir

Passos do grupo Áudio, para a chamada aberta:

- **Falar** diz o texto (aceita `${variável}`) com a voz do Piper escolhida em Ajustes › Voz.
- **Ouvir** espera até 60 s pela próxima fala do outro lado, transcreve com o Whisper e guarda o texto
  na variável (padrão `fala`). Em **Deve conter** (sem maiúsculas nem acentos) o passo falha se a frase
  não vier, ou vai para o rótulo de **Se não conter, ir para**. O texto ouvido aparece só no log da
  execução, neste computador.

Os dois pedem o extra `voz` (`uv sync --extra voz`) e um modelo que **você** baixou: o Sonare nunca baixa
nada. Sem o extra os passos aparecem no editor com o aviso "Instale o Sonare com o extra voz" e a
execução falha nesse passo, com a mesma mensagem. No Python 3.15 os motores ainda não têm versão, então o extra
não instala nenhum: o aviso diz isso ("use o Python 3.14").

## Logs e Ferramentas

- **Logs**: Tudo, Erros, SIP, RTP e DTMF; busca, filtro por conta, pausar, copiar e limpar. A linha
  escolhida mostra a mensagem SIP inteira e a causa provável do erro.
- **Ferramentas**: OPTIONS, inspetores de URI, SDP e mensagem, códigos SIP, DNS, plano de discagem.
- **Rede** (uma aba de Ferramentas): DNS e TCP; **Testar TLS** mostra o certificado ou por que foi recusado;
  **Testar NAT** pergunta a um servidor STUN que você digita como ele vê esta máquina.
- **Trace** (uma aba de Ferramentas): cole mensagens SIP do sngrep, do ngrep ou de um log do Asterisk, ou abra
  um `.pcap` ou `.pcapng` (SIP sobre UDP ou TCP, não TLS), e veja a ladder e o que chama atenção. Nada sai
  desta máquina.
- **Comparar** (uma aba de uma chamada encerrada no Histórico): escolha outra chamada e veja as duas ladders
  lado a lado, com uma tabela do que difere: a resposta, as mensagens, tempos, codecs, endereço de mídia e
  cabeçalhos.
- **Calculadoras** (uma aba de Ferramentas): banda por codec e uma tabela de todos os codecs, troncos para uma
  carga (Erlang B), MOS para um atraso, jitter e perda, timers de retransmissão SIP, a resposta digest de um
  401 ou 407 e sub-redes. Escolha uma à esquerda, preencha e aperte **Calcular** ou Enter.
- **Achados**: a aba Log de uma chamada lista o que chama atenção nela: retransmissões, endereço privado no
  SDP enviado a um destino público, SIP reescrito no caminho (o SIP ALG de um roteador), autenticação repetida,
  a recusa e demora para começar a chamar.
- **SDP** (uma aba de uma chamada no Histórico): cada oferta ao lado da resposta, com destaque para o que mudou.
- **Exportar tudo em um .zip** (o "…" de uma chamada encerrada): resumo, ladder, mensagens SIP, `.pcap`,
  relatório e as linhas de log em torno da chamada. Credenciais, notas e etiquetas ficam de fora; números e
  endereços vão junto. O log só existe para chamadas desta sessão.
- Uma chamada encerrada também exporta como **cenário SIPp**, um ponto de partida para repeti-la fora do Sonare.

## Ajustes

| Seção      | O que guarda                                                                                                                                                           |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Variáveis  | `${nome}` para números, headers, webhooks e scripts; ambientes; segredos no cofre                                                                                      |
| Áudio      | Dispositivos, ganhos, tom de teste, cancelador de eco, perda de pacotes simulada, codecs, tom nas teclas, mídia antecipada                                             |
| Rede e NAT | Portas SIP e RTP, interface, transporte, User-Agent, STUN, endereço público                                                                                            |
| Gravação   | Quando gravar, pasta, nome do arquivo, retenção (automática desligada por padrão), captura de pacotes                                                                  |
| Voz        | Arquivo `.onnx` da voz do Piper (Falar), modelo Whisper e idioma da fala (Ouvir)                                                                                       |
| Webhooks   | POST JSON assinado com HMAC-SHA256 para as URLs cadastradas                                                                                                            |
| Geral      | Idioma, janela (iniciar com o sistema, minimizado, fechar para a bandeja, sempre no topo), versão nova, atalhos globais, keep alive, alerta de MOS, aviso de digitação |
| Aparência  | Tema, cor base, destaque, raio, escala                                                                                                                                 |

### Simular perda de pacotes (Ajustes › Áudio)

Dois controles descartam parte do áudio **recebido** e **enviado**, em todas as chamadas, para ouvir como soa uma rede
ruim. Salvar reconecta as contas. Enquanto um deles passar de 0, um ícone de aviso fica no cabeçalho.

### Variáveis (Ajustes › Variáveis)

O cartão **Ambiente** escolhe o ambiente em uso, ou cria um com **Novo ambiente**. A tabela lista cada variável com o
nome, o valor naquele ambiente e o tipo. Digite o valor direto na tabela e ele é guardado. Em um ambiente que não é o
Padrão, valor vazio mostra o do Padrão em cinza, e é ele que vale. Um segredo nunca mostra o valor: o campo diz "no cofre" ou
"não definido", e **Definir** abre o editor para digitá-lo. Os botões da linha copiam a referência `${nome}`, editam
(renomear, mudar o valor) e excluem (pergunta antes). Uma variável usada por uma conta ou um script diz onde, e é
marcada quando não tem valor no ambiente em uso. A busca e as abas de tipo filtram a lista.

### Janela (Ajustes › Geral)

Valem na hora, sem Salvar, e ficam guardadas neste computador.

- **Iniciar com o sistema**: no Linux grava `~/.config/autostart/sonare.desktop` (ou o `XDG_CONFIG_HOME`)
  e desligar apaga o arquivo; no Windows usa a chave Run do usuário. No macOS ainda não funciona e a
  chave fica desligada.
- **Procurar versão nova**: desligada por padrão. Ligada, o Sonare pergunta ao GitHub qual é a última
  versão cada vez que abre; se houver uma mais nova, aparece um aviso no Início com o botão Baixar, que
  abre a página da versão no navegador. Nada é instalado sozinho. **Verificar agora**, ao lado da chave, pergunta uma
  vez, mesmo com a chave desligada, e diz no lugar se você está em dia, se há versão nova ou se não foi possível
  verificar. Ajuda > Verificar atualizações faz o mesmo.
- **Iniciar minimizado**: ao abrir, a janela é minimizada uma vez.
- **Fechar para a bandeja**: fechar a janela só a esconde e o Sonare segue ativo (chamadas, registro). Só
  liga se o ícone da bandeja está ativo; senão a chave fica desligada e diz por quê. "Abrir o Sonare" na
  bandeja, o clique na notificação e Atender trazem a janela de volta; "Sair" da bandeja encerra de verdade.
- **Sempre no topo**: o mesmo item do menu Exibir; agora fica guardado e é reaplicado ao abrir.

Sem "Fechar para a bandeja" ligado, fechar a janela encerra o Sonare. A janela fecha na hora; a engine SIP para depois.

- **Atalhos globais**: desligados por padrão. Ctrl+Alt+A atende, Ctrl+Alt+H desliga e Ctrl+Alt+S mostra a janela, de
  qualquer app. Não funcionam no Wayland. No Windows, AltGr conta como Ctrl+Alt: com eles ligados, AltGr+A, H e S não
  digitam caractere.

### Exportar e importar a configuração

**Exportar...** e **Importar...** ficam no fim da lista de seções de Ajustes. **config.toml** é uma seção própria.

**Exportar...** grava um só `.zip` com tudo o que é configuração:

| Arquivo             | Conteúdo                                                                                          |
| ------------------- | ------------------------------------------------------------------------------------------------- |
| `manifest.toml`     | Formato, versão do formato, versão do Sonare, data                                                |
| `config.toml`       | Preferências, aparência, idioma, telefone fixo, disposição do Início, contas, variáveis, webhooks |
| `contacts.toml`     | Contatos                                                                                          |
| `scripts/<id>.json` | Um script por arquivo, o mesmo JSON de Scripts > Exportar                                         |

Os arquivos são TOML e dá para abri-los e editá-los à mão. As senhas das contas e os valores das variáveis do tipo
segredo ficam no cofre desta máquina, e o aviso diz quantos ficaram de fora. Para levá-los, ligue **Levar as senhas
junto** na exportação e digite uma frase secreta de pelo menos 12 caracteres: eles vão cifrados no `secrets.enc`. Quem
perde a frase digita as senhas de novo. A pasta de gravação não vai, porque é um caminho desta máquina. Histórico,
mensagens, gravações e destinos autorizados dos scripts não fazem parte da configuração.

**Importar...** lê o `.zip`, valida tudo e mostra o resumo antes de gravar. Você confirma:

- **Junta, não substitui**: o que tem o mesmo id (conta, webhook, script, variável) ou o mesmo número
  (contato) é atualizado; o que é novo entra; nada é apagado.
- O que é novo entra **desligado** (conta, webhook, script). Conta, webhook ou script que já existia e
  mudou de servidor, de URL ou de passos fica desligado também: ligue de novo o que reconhecer. As
  chaves de ligar e o atendimento automático de quem já existia continuam como estão aqui.
- Contato importado não assina presença nem BLF.
- Antes de gravar, o Sonare guarda uma cópia da configuração atual em `backups/` (na pasta de dados),
  no mesmo formato, e ensaia a gravação numa cópia do banco. Um arquivo corrompido, grande demais, com
  caminho suspeito, de formato mais novo ou com preferência inválida é recusado sem mudar nada. Item
  inválido (uma conta com campo errado, por exemplo) fica de fora e aparece listado no resumo.
- Um arquivo com senhas cifradas pede a frase secreta. Vazia, importa o resto sem elas. As senhas que já existem nesta
  máquina ficam como estão. Se um arquivo do `.zip` foi editado depois da exportação, as senhas não abrem.
- O `.zip` de JSON das versões 0.0.x ainda é aceito.

O idioma importado vale na próxima abertura.

### Editar o config.toml

Ajustes › **config.toml** (ou **Editar config.toml** no menu sob o nome do app) mostra o mesmo `config.toml` de uma
exportação, sem senhas e sem valores de segredos. Edite ali e use **Salvar** ou Ctrl+S. A linha com erro fica marcada, e
o Salvar espera ela ser corrigida. Enquanto você digita, o editor sugere tabelas, opções e valores; Ctrl+Espaço pede as
sugestões.

Salvar funciona como uma importação: as mesmas verificações, a mesma pergunta e a mesma cópia. O que você editou entra
por mescla. Apagar uma linha não apaga nada, e ligar ou desligar uma conta é em Contas. Se uma opção mudou em outra
página enquanto isso, **Descartar** carrega o texto de novo.

**Abrir em outro app** grava o arquivo na pasta de dados e o abre no seu editor. **Recarregar config.toml** então o lê
de volta.

## Atalhos

Ctrl+/ (ou Ajuda > Atalhos) mostra esta lista. As teclas de chamada agem sobre a chamada ativa: a
atendida, senão a que está tocando, senão a mais recente. Sem chamada, não fazem nada.

| Atalho                   | Ação                                              |
| ------------------------ | ------------------------------------------------- |
| Ctrl+K                   | Buscar ou ligar (a paleta de comandos)            |
| Ctrl+B                   | Recolher a barra lateral                          |
| Ctrl+/                   | Mostrar os atalhos                                |
| Ctrl+F                   | Buscar na página (vai para o campo de busca dela) |
| Ctrl+N                   | Novo contato                                      |
| Ctrl+= · Ctrl+- · Ctrl+0 | Aumentar, diminuir e voltar o zoom ao normal      |
| F11                      | Tela cheia (só na janela do app)                  |
| Esc                      | Fechar a janela ou a busca                        |
| Ctrl+Q                   | Sair                                              |
| Ctrl+D                   | Abrir o telefone                                  |
| Ctrl+R, Ctrl+Shift+R     | Repetir a última chamada                          |
| Ctrl+1…9                 | Escolher a conta de saída                         |
| Enter                    | Ligar para o número digitado                      |
| Ctrl+Enter               | Atender a chamada que toca                        |
| Ctrl+E                   | Desligar                                          |
| Ctrl+M                   | Mudo                                              |
| Ctrl+H                   | Espera                                            |
| Ctrl+T                   | Transferir (pergunta o destino)                   |

O zoom anda pelas escalas do painel Aparência (90%, 100%, 110% e 125%) e fica salvo.

## Paleta de comandos

Ctrl+K (ou o botão de busca do cabeçalho) abre a paleta; digite para filtrar e Enter executa.

- **Ir para**: cada página e cada seção de Ajustes (Ajustes › Áudio, Rede e NAT, Gravação...).
- **Telefone**: Ligar para um número..., Abrir o telefone e Rediscar. Enquanto há uma chamada,
  também Atender (se estiver tocando), Desligar, Mudo, Espera, Teclado e Transferir.
- **Ações**: Nova conta, Novo contato, Novo script, importar e exportar, Reconectar contas,
  Atalhos, Sobre o Sonare e Sair.

O texto digitado na paleta que não casa com nenhum comando vira a linha "Ligar para <texto>", o mesmo caminho do
discador. Também dá para escolher **Ligar para um número...**: um diálogo pede o número, o ramal ou a URI SIP.

## Menus

- **Arquivo**: Nova conta, Novo contato, Novo script, Importar contatos, importar e exportar contas
  ou tudo, **Reconectar contas** (reinicia a engine com as mesmas preferências; as contas reabrem e
  registram de novo; com chamada em curso, pergunta antes porque as chamadas caem), Ajustes e Sair.
- **Exibir**: as páginas, barra lateral, tema, Aumentar o zoom, Diminuir o zoom, Zoom normal, Tela
  cheia e Sempre no topo (só na janela do app; fica guardado).
- **Chamada**: Abrir o telefone, Repetir a última, Ver as chamadas, Atender, Desligar, Mudo, Espera,
  Teclado (abre o discador nas teclas) e Transferir, que ficam desligados sem chamada, e os modos
  Não perturbe, Atender automático e Gravar (os dois primeiros valem para a conta de saída).
- **Ajuda**: Atalhos, **Verificar atualizações** (abre Ajustes > Geral e pergunta uma vez) e **Sobre o Sonare**, com as versões do Sonare e do simple-phone, a do Python,
  o sistema e a pasta de dados.
