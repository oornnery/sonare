# Sonare

[![lint](https://img.shields.io/github/actions/workflow/status/oornnery/sonare/lint.yml?branch=master&label=lint)](https://github.com/oornnery/sonare/actions/workflows/lint.yml)
[![test](https://img.shields.io/github/actions/workflow/status/oornnery/sonare/test.yml?branch=master&label=test)](https://github.com/oornnery/sonare/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/oornnery/sonare)](https://github.com/oornnery/sonare/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/sonare)](https://pypi.org/project/sonare/)
[![Python](https://img.shields.io/pypi/pyversions/sonare)](https://pypi.org/project/sonare/)
[![PyPI downloads](https://img.shields.io/pypi/dm/sonare)](https://pypistats.org/packages/sonare)
[![GitHub downloads](https://img.shields.io/github/downloads/oornnery/sonare/total)](https://github.com/oornnery/sonare/releases)
[![license](https://img.shields.io/github/license/oornnery/sonare)](../../LICENSE)

Softphone SIP para desktop com diagnóstico de chamadas, em Python. In English:
[README](../../README.md).

![Início](../images/home.png)

## Instalar

Baixe da [última release](https://github.com/oornnery/sonare/releases/latest): o `.msi` ou o `.zip`
portátil para Windows, o `.AppImage` para Linux. Não são assinados, então o Windows avisa antes de
abrir ([política de assinatura](security.md#política-de-assinatura-de-código)).

Ou pelo PyPI, com o [uv](https://docs.astral.sh/uv/):

```bash
uvx sonare
```

No Arch, pelo `PKGBUILD` do projeto, que instala o AppImage da release:

```bash
curl -fsSL --create-dirs -o ~/sonare-bin/PKGBUILD https://raw.githubusercontent.com/oornnery/sonare/dev/packaging/aur/PKGBUILD
```

```bash
makepkg -si -D ~/sonare-bin
```

Pelo código:

```bash
uv sync
uv run sonare
```

Os passos Falar e Ouvir dos scripts precisam do extra `voz` (`uv sync --extra voz`) e do Python 3.14.
Mais em [installation.md](installation.md).

## Funções

| Área        | O que tem                                                                      |
| ----------- | ------------------------------------------------------------------------------ |
| Contas      | Várias ao mesmo tempo: registro, por IP ou local; importa e edita em lote      |
| Chamadas    | Espera, mudo, DTMF, gravação, transferência cega e assistida, conferência      |
| Histórico   | Cada chamada com a escada SIP, o log e o relatório RTP, ao vivo ou encerrada   |
| Contatos    | Importa CSV e vCard, BLF, mensagens SIP                                        |
| Scripts     | Chamadas de teste em fluxo: modelos, gatilhos, entradas, resumo com gráficos   |
| Logs        | SIP, RTP e DTMF, com a causa provável dos erros conhecidos                     |
| Ferramentas | Testes de SIP e rede, leitor de trace, inspetores: [veja abaixo](#ferramentas) |
| Ajustes     | Variáveis, áudio, rede e NAT, gravação, webhooks; exportar e importar num .zip |
| Interface   | Inglês e português, temas, paleta (Ctrl+K), bandeja, atalhos globais           |

![Uma chamada no Histórico, com a escada SIP](../images/history.png)

![Scripts](../images/scripts.png)

## Ferramentas

Para testar e ler SIP sem fazer uma chamada.

| Ferramenta    | O que faz                                                                                     |
| ------------- | --------------------------------------------------------------------------------------------- |
| OPTIONS       | Pergunta se um servidor responde, e em quanto tempo                                           |
| Trace         | Cole SIP do sngrep, ngrep ou Asterisk, ou abra um `.pcap`: a escada e o que falhou            |
| Rede          | DNS (A, AAAA, SRV) e TCP, o certificado TLS, o endereço visto de fora (STUN)                  |
| URI, SDP, SIP | Separa as partes de uma URI, de um SDP ou de uma mensagem inteira e aponta o que há de errado |
| Códigos SIP   | O que cada código quer dizer                                                                  |
| Discagem      | O que um número digitado vira sem a pontuação, e se é uma chamada direta                      |
| Calculadoras  | Banda por codec, troncos (Erlang B), MOS, timers SIP, digest, sub-rede                        |

Uma chamada encerrada tem mais, no Histórico: duas chamadas lado a lado, cada oferta SDP ao lado da
resposta, e exportar como `.pcap`, como cenário SIPp ou num `.zip` com as mensagens, o relatório e o log.

![Trace: um trace colado, por que a chamada falhou e a escada](../images/tools.png)

## Temas

Claro, escuro ou o do sistema, com um tom de base e uma cor de destaque.

| Claro, violeta                          | Escuro, azul                             |
| --------------------------------------- | ---------------------------------------- |
| ![Início](../images/home-light.png)     | ![Ajustes](../images/settings-blue.png)  |
| **Escuro, verde**                       | **Escuro, laranja**                      |
| ![Scripts](../images/scripts-green.png) | ![Contas](../images/accounts-orange.png) |

O que está pronto e o que falta: [feature-matrix.md](feature-matrix.md).

## Privacidade

As senhas ficam no cofre do sistema e nunca vão para o banco nem para os logs. Uma exportação só as
leva se você pedir, cifradas com uma frase secreta. Sem telemetria. A procura por versão nova vem desligada. Detalhes: [security.md](security.md).

## Documentação

[Guia de uso](user-guide/README.md) · [Arquitetura](architecture.md) ·
[Desenvolvimento](development.md) · [Mudanças](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md) ·
[Registro de trabalho](../log.md) (só em inglês)

## Licença

GPL-2.0-or-later.
