# Sonare

Softphone SIP para desktop, em Python. Faz e recebe chamadas com várias contas ao mesmo tempo e guarda o
histórico no próprio computador. A interface é do [Ardor](https://github.com/oornnery/ardor) (pacote `pyardor` no PyPI) e a engine SIP
é o [simple-phone](https://github.com/oornnery/simple-phone), que traz o PJSIP compilado.

Versão 0.0.12. O que existe, o que falta e o que nunca foi testado com um servidor de verdade está em
[feature-matrix.md](feature-matrix.md). In English: [README](../../README.md).

![Início: números do dia, qualidade, avisos, contas e contatos](../images/home.png)

## Rodar

Precisa de Python 3.14 ou mais novo e do [uv](https://docs.astral.sh/uv/). No Linux, o áudio usa ALSA.

```bash
uv sync
uv run sonare
```

Os passos **Falar** e **Ouvir** dos scripts (voz do Piper, transcrição com Whisper) são um extra:

```bash
uv sync --extra voz
```

O extra traz só os programas (cerca de 400 MB). A voz `.onnx` e o modelo Whisper você baixa e escolhe em
Ajustes › Voz: o Sonare não baixa nada sozinho. No Python 3.15 o extra instala sem os motores de voz: use o 3.14.

## O que já faz

- Contas SIP de três tipos (Registro, Por IP e Local), várias ao mesmo tempo, cada uma com o seu estado,
  dial plan, regras de discagem e keep alive por OPTIONS.
- Chamada direta para um IP ou uma URI, sem conta nenhuma (`1002@10.0.0.5`).
- Telefone flutuante (Ctrl+D) em qualquer tela: teclado, contatos, repetir a última chamada (Ctrl+R).
- Atender, recusar, desligar, espera, mudo, DTMF, gravação, transferência cega e assistida e conferência,
  em várias chamadas simultâneas.
- Histórico em SQLite: a lista à esquerda e, à direita, a chamada com a escada SIP, o log e o relatório
  RTP, ao vivo ou encerrada. Valor não medido aparece como travessão, nunca como zero.

![Histórico: uma chamada com métricas, escada SIP e a mensagem escolhida](../images/history.png)

- Contatos (CSV e vCard) com BLF, mensagens SIP e as chamadas de cada um; página de Mensagens.
- Scripts de teste: editor de fluxo, modelos, gatilhos (manual, intervalo, cron, chamada recebida, registro,
  depois de), entradas perguntadas ao rodar, Falar e Ouvir na chamada e resumo por número.
- Logs com filtro, busca e a causa provável de cada erro; ferramentas (OPTIONS, inspetores de URI e SDP,
  DNS, códigos SIP).
- Ajustes por seção: variáveis com ambientes, áudio, rede e NAT, gravação, webhooks assinados, aparência;
  exportar e importar a configuração num .zip de arquivos TOML (e scripts em JSON), sem senhas.
- Interface em inglês (o padrão) e português, com catálogos de tradução por idioma (`src/sonare/locale/`).
- `sonare sip:1002@pbx` abre com o destino no discador; uma só janela por usuário.
- Bandeja e notificações do sistema; "Fechar para a bandeja" esconde a janela em vez de encerrar; selo de mensagens não lidas na barra lateral.
- Temas claro, escuro e do sistema; barra lateral recolhível (Ctrl+B); paleta de comandos (Ctrl+K), que também liga para o número ou a URI SIP digitados.

## Privacidade

As senhas ficam no cofre do sistema operacional (via `keyring`) ou, se você preferir, só na memória até
fechar o programa. Nunca vão para o banco, para os logs nem para o que se exporta; a resposta de autenticação SIP é
ocultada antes de a sinalização ser guardada. Não há telemetria nem serviço externo. O único contato que o Sonare pode fazer sozinho é procurar versão nova,
que vem desligado.
O padrão é UDP, sem criptografia; TLS e SRTP se ligam em Ajustes e na conta. Detalhes em
[security.md](security.md).

## Desenvolvimento

```bash
uv run task check   # ruff, rumdl, ty, bandit, pip-audit, pytest
uv run task fmt
```

Guia de uso em [user-guide/](user-guide/README.md), instalação em
[installation.md](installation.md), arquitetura em [architecture.md](architecture.md),
andamento em [log.md](../log.md) (só em inglês), mudanças em [CHANGELOG.md](CHANGELOG.md). A documentação é escrita primeiro em
inglês; esta pasta é a tradução, atualizada na mesma mudança.

## Licença

GPL-2.0-or-later, a mesma do simple-phone, que embute o PJSIP. O Ardor é MIT.
