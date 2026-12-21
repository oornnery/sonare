# Development

```bash
uv sync
uv run sonare            # opens the window
uv run task check        # ruff, rumdl, ty, bandit, pip-audit, pytest
uv run task fmt
```

## How the code is organized

By feature. Each area is a package with its own state and its own screens:

| Package              | State (`state.py`)               | Screens (`views.py`)            |
| -------------------- | -------------------------------- | ------------------------------- |
| `sonare/contacts/`   | `ContactsState`, `MessagesState` | `contacts`                      |
| `sonare/accounts/`   | `AccountsMixin` (in `Sonare`)    | account list and editor         |
| `sonare/settings/`   | `SettingsState` (`s.prefs`)      | Settings by section             |
| `sonare/automation/` | `AutomationState`                | `automation`                    |
| `sonare/logs/`       | `LogsState`                      | `logs`                          |
| `sonare/tools/`      | `ToolsState`                     | `tools`, `dashboard`            |
| `sonare/desk/`       | `DeskState`                      | `ui/home.py`, `ui/history.py`   |
| `sonare/` (root)     | `state.Sonare`                   | `ui/views.py`, `ui/messages.py` |

The core is shared and small: `telephony/` (models, engine, dial plan), `storage.py`,
`vault.py`, `journal.py`, `runtime.py`, `actions.py`.

## Rules for an area

- The area's state is an `ardor.State` that lives in a field of `Sonare` (`s.contacts`, `s.tools`...).
  The handlers are methods of that class: `Button(on_click=ContactsState.add)`. Ardor finds the
  sub-state by its class.
- `boot(self)` runs once when the app opens. `on_event(self, event)` receives each engine event
  (`telephony/models.py`, type `Event`). Both already run inside a handler: you can assign to `self`
  and call `toast()`.
- A sub-state cannot see the root state. Whatever it needs from outside comes from
  `sonare.runtime.rt()`: `rt().store` (SQLite; `rt().store.db` is the connection), `rt().engine`
  (commands), `rt().journal` (signaling, RTP and logs in memory), `rt().vault`. To dial:
  `sonare.actions.dial(text)`, which raises `ValueError` with the message for the user.
- The screen receives the root state: `def contacts(s: Sonare)`, and reads `s.contacts`. Import
  `Sonare` only under `TYPE_CHECKING`.
- Own tables: the area creates them with `CREATE TABLE IF NOT EXISTS` in its `boot`, in a module of
  its own. Queries always use parameters and literal SQL (bandit rejects SQL built by f-string or
  concatenation).
- No SIP and no disk during rendering. The screen only reads the state.
- Engine commands return at once; the result arrives later as an event in `on_event`.
- Missing data shows as "—" (`sonare.fmt.measured`), never as zero.
- No button without an action, no made-up data. What cannot be done stays off the screen and goes
  into `docs/feature-matrix.md` as "missing" or "blocked".

## Languages

The text in the code is English; logs, technical errors and comments too. `from sonare.i18n import t`:

```python
Button(t('New account'))
Text(t('{n} calls', n=len(records)))
Stat(t('Missed', ctx='plural'), n)  # same English, another translation
```

- Mark with `t()` everything the user reads; do not mark `key=`, icons, classes or technical SIP text.
- The translation lives in `src/sonare/locale/<code>/*.json`, one object `{"English text": "translation"}`
  with the same `{fields}`. Whatever is missing shows in English. With `ctx=`, the key is `context|text`.
- `tests/test_i18n.py` fails if a marked text has no translation, if the catalog has a leftover key, or
  if the fields do not match.
- To add a language: create `locale/<code>/`, copy the JSON files from `locale/pt-BR/`, translate the
  values and add the name to `i18n.NAMES`.
- Logs, technical error messages and engine command names do not go through `t()`: they stay in English.
- The language comes from what Settings › General saved, from `SONARE_LANG` or from the system, in that
  order, and applies from startup. With none of them (or with the system in a language other than
  Portuguese), English applies. The tests pin `pt-BR`.
- Since Ardor 0.0.32 all text built into Ardor is English. What the user sees and Ardor lets you change
  goes through `t()`: `Appearance(labels=)` (`LOOK_LABELS`), the `label=` of `Menubar`, the `no=`/`cancel=`
  of `confirm` and `prompt`, the palette's `submit_label=`, the `Switch`'s `aria_label=`. What Ardor does
  not let you change is missing (see the note at the end).

## Ardor: what is not obvious

- The state is a frozen dataclass; lists are tuples of frozen dataclasses. `Field` is the text of an
  `Input`: `Input(s.contacts.name)`; to clear it, `self.name = Field()`.
- `Switch(ContactsState.favorite)` and `Select(ContactsState.kind, options)` bind straight to a field of
  the class.
- `on_click=Handler, value=x` calls `handler(self, x)`; `on_change` calls `handler(self, value)`.
- `Button` does not accept children: only `text` and `icon`. An icon-only button takes `tooltip=`.
- Layout props: `gap`, `pad`, `grow`, `width`, `height`, `align`, `justify`. There is no `max_width`.
- Give a stable `key=` to everything that repeats in a list and to what the tests click.
- A sub-view (generator function) does not go as a component argument: use the block
  `with Card(): yield sub_view(s)`.
- In `Html(t"...")`, `{{` is a literal brace: a style dictionary is written `style={ {'left': x} }`.
- Effects only inside a handler: `toast`, `confirm`, `prompt`, `open_file`, `save_file`, `copy`, `every`,
  `navigate`.
- The signatures are in `.venv/lib/python3.15/site-packages/ardor/` (project README:
  <https://github.com/oornnery/ardor>). The PyPI package is `pyardor` (`import ardor`); the version is
  pinned in `pyproject.toml`. Icons: Lucide names; a wrong name gives an error with suggestions.
- Menu and palette items take `key=` (`item('new-contact', ...)` in `ui/commands.py`): the event is
  `item:<key>`, not the position. The tests find the item by its text and send `item["i"]`.
- The palette reacts to what is typed: `CommandPalette(on_submit=Sonare.dial_typed, submit_label=...)`.
  The line only appears when no command matches the text.
- Side-by-side panes are `Resizable(stack_below=...)` (`desk/panes.py`): narrower than that, Ardor stacks
  the panes, removes the divider and adds the `stacked` class, which each page's CSS uses. The width is
  that of the page area, not the window. The fixed phone is a `SidePanel`; its width is in `dock_width`
  and in the database.
- To open a folder in the system: `sonare.folder.open_folder` (creates the folder first; `open_path`
  requires it to exist). `focus_window()` brings the window to the front; hidden in the tray, it needs
  `window('show')` first (`Sonare._raise`).
- Close to tray: `App(on_close=Sonare.shutdown)` calls `keep_open()` and `window('hide')` when
  `DeskState.hides_on_close()` (option on and `Tray.running`); `quit_app()` ignores `keep_open()`. The
  `Tester` tests with `try_close()` (returns `False` if the app stayed open).
- Recording playback: `media_url(file)` inside an `<audio>` (`ui/player.py`). `App(media=...)` is fixed at
  mount (`app.media_folders`: the default folder and the one from Settings), so a folder changed later only
  plays after reopening. In `--web` there is no `Range`; in the native window the URL is `file://`.
- `NavItem(badge=)` shows the unread count on the Messages item (`views.unread`); `ChatMessage(markdown=False)`
  shows the SIP MESSAGE body as plain text; `Text(truncate=True)` and the `Item` description show the full
  text on hover, so previews are only cut at 400 characters (`PREVIEW`).
- Fixed texts in Ardor's JavaScript do not go through `t()`: the palette footer ("move", "open", "close"),
  "No results", the `aria-label` of the `SidePanel` handle and of the `Code` copy button, and the names of
  the base colors in the Appearance panel. They stay in English in any language until Ardor accepts them as props.

## Tests

`tests/conftest.py` provides the `desk` fixture: the app mounted without a window (`desk.ui` is Ardor's
`Tester`), with an in-memory database and a fake engine. `desk.engine.commands` stores the requested commands;
`desk.emit(event, ...)` delivers events the way the engine would. See `tests/test_app.py`.

- `desk.ui.navigate('contacts')`, `desk.ui.click(key_or_text)`, `desk.ui.type(key, text)`,
  `desk.ui.change(key, value)`, `desk.ui.texts()`, `desk.ui.toasts`, `desk.ui.answer('yes')`.
- The test name says the behavior: `test_ended_call_survives_in_the_history`.
- Pure logic (parsers, rules) gets a unit test without the interface.

A headless test does not guarantee the look. Before calling a screen done, open the window:
`uv run python -m sonare --screenshot /path/screen.png --size 1440x900` (Linux with Qt).
