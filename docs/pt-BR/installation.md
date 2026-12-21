# Instalação

## Requisitos

- Python 3.14 ou mais novo e [uv](https://docs.astral.sh/uv/).
- Linux x86_64, Windows x86_64 ou macOS arm64: são as plataformas com wheel do simple-phone.
  Só o Linux foi testado.
- Um cofre de senhas do sistema (Secret Service no Linux, Credential Manager no Windows, Keychain
  no macOS). Sem ele, as senhas valem só até fechar o Sonare.

## Dependências nativas

| Dependência  | De onde vem                         | Observação                                     |
| ------------ | ----------------------------------- | ---------------------------------------------- |
| PJSIP        | dentro do wheel do simple-phone     | Com TLS e SRTP no wheel de Linux               |
| Qt WebEngine | PySide6, pelo extra `pyardor[qt]`   | No Linux pede as bibliotecas de X11 ou Wayland |
| Áudio        | ALSA ou PulseAudio/PipeWire (Linux) | CoreAudio no macOS, WASAPI no Windows          |

## A partir do código

```bash
uv sync
```

```bash
uv run sonare
```

### Falar e Ouvir (extra `voz`)

```bash
uv sync --extra voz
```

Instala `simple-phone[stt,tts]`: Piper e faster-whisper com o ONNX Runtime, cerca de 400 MB. No Python
3.15 o extra instala sem os motores (o ONNX Runtime ainda não publica wheel): use o 3.14. Nenhum modelo vem junto: baixe
você mesmo uma voz do Piper (`.onnx` e `.onnx.json`) e um modelo faster-whisper, e escolha os dois em
Ajustes › Voz.

## Abrir links `sip:` e `tel:` (Linux)

Copie `packaging/sonare.desktop` para `~/.local/share/applications/` e `packaging/sonare.svg`
para `~/.local/share/icons/hicolor/scalable/apps/`, e então:

```bash
xdg-mime default sonare.desktop x-scheme-handler/sip x-scheme-handler/tel
```

## Onde ficam os dados

| Sistema | Pasta                                   |
| ------- | --------------------------------------- |
| Linux   | `~/.local/share/sonare`                 |
| macOS   | `~/Library/Application Support/sonare`  |
| Windows | `%APPDATA%\sonare`                      |

Lá ficam `sonare.db` (contas sem senha, histórico, contatos, mensagens, automações) e
`recordings/`.

## Pacotes

Uma tag `vX.Y.Z` roda o workflow `publish`: confere o projeto, gera o instalador de Windows (`.msi`,
com o Briefcase), o wheel e o sdist, e abre uma GitHub Release com os arquivos e o `SHA256SUMS`. Uma
execução de teste gerou o instalador; ninguém o instalou num Windows ainda. Não há AppImage nem pacote no AUR.

À mão, num Windows:

```bash
uvx --python 3.14 briefcase package windows -p msi
```

O wheel e o sdist saem de `uv build`.

## Licenças

Sonare: GPL-2.0-or-later, por causa do PJSIP que o simple-phone embute. Ardor, PySide6 (LGPL),
keyring (MIT) e as demais dependências mantêm as suas licenças; `uv tree` lista todas.
