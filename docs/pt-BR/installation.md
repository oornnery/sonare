# Instalação

## Requisitos

- Python 3.14 ou mais novo e [uv](https://docs.astral.sh/uv/).
- Linux x86_64, Windows x86_64 ou macOS arm64: são as plataformas com wheel do simple-phone.
- Um cofre de senhas do sistema (Secret Service no Linux, Credential Manager no Windows, Keychain
  no macOS). Sem ele, as senhas valem só até fechar o Sonare.

## Dependências nativas

| Dependência  | De onde vem                         | Observação                                     |
| ------------ | ----------------------------------- | ---------------------------------------------- |
| PJSIP        | dentro do wheel do simple-phone     | Com TLS e SRTP no wheel de Linux               |
| Qt WebEngine | PySide6, pelo extra `pyardor[qt]`   | No Linux pede as bibliotecas de X11 ou Wayland |
| Áudio        | ALSA ou PulseAudio/PipeWire (Linux) | CoreAudio no macOS, WASAPI no Windows          |

## Pelo PyPI

```bash
uvx sonare                # abre
uv tool install sonare    # ou deixa instalado
```

No Linux, o `uv` compila o PyGObject (a bandeja) e precisa das bibliotecas dele. No Debian e no Ubuntu:

```bash
sudo apt install libcairo2-dev libgirepository-2.0-dev
```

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

Uma tag `vX.Y.Z` roda o workflow `publish`. Ele confere o projeto, gera os arquivos abaixo, abre uma
GitHub Release com eles e o `SHA256SUMS`, e publica o wheel e o sdist no PyPI.

| Arquivo       | O que é                                                                        |
| ------------- | ------------------------------------------------------------------------------ |
| `.msi`        | Instalador de Windows (Briefcase). A última tela oferece abrir o Sonare        |
| `.zip`        | Windows portátil: descompacte e rode                                           |
| `.AppImage`   | Linux: um Python isolado com o Sonare instalado, empacotado com o appimagetool |
| wheel e sdist | Saem de `uv build`                                                             |

Nada é assinado. O SmartScreen do Windows avisa: escolha "Mais informações" e depois "Executar assim mesmo".

Não há pacote no AUR.

À mão:

```bash
uvx --python 3.14 briefcase package windows -p msi   # no Windows; -p zip para o portátil
packaging/appimage.sh                                # no Linux; pede uv, curl e as bibliotecas de build do PyGObject
```

## Licença

O Sonare é GPL-2.0-or-later, porque embute o PJSIP pelo simple-phone. As outras dependências mantêm as
suas licenças; `uv tree` lista todas.
