# Sonare

Desktop SIP softphone with call diagnostics, written in Python. Em português:
[docs/pt-BR](docs/pt-BR/README.md).

![Home](docs/images/home.png)

## Install

Windows: the `.msi` from the [latest release](https://github.com/oornnery/sonare/releases/latest).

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
| Accounts  | Several at once: registration, by IP or local; dial plan, dial rules, keep alive     |
| Calls     | Hold, mute, DTMF, recording, blind and attended transfer, conference                 |
| History   | Every call with its SIP ladder, log and RTP report, live or ended                    |
| Contacts  | CSV and vCard import, BLF, SIP messages                                              |
| Scripts   | Test calls as flows: templates, triggers, inputs, a summary with charts              |
| Tools     | Logs with the probable cause, OPTIONS, URI and SDP inspectors, DNS, a dashboard      |
| Settings  | Variables, audio, network and NAT, recording, webhooks; export and import as a .zip  |
| Interface | English and Portuguese, light and dark, command palette (Ctrl+K), tray               |

![A call in History, with its SIP ladder](docs/images/history.png)

![Scripts](docs/images/scripts.png)

What is done, partial or untested: [docs/feature-matrix.md](docs/feature-matrix.md).

## Privacy

Passwords stay in the system vault and never reach the database, the logs or an export. No
telemetry. The new-version check is off by default. Details: [docs/security.md](docs/security.md).

## Docs

[User guide](docs/user-guide/README.md) · [Architecture](docs/architecture.md) ·
[Development](docs/development.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## License

GPL-2.0-or-later.
