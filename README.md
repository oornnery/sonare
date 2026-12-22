# Sonare

Desktop SIP softphone with call diagnostics, written in Python. Em português:
[docs/pt-BR](docs/pt-BR/README.md).

![Home](docs/images/home.png)

## Install

Download from the [latest release](https://github.com/oornnery/sonare/releases/latest): the `.msi`
or the portable `.zip` for Windows, the `.AppImage` for Linux. They are not signed, so Windows
warns before running them.

From source, with Python 3.14+ and [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run sonare
```

The Speak and Listen script steps need the `voz` extra (`uv sync --extra voz`) and Python 3.14.
More in [docs/installation.md](docs/installation.md).

## Features

| Area      | What you get                                                                         |
| --------- | ------------------------------------------------------------------------------------ |
| Accounts  | Several at once: registration, by IP or local; bulk import and edit, dial rules      |
| Calls     | Hold, mute, DTMF, recording, blind and attended transfer, conference                 |
| History   | Every call with its SIP ladder, log and RTP report, live or ended                    |
| Contacts  | CSV and vCard import, BLF, SIP messages                                              |
| Scripts   | Test calls as flows: templates, triggers, inputs, a summary with charts              |
| Tools     | Logs with the probable cause, OPTIONS, URI and SDP inspectors, DNS, calculators      |
| Settings  | Variables, audio, network and NAT, recording, webhooks; export and import as a .zip  |
| Interface | English and Portuguese, themes, command palette (Ctrl+K), tray, global shortcuts     |

![A call in History, with its SIP ladder](docs/images/history.png)

![Scripts](docs/images/scripts.png)

## Themes

Light, dark or the system's, with a base tone and an accent colour.

| Light, violet                             | Dark, blue                                   |
| ----------------------------------------- | -------------------------------------------- |
| ![Home](docs/images/home-light.png)       | ![Settings](docs/images/settings-blue.png)   |
| **Dark, green**                           | **Dark, orange**                             |
| ![Scripts](docs/images/scripts-green.png) | ![Accounts](docs/images/accounts-orange.png) |

What is done, partial or untested: [docs/feature-matrix.md](docs/feature-matrix.md).

## Privacy

Passwords stay in the system vault and never reach the database, the logs or an export. No
telemetry. The new-version check is off by default. Details: [docs/security.md](docs/security.md).

## Docs

[User guide](docs/user-guide/README.md) · [Architecture](docs/architecture.md) ·
[Development](docs/development.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## License

GPL-2.0-or-later.
