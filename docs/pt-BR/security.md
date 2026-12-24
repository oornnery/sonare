# Segurança e privacidade

## Credenciais

- A senha de uma conta vai para o cofre do sistema (keyring). Ela nunca entra no SQLite.
- "Guardar a senha" desligado, ou cofre indisponível: a senha vale só até fechar o Sonare. Desligar a
  opção numa conta que já tinha senha guardada tira a senha do cofre e a deixa só na sessão.
- Duplicar uma conta e exportar contas em JSON nunca levam senha.
- O `.zip` de configuração deixa de fora as senhas, os valores de segredo e a pasta de gravação, a não ser com "Levar as
  senhas junto" ligado na exportação. Nesse caso elas vão no `secrets.enc`, cifradas (Fernet: AES-128-CBC com
  HMAC-SHA256) com uma chave feita de uma frase secreta de pelo menos 12 caracteres (scrypt, 128 MB). Nada recupera uma
  frase perdida.
- O `secrets.enc` só abre com os outros arquivos do `.zip` exatamente como foram exportados: ninguém troca um servidor
  para receber a senha. A importação só preenche as senhas que faltam nesta máquina.
- Uma senha escrita como `${NOME}` é uma referência, não um segredo. O segredo fica no cofre, como valor da
  variável. Uma senha guardada que é exatamente um `${NOME}` é trocada por esse valor quando a conta abre. A
  importação usa isso nas senhas que viram `${ROTULO_PASSWORD}`.
- As mensagens SIP perdem os segredos na engine, antes de chegar ao diário da sessão e ao SQLite.

## O que sai em arquivo

Mensagens SIP, relatório da chamada e logs passam por `simple_phone.redact`. Ele escreve `<removed>` no lugar
da resposta ao desafio de autenticação (`response` e `cnonce` do Digest, Basic, Bearer), da senha em uma URI
(`sip:user:senha@host`), das chaves SRTP e da senha do ICE. O mesmo vale para o que se copia e para as linhas
de Logs na tela.

Um relatório ainda contém nomes de usuário, números, endereços IP e Call-IDs, e os dígitos DTMF se "Esconder os
dígitos digitados na chamada" estiver desligado (Ajustes > Gravação). Olhe antes de compartilhar.

## Rede

- Nenhuma telemetria. Nenhum serviço externo obrigatório.
- A busca de versão nova ("Procurar versão nova", desligada por padrão, e "Verificar agora", ambas em Ajustes ›
  Geral) é o único uso de rede além do SIP: um GET à API pública do GitHub, sem dado do usuário. Da resposta só
  se usa o número da versão; o link do aviso é montado pelo Sonare.
- Fora isso, o Sonare só fala com os servidores SIP das contas, com os destinos discados, com o que o usuário
  pede nas ferramentas (DNS, OPTIONS, teste de porta) e com os webhooks que ele cadastrou.
- Webhooks: só `http` e `https`, só para URLs cadastradas, corpo assinado com HMAC-SHA256. O segredo é
  sempre uma variável guardada no cofre, nunca texto no banco. Entram desligados quando importados.
- As portas SIP escutam em todas as interfaces por padrão; Ajustes › Rede e NAT › Interface restringe.
- Gravação automática começa desligada. As gravações ficam só no computador.
- O padrão é UDP, sem criptografia na sinalização nem na mídia. TLS se escolhe em Ajustes › Rede e
  NAT e vale para todas as contas; o certificado do servidor é conferido com os do sistema, e um
  autoassinado é recusado. SRTP se liga por conta; o obrigatório exige TLS.

## Entrada de fora

- Arquivo importado (contas, contatos, scripts, configuração) tem limite de tamanho e é validado campo a
  campo; JSON aninhado demais é recusado. Conta importada entra desligada, sem atendimento automático,
  e a mensagem avisa quando ela traz proxy.
- A importação geral (Ajustes) lê o `.zip` sem extrair nada para o disco e recusa caminho absoluto,
  `..`, barra invertida, nome repetido, arquivo acima de 4 MB (medido ao descomprimir, não pelo
  cabeçalho), mais de 16 MB no total, formato de versão desconhecida e TOML inválido. Contas,
  contatos, scripts e preferências passam pelos mesmos validadores das telas. Nada que chega ganha
  poder: o novo entra desligado, e conta, webhook e script que já existiam e mudaram de destino são
  desligados, para uma senha ou um evento não ir a outro lugar sem o usuário ver. Antes de gravar
  há uma cópia da configuração atual e um ensaio numa cópia do banco.
- O que chega da rede tem teto: 5000 chamadas no histórico (as mais antigas saem, com a gravação), 500
  mensagens por interlocutor e 20 000 no total. Avisos de chamada e de mensagem são limitados por tempo.
- `sonare sip:...` e o socket de instância única (só em 127.0.0.1) preenchem o discador e nunca discam.
  O socket exige um segredo guardado num arquivo com permissão 0600 na pasta de dados.
- Apagar do histórico pede confirmação e remove a gravação, só se ela estiver na pasta de gravações.
- SQL sempre literal e parametrizado.

## Scripts

- Só discam para destinos autorizados pelo usuário. Usuário e host são comparados em separado, `*` não
  cruza o `@`, e destino com `;`, `?` ou mais de um `@` é recusado.
- Uma execução por vez, com teto de chamadas e de duração.
- Valores com `${variável}` são validados de novo depois de resolvidos.
- Falar e Ouvir rodam só com a voz e o modelo que o usuário escolheu em Ajustes: o Piper recebe o caminho
  do `.onnx` (nunca um nome, que ele baixaria) e o Whisper abre com `local_files_only`. O áudio e o texto
  ouvido ficam no computador, e o texto só aparece no log da execução.
- Arquivo de áudio só entra pelo seletor de arquivo; script importado perde os caminhos e nunca entra
  ativo nem fixado.

## Política de assinatura de código

- Os arquivos de Windows ainda não são assinados. Eles saem do workflow `publish`, gerados a partir da tag.
- Quem altera, revisa e aprova: [oornnery](https://github.com/oornnery).
- O Sonare não manda nenhuma informação a outros sistemas sem o usuário pedir. Veja [Rede](#rede).

## Relatar um problema

Abra uma issue sem detalhes exploráveis e peça um canal privado.
