# Sonare

Softphone SIP para desktop com diagnóstico de chamadas, em Python. In English:
[README](../../README.md).

![Início](../images/home.png)

## Instalar

Windows: o `.msi` da [última release](https://github.com/oornnery/sonare/releases/latest).

Pelo código, com Python 3.14+ e [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run sonare
```

Os passos Falar e Ouvir dos scripts precisam do extra `voz` (`uv sync --extra voz`) e do Python 3.14.
Mais em [installation.md](installation.md).

## Funções

| Área        | O que tem                                                                       |
| ----------- | ------------------------------------------------------------------------------- |
| Contas      | Várias ao mesmo tempo: registro, por IP ou local; dial plan, regras, keep alive |
| Chamadas    | Espera, mudo, DTMF, gravação, transferência cega e assistida, conferência       |
| Histórico   | Cada chamada com a escada SIP, o log e o relatório RTP, ao vivo ou encerrada    |
| Contatos    | Importa CSV e vCard, BLF, mensagens SIP                                         |
| Scripts     | Chamadas de teste em fluxo: modelos, gatilhos, entradas, resumo com gráficos    |
| Ferramentas | Logs com a causa provável, OPTIONS, inspetores de URI e SDP, DNS, painel        |
| Ajustes     | Variáveis, áudio, rede e NAT, gravação, webhooks; exportar e importar num .zip  |
| Interface   | Inglês e português, claro e escuro, paleta de comandos (Ctrl+K), bandeja        |

![Uma chamada no Histórico, com a escada SIP](../images/history.png)

![Scripts](../images/scripts.png)

O que está pronto, parcial ou sem teste: [feature-matrix.md](feature-matrix.md).

## Privacidade

As senhas ficam no cofre do sistema e nunca vão para o banco, os logs ou uma exportação. Sem
telemetria. A procura por versão nova vem desligada. Detalhes: [security.md](security.md).

## Documentação

[Guia de uso](user-guide/README.md) · [Arquitetura](architecture.md) ·
[Desenvolvimento](development.md) · [Mudanças](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md) ·
[Registro de trabalho](../log.md) (só em inglês)

## Licença

GPL-2.0-or-later.
