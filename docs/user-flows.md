# Fluxos de uso

## Primeira chamada, sem conta

1. Abrir o Sonare. A engine sobe sozinha; o selo no topo diz "Engine ativa".
2. Abrir o telefone (botão redondo no canto, ou Ctrl+D), digitar `1002@10.0.0.5` e ligar.
   "Direto (IP ou URI)" já vem escolhido.
3. A chamada aparece no Histórico, no topo da lista, e o cronômetro fica ao lado do botão do telefone.

## Configurar uma conta

1. Contas → Nova conta. Escolha o tipo: Registro (ramal de um PABX), Por IP (tronco sem registro) ou
   Local (testes na própria máquina).
2. O editor é uma página com cartões: Geral, Servidor, Autenticação, Mídia, Recursos, Discagem e Avançado.
3. A conta registra ao salvar. A linha mostra o estado e o motivo quando falha.
4. Testar manda REGISTER de novo e um OPTIONS: diz se o servidor responde, o que não é o mesmo que estar
   registrada.

Transporte, codecs, STUN e endereço público valem para todas as contas: ficam em Ajustes.

## Durante a chamada

- No cartão da chamada, em Histórico: Mudo, Espera, Teclado (DTMF), Transferir e Desligar.
- No "…": gravar e, com duas chamadas atendidas, transferência assistida e conferência.
- A chamada que toca tem Atender e Recusar no topo de qualquer tela.

## Investigar uma chamada que deu errado

1. Histórico → escolher a chamada. Os filtros Perdidas e Falhas encurtam a lista.
2. Ladder SIP mostra a troca de mensagens; clicar numa abre o texto bruto, os cabeçalhos, o SDP e a
   diferença para a anterior do mesmo tipo. Log lista as mesmas mensagens em texto; Relatório RTP mostra
   a mídia.
3. Em Logs, a linha de erro traz a causa provável e "Ver a chamada".
4. No "…" da chamada: exportar a escada, as mensagens ou o relatório. Nenhum leva credenciais.

## Rodar um script de teste

1. Scripts → escolher um modelo ou começar em branco.
2. Autorizar os destinos que o script pode discar.
3. Executar: as entradas são perguntadas, e o resumo mostra o resultado por número.

## Receber um `sip:` ou `tel:` do sistema

`sonare sip:1002@pbx` abre o Sonare com o destino no discador. Se já houver uma janela aberta, o
destino vai para ela. O Sonare nunca disca sozinho por causa disso.
