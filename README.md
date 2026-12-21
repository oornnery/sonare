# Sonare

A desktop SIP softphone in Python. It makes and receives calls on several accounts at once and keeps
the history on your own computer. The interface is [Ardor](https://github.com/oornnery/ardor) (the
`pyardor` package on PyPI) and the SIP engine is
[simple-phone](https://github.com/oornnery/simple-phone), which ships PJSIP compiled.

Version 0.0.13. What exists, what is missing and what was never tested against a real server is in
[docs/feature-matrix.md](docs/feature-matrix.md). Em português: [docs/pt-BR/](docs/pt-BR/README.md).

![Home: today's numbers, call quality, alerts, accounts and contacts](docs/images/home.png)

## Run

Needs Python 3.14 or newer and [uv](https://docs.astral.sh/uv/). On Linux, audio uses ALSA.

```bash
uv sync
uv run sonare
```

The **Speak** and **Listen** script steps (Piper voice, Whisper transcription) are an extra:

```bash
uv sync --extra voz
```

The extra brings only the programs (about 400 MB). You download the `.onnx` voice and the Whisper
model yourself and pick them in Settings › Voice: Sonare downloads nothing on its own. On Python 3.15
the extra installs without the voice engines: use 3.14.

## What it does

- SIP accounts of three kinds (Registration, By IP and Local), several at once, each with its own
  state, dial plan, dial rules and keep alive by OPTIONS.
- Direct call to an IP or a URI, with no account at all (`1002@10.0.0.5`).
- Floating phone (Ctrl+D) on any screen: keypad, contacts, redial the last call (Ctrl+R).
- Answer, decline, hang up, hold, mute, DTMF, recording, blind and attended transfer and conference,
  on several calls at once.
- History in SQLite: the list on the left and, on the right, the call with its SIP ladder, log and
  RTP report, live or ended. A value that was not measured shows as a dash, never as zero.

![History: a call with its metrics, SIP ladder and the selected message](docs/images/history.png)

- Contacts (CSV and vCard) with BLF, SIP messages and each one's calls; a Messages page.

![Contacts](docs/images/contacts.png)

- Test scripts: flow editor, templates, triggers (manual, interval, cron, incoming call,
  registration, after), inputs asked at run time, Speak and Listen on the call and a summary per
  number.

![Scripts](docs/images/scripts.png)

- Logs with filter, search and the probable cause of each error; tools (OPTIONS, URI and SDP
  inspectors, DNS, SIP codes); a Dashboard with rates, MOS and charts per period.
- Settings by section: variables with environments, audio, network and NAT, recording, signed
  webhooks, appearance; export and import the configuration as a .zip of TOML files (and scripts in
  JSON), without passwords.
- Interface in English (the default) and Portuguese, with one translation catalog per language
  (`src/sonare/locale/`).
- `sonare sip:1002@pbx` opens with the destination in the dialer; one window per user.
- System tray and notifications; "Close to tray" hides the window instead of quitting; unread
  message badge in the sidebar.
- Light, dark and system themes; collapsible sidebar (Ctrl+B); command palette (Ctrl+K), which also
  calls the number or SIP URI you type.

## Privacy

Passwords stay in the operating system's vault (through `keyring`) or, if you prefer, only in memory
until the program closes. They never go to the database, the logs or anything exported; the SIP
authentication response is hidden before the signaling is stored. There is no telemetry and no
external service. The only contact Sonare can make on its own is the new-version check, which is off
by default. The default transport is UDP, unencrypted; TLS and SRTP are turned on in Settings and on
the account. Details in [docs/security.md](docs/security.md).

## Development

```bash
uv run task check   # ruff, rumdl, ty, bandit, pip-audit, pytest
uv run task fmt
```

User guide in [docs/user-guide/](docs/user-guide/README.md), installation in
[docs/installation.md](docs/installation.md), architecture in
[docs/architecture.md](docs/architecture.md), progress in [docs/log.md](docs/log.md), changes in
[CHANGELOG.md](CHANGELOG.md). The docs are written in English first; `docs/pt-BR/` is the Portuguese
translation, updated in the same change.

## License

GPL-2.0-or-later, the same as simple-phone, which embeds PJSIP. Ardor is MIT.
