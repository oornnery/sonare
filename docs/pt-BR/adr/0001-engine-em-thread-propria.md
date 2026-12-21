# ADR 0001: a engine SIP roda numa thread própria e fala por eventos

## Contexto

O Ardor processa um evento de interface por vez, numa thread dele. O simple-phone é assíncrono e
dono do endpoint PJSIP. A interface não pode travar esperando a rede, e a engine não pode conhecer
a interface.

## Decisão

- `SipEngine` tem a sua thread (`sonare-sip`) com um loop asyncio.
- Os comandos da interface são enfileirados nesse loop e voltam na hora. Uma falha vira o evento
  `CommandFailed`.
- A engine publica eventos de domínio imutáveis numa `queue.SimpleQueue`.
- Um temporizador do Ardor (`every(0.1, Sonare.pump)`) esvazia a fila e aplica os eventos ao
  estado, em lote.

## Consequências

- Nenhuma chamada SIP acontece durante a renderização.
- Nenhum evento se perde: a fila não tem limite e só o `pump` a consome.
- Há até 100 ms entre o evento e a tela. Aceitável para telefonia.
- Um `background()` sem fim foi descartado: ele impede o `Tester.settle()` de terminar.
