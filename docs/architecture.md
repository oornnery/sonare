# Arquitetura

Um monólito com quatro partes. Cada seta é a única ligação entre as duas pontas.

```mermaid
flowchart LR
    PJ[simple-phone / PJSIP] --> EN[telephony/engine.py]
    EN -- "eventos de domínio (fila)" --> ST[state.py]
    ST -- "comandos" --> EN
    ST --> UI[ui/ e as telas de cada pacote]
    UI -- "handlers" --> ST
    ST --> DB[(storage.py: SQLite)]
    ST --> VA[vault.py: cofre do sistema]
```

| Módulo                | Responsabilidade                                                                  |
| --------------------- | --------------------------------------------------------------------------------- |
| `telephony/models.py` | Conta, chamada, registro de histórico e os eventos. Não conhece UI nem SIP        |
| `telephony/engine.py` | O único módulo que importa o simple-phone. Comandos entram, eventos saem          |
| `telephony/dialplan`  | Do texto digitado até o destino discável                                          |
| `state.py`            | O estado do Ardor e os handlers: aplica eventos, valida e despacha comandos       |
| `ui/`                 | Moldura, telefone flutuante, Início, Histórico e Mensagens. Só leem o estado      |
| `desk/`               | Estado da moldura: discador aberto, filtros do Histórico, buscas do Início        |
| `accounts/`           | Lista de contas, editor em página e os handlers de conta                          |
| `settings/`           | Ajustes por seção, variáveis, webhooks e o .zip de configuração (TOML)            |
| `diagnostics/`        | Escada SIP, relatório RTP e as exportações sem credenciais                        |
| `logs/`               | A tela de Logs: linhas por tipo e conta, causa provável                           |
| `contacts/`           | Contatos, BLF, correio de voz e mensagens, com as suas tabelas                    |
| `tools/`              | Ferramentas e o painel                                                            |
| `automation/`         | Scripts de teste: catálogo de passos, executor, editor de fluxo e execuções       |
| `i18n.py`, `locale/`  | Idioma da interface: português no código, um catálogo JSON por idioma             |
| `journal.py`          | Sinalização, RTP e logs da sessão, em memória e com teto                          |
| `instance.py`         | Uma janela por usuário; entrega de `sip:` e `tel:` à que já existe                |
| `storage.py`          | SQLite: contas, histórico, preferências. Nunca senhas                             |
| `vault.py`            | Senhas no cofre do sistema, ou só na sessão                                       |
| `runtime.py`          | Onde os handlers acham banco, cofre e engine (o estado do Ardor é copiado)        |

Cada pacote de funcionalidade tem o seu sub-estado (`boot()` e `on_event(evento)`), chamado pelo estado
raiz. As decisões maiores estão em [adr/](adr/).

## Threads

- `sonare-sip`: um loop asyncio com o `AsyncPhone`. Os comandos chegam por `run_coroutine_threadsafe` e
  voltam na hora. Uma falha vira o evento `CommandFailed`; nunca uma exceção em quem chamou.
- `ardor-worker`: a thread de eventos do Ardor. Um timer de 100 ms (`Sonare.pump`) esvazia a fila da engine
  e aplica os eventos ao estado. Várias atualizações no mesmo intervalo viram uma renderização.
- O SQLite é usado só pela `ardor-worker`.

## Decisões

| Decisão                                                  | Por quê                                                                                                    |
| -------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| Uma conta-âncora sem registro é dona do endpoint         | No simple-phone a primeira conta derruba tudo se o REGISTER falha. A âncora também faz as chamadas diretas |
| Contas abertas com `auto_register=False`                 | A conta continua aberta quando o registro falha, e dá para tentar de novo                                  |
| Timer em vez de `background()` para os eventos           | Uma tarefa de fundo eterna trava o `Tester` do Ardor; o timer também agrupa atualizações                   |
| Chamada encerrada não volta                              | A engine ignora eventos atrasados de uma chamada que já tem relatório final                                |
| Estado de registro só de eventos finais                  | O PJSUA responde o desafio 401/407 sozinho; o que chega já é o resultado                                   |
| Licença GPL-2.0-or-later                                 | É a do simple-phone, que embute o PJSIP                                                                    |

## Limites conhecidos

- Transporte, STUN, endereço público, interface (bind), User-Agent e cancelador de eco valem para
  o endpoint inteiro, não por conta: o simple-phone recusa uma segunda conta com valores diferentes.
  Ficam em Ajustes e mudá-los reinicia a engine. Os codecs mudam sem reiniciar e valem da próxima
  chamada. Salvar, desligar ou remover uma conta fecha só ela.
- Ajustes só oferece os transportes que o build do simple-phone tem (`capabilities()`, lido quando
  a engine sobe). Um transporte já salvo que sumiu continua visível para poder ser trocado.
- Bandeja e notificação do sistema vêm do `pystray` e do `desktop-notifier`; no Linux a bandeja
  precisa do AppIndicator.
- O idioma é lido uma vez, na abertura: trocar em Ajustes vale na próxima vez que o Sonare abrir.
