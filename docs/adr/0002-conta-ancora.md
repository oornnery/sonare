# ADR 0002: uma conta-âncora local é dona do endpoint

## Contexto

No simple-phone, o primeiro `AsyncPhone` aberto é o dono do endpoint PJSIP. Se ele fosse uma conta
do usuário, apagar ou desligar essa conta derrubaria as outras. E uma chamada direta por IP ou URI
precisa de alguma conta.

## Decisão

A engine abre primeiro uma conta local sem registro (`direct`). Ela é dona do endpoint e serve as
chamadas diretas. As contas do usuário são abertas depois, com `auto_register=False`, e então
registradas: uma conta cujo registro falha continua aberta e pode tentar de novo.

## Consequências

- Contas entram e saem sem afetar as demais.
- O Sonare liga sem nenhuma conta configurada.
- A porta SIP local (5070) é da âncora; se estiver ocupada, a engine pede uma porta livre.
