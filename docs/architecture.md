# Architecture

A monolith with four parts. Each arrow is the only link between its two ends.

```mermaid
flowchart LR
    PJ[simple-phone / PJSIP] --> EN[telephony/engine.py]
    EN -- "domain events (queue)" --> ST[state.py]
    ST -- "commands" --> EN
    ST --> UI[ui/ and each package's screens]
    UI -- "handlers" --> ST
    ST --> DB[(storage.py: SQLite)]
    ST --> VA[vault.py: system vault]
```

| Module                | Responsibility                                                                      |
| --------------------- | ----------------------------------------------------------------------------------- |
| `telephony/models.py` | Account, call, history record and the events. Knows neither UI nor SIP              |
| `telephony/engine.py` | The only module that imports simple-phone. Commands go in, events come out          |
| `telephony/dialplan`  | From the typed text to the dialable destination                                     |
| `state.py`            | The Ardor state and the handlers: applies events, validates and dispatches commands |
| `ui/`                 | Frame, floating phone, Home, History and Messages. They only read the state         |
| `desk/`               | Frame state: open dialer, History filters, Home searches                            |
| `accounts/`           | Account list, page editor and the account handlers                                  |
| `settings/`           | Settings by section, variables, webhooks and the configuration .zip (TOML)          |
| `diagnostics/`        | SIP ladder, RTP report and the exports without credentials                          |
| `logs/`               | The Logs screen: lines by type and account, probable cause                          |
| `contacts/`           | Contacts, BLF, voicemail and messages, with their own tables                        |
| `tools/`              | Tools and the dashboard                                                             |
| `automation/`         | Test scripts: step catalog, runner, flow editor and runs                            |
| `i18n.py`, `locale/`  | Interface language: Portuguese in the code, one JSON catalog per language           |
| `journal.py`          | Signaling, RTP and session logs, in memory and capped                               |
| `instance.py`         | One window per user; delivers `sip:` and `tel:` to the one already open             |
| `storage.py`          | SQLite: accounts, history, preferences. Never passwords                             |
| `vault.py`            | Passwords in the system vault, or only in the session                               |
| `runtime.py`          | Where the handlers find the database, vault and engine (the Ardor state is copied)  |

Each feature package has its own sub-state (`boot()` and `on_event(event)`), called by the
root state. The major decisions are in [adr/](adr/).

## Threads

- `sonare-sip`: an asyncio loop with the `AsyncPhone`. Commands arrive through
  `run_coroutine_threadsafe` and return at once. A failure becomes the `CommandFailed` event;
  never an exception raised in the caller.
- `ardor-worker`: the Ardor event thread. A 100 ms timer (`Sonare.pump`) empties the engine queue
  and applies the events to the state. Several updates in the same interval become one render.
- SQLite is used only by `ardor-worker`.

## Decisions

| Decision                                                 | Why                                                                                                            |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| An anchor account without registration owns the endpoint | In simple-phone the first account takes everything down if REGISTER fails. The anchor also places direct calls |
| Accounts open with `auto_register=False`                 | The account stays open when registration fails, and you can try again                                          |
| Timer instead of `background()` for events               | A never-ending background task blocks Ardor's `Tester`; the timer also groups updates                          |
| An ended call does not come back                         | The engine ignores late events for a call that already has a final report                                      |
| Registration state only from final events                | PJSUA answers the 401/407 challenge on its own; what arrives is already the result                             |
| GPL-2.0-or-later license                                 | It is simple-phone's license, which embeds PJSIP                                                               |

## Known limits

- Transport, STUN, public address, interface (bind), User-Agent and echo canceller apply to the
  whole endpoint, not per account: simple-phone refuses a second account with different values.
  They live in Settings and changing them restarts the engine. Codecs change without a restart and
  apply from the next call. Saving, turning off or removing an account closes only that account.
- Settings offers only the transports the simple-phone build has (`capabilities()`, read when the
  engine starts). A saved transport that has disappeared stays visible so it can be changed.
- The tray and system notifications come from `pystray` and `desktop-notifier`; on Linux the tray
  needs AppIndicator.
- The language is read once, at startup: changing it in Settings takes effect the next time Sonare
  opens.
