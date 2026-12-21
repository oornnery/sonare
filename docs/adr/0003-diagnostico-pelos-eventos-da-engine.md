# ADR 0003: o diagnóstico vem dos eventos da engine, não de captura de rede

## Contexto

A especificação pede escada SIP, RTP e PCAP. Capturar pacotes exige privilégio e uma dependência
nativa por plataforma. O simple-phone já entrega cada mensagem SIP e uma amostra RTP por segundo.

## Decisão

A escada e os gráficos RTP usam só esses eventos. Eles ficam num diário em memória, com teto, e
são gravados no SQLite junto com a chamada quando ela termina. Não há PCAP, e o relatório
exportado diz isso.

## Consequências

- Funciona sem privilégio, em qualquer plataforma.
- Só aparece o que a engine viu: nada de pacotes de outros programas, nem do que o sistema
  descartou antes.
- Retransmissão é deduzida (mesma direção, linha, CSeq e branch).
- Perda e jitter de envio são os que o outro lado informa por RTCP; sem RTCP, aparecem como "—".
