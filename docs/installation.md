# Installation

## Requirements

- Python 3.14 or newer, and [uv](https://docs.astral.sh/uv/).
- Linux x86_64, Windows x86_64 or macOS arm64 (the platforms with a simple-phone wheel).
- A system password vault: Secret Service (Linux), Credential Manager (Windows), Keychain (macOS). Without
  one, passwords last only until Sonare closes.

## Native dependencies

| Dependency   | Where it comes from                      | Note                                           |
| ------------ | ---------------------------------------- | ---------------------------------------------- |
| PJSIP        | inside the simple-phone wheel            | With TLS and SRTP in the Linux wheel           |
| Qt WebEngine | PySide6, installed along on Linux        | On Linux it needs the X11 or Wayland libraries |
| Audio        | ALSA or PulseAudio/PipeWire (Linux)      | CoreAudio on macOS, WASAPI on Windows          |

## From PyPI

```bash
uvx sonare                # run it
uv tool install sonare    # or keep it installed
```

On Linux, `uv` builds evdev (the global shortcuts) and needs a C compiler. On Debian and Ubuntu:

```bash
sudo apt install build-essential
```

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

Every push to `dev` or `master`, and every pull request to `master`, runs the `lint` and `test` workflows.

A `vX.Y.Z` tag runs the `publish` workflow. It checks the project, builds the files below, opens a
GitHub Release with them and `SHA256SUMS`, and publishes the wheel and the sdist to PyPI.

| File            | What it is                                                                 |
| --------------- | -------------------------------------------------------------------------- |
| `.msi`          | Windows installer (Briefcase). Its last page offers to open Sonare         |
| `.zip`          | Portable Windows build: unzip and run                                      |
| `.AppImage`     | Linux: a standalone Python with Sonare installed, packed with appimagetool |
| wheel and sdist | From `uv build`                                                            |

Nothing is signed. Windows SmartScreen warns: choose "More info", then "Run anyway".

On Arch, with the project's `PKGBUILD`, which installs the AppImage of the release:

```bash
curl -fsSL --create-dirs -o ~/sonare-bin/PKGBUILD https://raw.githubusercontent.com/oornnery/sonare/dev/packaging/aur/PKGBUILD
```

```bash
makepkg -si -D ~/sonare-bin
```

By hand:

```bash
uvx --python 3.14 briefcase package windows -p msi   # on Windows; -p zip for the portable build
packaging/appimage.sh                                # on Linux; needs uv, curl, a C compiler and Qt's X11 libraries
```

## License

Sonare is GPL-2.0-or-later, because it embeds PJSIP through simple-phone. Other dependencies keep their
own licenses; `uv tree` lists them.
