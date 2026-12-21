# Testes

```bash
uv run task check
```

602 testes em 0.0.13.

## Camadas

| Camada      | Onde                          | O que prova                                                        |
| ----------- | ----------------------------- | ------------------------------------------------------------------ |
| Unidade     | `tests/test_units.py` e afins | Funções puras: plano de discagem, parsers, métricas, exportações   |
| Interface   | fixture `desk`                | A app inteira sem janela (Tester do Ardor) sobre uma engine falsa  |
| Engine real | `test_engine`, marca `sip`    | PJSIP de verdade: contas locais se ligam, sem servidor             |
| Idiomas     | `tests/test_i18n.py`          | Todo texto marcado tem tradução, com os mesmos campos              |
| Visual      | manual                        | A janela nativa aberta com `--screenshot`, olhada tela por tela    |

A engine falsa (`tests/conftest.py`) guarda os comandos que a interface manda e deixa o teste
injetar eventos. Assim cada teste diz: "com este evento, a tela fica assim e este comando sai".

## Regras

- Um teste por comportamento novo; um teste de regressão por defeito corrigido.
- O nome do teste diz o comportamento.
- Teste não escreve na pasta real do usuário: banco em memória, cofre em memória, gravações em
  `tmp_path`.
- Os testes leem a interface em português (`SONARE_LANG=pt-BR`).
- Teste que usa diálogo de arquivo espera 50 ms depois do clique: o Tester entrega a resposta por
  outra thread.
- Item de menu se escolhe pelo índice: `desk.ui.send(key, f'item:{i}')` (veja `menu()` nos testes).

## Conferido à mão com a engine real

Três contas locais no mesmo processo, sem servidor e sem áudio: chamada atendida com DTMF, espera,
mudo e gravação; recusa (486); cancelamento pelo chamador (487); MESSAGE entregue; OPTIONS;
transferência cega; conferência de duas chamadas.

## O que os testes não cobrem

- Áudio real (microfone e alto-falante): a mídia dos testes é silenciosa.
- Registro, autenticação e NAT contra um servidor SIP de verdade.
- Windows e macOS.
- O cofre real do sistema.
