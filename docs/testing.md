# Testing

```bash
uv run task check
```

602 tests in 0.0.13.

## Layers

| Layer       | Where                         | What it proves                                                           |
| ----------- | ----------------------------- | ------------------------------------------------------------------------ |
| Unit        | `tests/test_units.py` and kin | Pure functions: dial plan, parsers, metrics, exports                     |
| Interface   | `desk` fixture                | The whole app without a window (Ardor's Tester) over a fake engine       |
| Real engine | `test_engine`, `sip` marker   | Real PJSIP: local accounts call each other, no server                    |
| Languages   | `tests/test_i18n.py`          | Every marked text has a translation, with the same fields                |
| Visual      | manual                        | The native window opened with `--screenshot`, checked screen by screen   |

The fake engine (`tests/conftest.py`) records the commands the interface sends and injects events. Each test
states: with this event, the screen looks like this and this command goes out.

## Rules

- One test per new behavior. One regression test per fixed bug.
- The test name states the behavior.
- Tests never write to the user's real folder: database and keyring in memory, recordings in `tmp_path`.
- Tests read the interface in Portuguese (`SONARE_LANG=pt-BR`).
- A test that uses a file dialog waits 50 ms after the click, because the Tester delivers the answer on
  another thread.
- A menu item is chosen by index: `desk.ui.send(key, f'item:{i}')` (see `menu()` in the tests).

## Checked by hand with the real engine

Three local accounts in one process, with no server and no audio: call answered with DTMF, hold, mute and
recording; refusal (486); cancellation by the caller (487); MESSAGE delivered; OPTIONS; blind transfer;
conference of two calls.

## Not covered by the tests

- Real audio (microphone and speaker). The test media is silent.
- Registration, authentication and NAT against a real SIP server.
- Windows and macOS.
- The real system keyring.
