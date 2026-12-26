# Sonare

[![lint](https://img.shields.io/github/actions/workflow/status/oornnery/sonare/lint.yml?branch=master&label=lint)](https://github.com/oornnery/sonare/actions/workflows/lint.yml)
[![test](https://img.shields.io/github/actions/workflow/status/oornnery/sonare/test.yml?branch=master&label=test)](https://github.com/oornnery/sonare/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/oornnery/sonare)](https://github.com/oornnery/sonare/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/sonare)](https://pypi.org/project/sonare/)
[![Python](https://img.shields.io/pypi/pyversions/sonare)](https://pypi.org/project/sonare/)
[![PyPI downloads](https://img.shields.io/pypi/dm/sonare)](https://pypistats.org/packages/sonare)
[![GitHub downloads](https://img.shields.io/github/downloads/oornnery/sonare/total)](https://github.com/oornnery/sonare/releases)
[![license](https://img.shields.io/github/license/oornnery/sonare)](https://github.com/oornnery/sonare/blob/master/LICENSE)

Desktop SIP softphone with call diagnostics, written in Python. Em português:
[docs/pt-BR](https://github.com/oornnery/sonare/blob/master/docs/pt-BR/README.md).

![Home](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/home.png)

## Install

Download from the [latest release](https://github.com/oornnery/sonare/releases/latest): the `.msi`
or the portable `.zip` for Windows, the `.AppImage` for Linux. They are not signed, so Windows
warns before running them ([code signing policy](https://github.com/oornnery/sonare/blob/master/docs/security.md#code-signing-policy)).

Or from PyPI, with [uv](https://docs.astral.sh/uv/):

```bash
uvx sonare
```

On Arch, with the project's `PKGBUILD`, which installs the AppImage of the release:

```bash
curl -fsSL --create-dirs -o ~/sonare-bin/PKGBUILD https://raw.githubusercontent.com/oornnery/sonare/dev/packaging/aur/PKGBUILD
```

```bash
makepkg -si -D ~/sonare-bin
```

From source:

```bash
uv sync
uv run sonare
```

The Speak and Listen script steps need the `voz` extra (`uv sync --extra voz`) and Python 3.14.
More in [docs/installation.md](https://github.com/oornnery/sonare/blob/master/docs/installation.md).

## Features

| Area      | What you get                                                                        |
| --------- | ----------------------------------------------------------------------------------- |
| Accounts  | Several at once: registration, by IP or local; bulk import and edit, dial rules     |
| Calls     | Hold, mute, DTMF, recording, blind and attended transfer, conference                |
| History   | Every call with its SIP ladder, log and RTP report, live or ended                   |
| Contacts  | CSV and vCard import, BLF, SIP messages                                             |
| Scripts   | Test calls as flows: templates, triggers, inputs, a summary with charts             |
| Logs      | SIP, RTP and DTMF, with the probable cause of known errors                          |
| Tools     | SIP and network tests, trace reader, inspectors, calculators: [see below](#tools)   |
| Settings  | Variables, audio, network and NAT, recording, webhooks; export and import as a .zip |
| Interface | English and Portuguese, themes, command palette (Ctrl+K), tray, global shortcuts    |

![A call in History, with its SIP ladder](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/history.png)

![Scripts](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/scripts.png)

## Tools

For testing and reading SIP without placing a call.

| Tool          | What it does                                                                            |
| ------------- | --------------------------------------------------------------------------------------- |
| OPTIONS       | Asks a server if it answers, and how fast                                               |
| Trace         | Paste SIP from sngrep, ngrep or Asterisk, or open a `.pcap`: the ladder and what failed |
| Network       | DNS (A, AAAA, SRV) and TCP, the TLS certificate, the address seen from outside (STUN)   |
| URI, SDP, SIP | Takes a URI, an SDP or a whole message apart and points out what is wrong               |
| SIP codes     | What each code means                                                                    |
| Dialing       | What a typed number becomes without its punctuation, and whether it is a direct call    |
| Calculators   | Bandwidth per codec, trunks (Erlang B), MOS, SIP timers, digest, subnet                 |

An ended call has more, in History: two calls side by side, each SDP offer beside its answer, and an
export as `.pcap`, as a SIPp scenario or as a `.zip` with the messages, the report and the log.

![Trace: a pasted trace, why the call failed and its ladder](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/tools.png)

## Themes

Light, dark or the system's, with a base tone and an accent colour.

| Light, violet                                                                                      | Dark, blue                                                                                            |
| -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| ![Home](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/home-light.png)       | ![Settings](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/settings-blue.png)   |
| **Dark, green**                                                                                    | **Dark, orange**                                                                                      |
| ![Scripts](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/scripts-green.png) | ![Accounts](https://raw.githubusercontent.com/oornnery/sonare/master/docs/images/accounts-orange.png) |

What is done and what is missing: [docs/feature-matrix.md](https://github.com/oornnery/sonare/blob/master/docs/feature-matrix.md).

## Privacy

Passwords stay in the system vault and never reach the database or the logs. An export has them only
if you ask, encrypted with a passphrase. No telemetry. The new-version check is off by default. Details: [docs/security.md](https://github.com/oornnery/sonare/blob/master/docs/security.md).

## Docs

[User guide](https://github.com/oornnery/sonare/blob/master/docs/user-guide/README.md) · [Architecture](https://github.com/oornnery/sonare/blob/master/docs/architecture.md) ·
[Development](https://github.com/oornnery/sonare/blob/master/docs/development.md) · [Changelog](https://github.com/oornnery/sonare/blob/master/CHANGELOG.md) · [Contributing](https://github.com/oornnery/sonare/blob/master/CONTRIBUTING.md)

## License

GPL-2.0-or-later.
