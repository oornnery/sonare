# Registro de trabalho

## 2026-12-21 · 0.0.12: simple-phone 0.1.30, inglês como padrão

Feito:

- Código, logs e erros em inglês; pt-BR virou catálogo (`locale/pt-BR`), com `ctx` para gênero e número.
- simple-phone 0.1.30 (PJSIP 2.18): codecs trocados sem reiniciar, PDD e "encerrada por" vindos da
  engine, transportes de Ajustes filtrados por `capabilities()`.
- Passos Notificar e Webhook; cartões do Início arrastáveis; bandeja e notificação do sistema.
- Repositório privado no GitHub, sem CI; `master` só por PR.

Achados:

- O wheel de Linux do simple-phone tem TLS e SRTP; a documentação dizia que não. Registro por TLS
  conferido com um servidor local: certificado autoassinado é recusado e aparece só como 503.
- SRTP obrigatório sem TLS não disca (`PJSIP_ESESSIONINSECURE`).

Não conferido:

- Áudio real e PBX real com a 0.1.30; ligação completa com TLS e SRTP; Windows e macOS.

Depois, ainda em 2026-12-21:

- A página Painel ganhou link no menu lateral.
- simple-phone 0.1.31: o extra `voz` instala em qualquer Python.
- Logs mostra os erros do PJSIP; o certificado TLS recusado aparece com a causa.
- Testado contra um servidor SIP público (UDP): registro com autenticação, chamada a um IVR com áudio
  recebido, chamada entre duas contas com DTMF, cancelamento e recusa.
- Aviso de versão nova (desligado por padrão) e workflow `publish`: instalador de Windows e release por
  tag. O PR do `dev` entrou no `master` e a tag `v0.0.12` foi criada, mas a release não saiu: o
  workflow falhou na primeira vez e está sendo corrigido num branch de teste.
- Documentação principal em inglês; a de português passou para `docs/pt-BR/`.

## 2026-12-20 e 2026-12-21 · 0.0.2 a 0.0.11

As versões 0.0.2 a 0.0.11 foram passos de trabalho, sem tag nem release: o primeiro commit do
repositório já é a 0.0.11. O detalhe de cada uma está no [CHANGELOG](CHANGELOG.md).

| Versão | O que entrou                                                                                   |
| ------ | ---------------------------------------------------------------------------------------------- |
| 0.0.2  | Aba Keep alive no Início: estado, latência e OPTIONS por conta                                 |
| 0.0.3  | Escada e mensagem SIP lado a lado, telefone fixo na lateral, painel Aparência, Personalizar    |
| 0.0.4  | Divisórias arrastáveis, opções de chamada recebida, bandeja e notificação, exportar tudo       |
| 0.0.5  | Notas, etiquetas e período no Histórico; atalhos de chamada; Ctrl+K liga; menus completos      |
| 0.0.6  | Player de gravação, PDD e "Encerrada por", cartões Avisos, Qualidade e Modo, janela em Ajustes |
| 0.0.7  | Passos Falar e Ouvir, gatilhos Registro e Depois de, Ajustes › Voz, extra `voz`                |
| 0.0.8  | Contatos e Mensagens refeitos: busca, não lidas, tentar de novo, links entre as telas          |
| 0.0.9  | Ardor 0.0.32; inglês como idioma padrão                                                        |
| 0.0.10 | Ardor 0.0.36 (não lidas na barra, fechar para a bandeja); simple-phone 0.1.26                  |
| 0.0.11 | Código, logs e erros em inglês; passos Notificar e Webhook; cartões arrastáveis no Início      |

## 2026-12-20 · telas refeitas, idiomas, chamadas reais

Feito:

- Telas refeitas: Início, Histórico em mestre-detalhe (cartão da chamada, Ladder SIP, Log, Relatório
  RTP), Contatos com BLF e mensagens no contato, Mensagens, Contas com tipos e editor em página, Scripts
  com editor de fluxo, Logs com causa provável, Ajustes por seção. Telefone flutuante, menu e atalhos.
  O modo engenharia e as páginas Telefone e Diagnóstico saíram.
- Uma escala de espaçamento para o app inteiro; seleção com fundo neutro, sem borda lateral colorida.
- Idiomas: `i18n.py`, catálogos em `locale/`, teste que cobra tradução de todo texto marcado. A marcação
  dos textos está em andamento.
- Revisão de segurança e correções: credencial Digest fora do banco, importações endurecidas, tetos de
  histórico e de mensagens, destinos autorizados dos scripts, segredo no socket de instância única.
- Chamadas reais entre três contas locais: atender, DTMF, espera, mudo, gravação, recusa, cancelamento,
  MESSAGE, OPTIONS, transferência cega e conferência.

Achados:

- O simple-phone entrega eventos de chamada sem a chamada depois de uma transferência; a engine quebrava
  no handler. Agora ignora, com teste.
- Transporte, codecs, STUN, endereço público, bind e User-Agent são do endpoint, não da conta.
- O cartão do Ardor usa 1.5rem por padrão; misturado com valores locais dava três escalas na mesma tela.

Não conferido:

- Áudio real, PBX real, NAT, Windows e macOS.
- A página Painel existe (`dashboard`) mas ainda não tem link na interface.

## 2026-12-19 · 0.0.1: fundação e telefonia básica

Feito:

- Projeto criado (uv, ruff, ty, pytest, bandit, pip-audit, rumdl, taskipy), branch `dev`, sem commit ainda.
- Adaptador SIP sobre o simple-phone, estado e telas no Ardor, SQLite, cofre de senhas.
- 32 testes: unidades, a interface sem janela sobre uma engine falsa, e uma chamada real entre duas contas
  locais (atender, espera, desligar, histórico).
- Telas abertas na janela nativa e conferidas por print: Telefone, Contas, Histórico (tema escuro, modo
  engenharia) e Configurações com uma chamada real tocando (as duas pernas, com Atender e Rejeitar).

Não conferido:

- Áudio real (microfone e alto-falante): os testes rodam com mídia silenciosa.
- Registro contra um servidor SIP de verdade.
- Windows e macOS.

Achados:

- O simple-phone publicado (0.1.25) não tem `capabilities()` nem a família de erros `PortInUse`; elas
  existem só no checkout local, ainda sem commit. O adaptador usa a API publicada.
- O `Button` do Ardor não aceita filhos, e `max_width` não existe (só `width`). Só o print mostrou.
- simple-phone é GPL-2.0-or-later: o Sonare segue a mesma licença.

## 2026-12-19 · 0.0.1: o resto da especificação

Feito, em quatro frentes paralelas (um agente por pacote, arquivos separados):

- **Núcleo**: eventos e comandos novos na engine (OPTIONS, MESSAGE, presença, dispositivos, gravação,
  conferência), diário em memória (`journal.py`), sinalização e RTP gravados com a chamada.
- **Diagnóstico** (`diagnostics/`): escada SIP em HTML próprio, detalhe da mensagem, RTP com TX e RX
  separados, logs, exportações sem credenciais.
- **Chamadas e contas**: gravação, transferências, conferência, ganho, dispositivos, opções avançadas
  da conta, OPTIONS, duplicar, importar e exportar.
- **Contatos e mensagens** (`contacts/`), **ferramentas e painel** (`tools/`), **automações**
  (`automation/`).
- **Desktop**: instância única, `sip:` e `tel:` pela linha de comando, CI, release por tag, `.desktop`.
- Documentação da especificação (§20) e quatro ADRs.

Conferido na janela nativa, com uma chamada real entre duas contas locais: escada SIP, detalhe da
mensagem, RTP (233 pacotes, MOS 4.39), logs, configurações, contas, histórico, contatos, mensagens,
painel e ferramentas.

Não conferido:

- Áudio real, registro e autenticação num servidor SIP de verdade, NAT, presença e MWI de um servidor.
- Transferências e conferência com três pontas reais: os testes conferem o comando que sai.
- Windows e macOS. Os workflows do GitHub nunca rodaram.

Achados:

- Numa t-string, `{{` é chave literal: `style={{...}}` saiu como texto. Só o teste de interface pegou.
- O `Tester` do Ardor libera a tarefa do diálogo de arquivo antes de enfileirar a resposta: os testes
  esperam 50 ms.
- `--screenshot` fotografa cedo demais para uma chamada atendida; os prints usaram um atraso no script.
- `nat_type()` exige STUN no endpoint, que é da conta-âncora: o diagnóstico de NAT ficou de fora.

Próximos passos: ver [roadmap.md](roadmap.md).
