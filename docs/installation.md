# Installation

## Requirements

- Python 3.14 or newer and [uv](https://docs.astral.sh/uv/).
- Linux x86_64, Windows x86_64 or macOS arm64: these are the platforms with a simple-phone wheel.
  Only Linux has been tested.
- A system password vault (Secret Service on Linux, Credential Manager on Windows, Keychain on
  macOS). Without it, passwords last only until Sonare closes.

## Native dependencies

| Dependency   | Where it comes from                      | Note                                           |
| ------------ | ---------------------------------------- | ---------------------------------------------- |
| PJSIP        | inside the simple-phone wheel            | With TLS and SRTP in the Linux wheel           |
| Qt WebEngine | PySide6, through the `pyardor[qt]` extra | On Linux it needs the X11 or Wayland libraries |
| Audio        | ALSA or PulseAudio/PipeWire (Linux)      | CoreAudio on macOS, WASAPI on Windows          |

## From the source code

```bash
uv sync
```

```bash
uv run sonare
```

### Speak and Listen (`voz` extra)

```bash
uv sync --extra voz
```

Installs `simple-phone[stt,tts]`: Piper and faster-whisper with ONNX Runtime, about 400 MB. On Python
3.15 the extra installs without the engines (ONNX Runtime does not publish a wheel yet): use 3.14. No
model comes with it: download a Piper voice yourself (`.onnx` and `.onnx.json`) and a faster-whisper
model, and choose both in Settings › Voice.

## Open `sip:` and `tel:` links (Linux)

Copy `packaging/sonare.desktop` to `~/.local/share/applications/` and `packaging/sonare.svg`
to `~/.local/share/icons/hicolor/scalable/apps/`, then:

```bash
xdg-mime default sonare.desktop x-scheme-handler/sip x-scheme-handler/tel
```

## Where the data lives

| System  | Folder                                  |
| ------- | --------------------------------------- |
| Linux   | `~/.local/share/sonare`                 |
| macOS   | `~/Library/Application Support/sonare`  |
| Windows | `%APPDATA%\sonare`                      |

There you find `sonare.db` (accounts without passwords, history, contacts, messages, automations) and
`recordings/`.

## Packages

A `vX.Y.Z` tag runs the `publish` workflow: it checks the project, builds the Windows installer
(`.msi`, with Briefcase), the wheel and the sdist, and opens a GitHub Release with the files and the
`SHA256SUMS`. A test run built the installer; nobody has installed it on Windows yet. There is no AppImage or AUR package.

By hand, on Windows:

```bash
uvx --python 3.14 briefcase package windows -p msi
```

The wheel and the sdist come from `uv build`.

## Licenses

Sonare: GPL-2.0-or-later, because of the PJSIP that simple-phone embeds. Ardor, PySide6 (LGPL),
keyring (MIT) and the other dependencies keep their own licenses; `uv tree` lists them all.
