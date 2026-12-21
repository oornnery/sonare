# Installation

## Requirements

- Python 3.14 or newer, and [uv](https://docs.astral.sh/uv/).
- Linux x86_64, Windows x86_64 or macOS arm64 (the platforms with a simple-phone wheel). Only Linux has
  been tested.
- A system password vault: Secret Service (Linux), Credential Manager (Windows), Keychain (macOS). Without
  one, passwords last only until Sonare closes.

## Native dependencies

| Dependency   | Where it comes from                      | Note                                           |
| ------------ | ---------------------------------------- | ---------------------------------------------- |
| PJSIP        | inside the simple-phone wheel            | With TLS and SRTP in the Linux wheel           |
| Qt WebEngine | PySide6, through the `pyardor[qt]` extra | On Linux it needs the X11 or Wayland libraries |
| Audio        | ALSA or PulseAudio/PipeWire (Linux)      | CoreAudio on macOS, WASAPI on Windows          |

## From the source code

```bash
uv sync
uv run sonare
```

### Speak and Listen (`voz` extra)

```bash
uv sync --extra voz
```

Installs `simple-phone[stt,tts]`: Piper and faster-whisper with ONNX Runtime, about 400 MB. On Python 3.15
the extra installs without the engines, because ONNX Runtime has no wheel there yet. Use 3.14. No model
comes with it. Download a Piper voice (`.onnx` and `.onnx.json`) and a faster-whisper model yourself, then
choose both in Settings › Voice.

## Open `sip:` and `tel:` links (Linux)

Copy `packaging/sonare.desktop` to `~/.local/share/applications/` and `packaging/sonare.svg` to
`~/.local/share/icons/hicolor/scalable/apps/`, then run:

```bash
xdg-mime default sonare.desktop x-scheme-handler/sip x-scheme-handler/tel
```

## Where the data lives

| System  | Folder                                 |
| ------- | -------------------------------------- |
| Linux   | `~/.local/share/sonare`                |
| macOS   | `~/Library/Application Support/sonare` |
| Windows | `%APPDATA%\sonare`                     |

The folder holds `sonare.db` (accounts without passwords, history, contacts, messages, automations) and
`recordings/`.

## Packages

A `vX.Y.Z` tag runs the `publish` workflow. It checks the project, builds the files below and opens a
GitHub Release with them and `SHA256SUMS`.

| File                | What it is                                                                          |
| ------------------- | ----------------------------------------------------------------------------------- |
| `.msi`              | Windows installer (Briefcase). It does not open the app after installing            |
| `.zip`              | Portable Windows build: unzip and run                                               |
| `.AppImage`         | Linux: a standalone Python with Sonare installed, packed with appimagetool          |
| wheel and sdist     | From `uv build`                                                                     |

Nothing is signed. Windows SmartScreen warns: choose "More info", then "Run anyway".

Not checked: a test run built the `.msi`, and nobody has installed it or run the `.zip` on Windows. The
AppImage was never built on GitHub or run on another machine; only its unpacked folder was started locally.
There is no AUR package.

By hand:

```bash
uvx --python 3.14 briefcase package windows -p msi   # on Windows; -p zip for the portable build
packaging/appimage.sh                                # on Linux; needs uv, curl and the PyGObject build libraries
```

## License

Sonare is GPL-2.0-or-later, because it embeds PJSIP through simple-phone. Other dependencies keep their
own licenses; `uv tree` lists them.
