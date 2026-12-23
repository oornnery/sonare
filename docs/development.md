# Development

```bash
uv sync
uv run sonare            # opens the window
uv run task check        # ruff, rumdl, ty, bandit, pip-audit, pytest
uv run task fmt
```

## Code layout

One package per area, with its state and screens:

| Package              | State (`state.py`)               | Screens (`views.py`)            |
| -------------------- | -------------------------------- | ------------------------------- |
| `sonare/contacts/`   | `ContactsState`, `MessagesState` | `contacts`                      |
| `sonare/accounts/`   | `AccountsMixin` (in `Sonare`)    | account list and editor         |
| `sonare/settings/`   | `SettingsState` (`s.prefs`)      | Settings by section             |
| `sonare/automation/` | `AutomationState`                | `automation`                    |
| `sonare/logs/`       | `LogsState`                      | `logs`                          |
| `sonare/tools/`      | `ToolsState`                     | `tools`                         |
| `sonare/desk/`       | `DeskState`                      | `ui/home.py`, `ui/history.py`   |
| `sonare/` (root)     | `state.Sonare`                   | `ui/views.py`, `ui/messages.py` |

Shared core: `telephony/` (models, engine, dial plan), `storage.py`, `vault.py`, `journal.py`,
`runtime.py`, `actions.py`.

## Rules for an area

- The area's state is an `ardor.State` in a field of `Sonare` (`s.contacts`, `s.tools`...). Handlers are
  methods of that class: `Button(on_click=ContactsState.add)`. Ardor finds the sub-state by its class.
- `boot(self)` runs once at startup. `on_event(self, event)` gets each engine event (`Event` in
  `telephony/models.py`). Both run inside a handler: you can assign to `self` and call `toast()`.
- A sub-state cannot see the root state. It reads outside objects through `sonare.runtime.rt()`:
  `rt().store` (SQLite; `rt().store.db` is the connection), `rt().engine` (commands), `rt().journal`
  (signaling, RTP and logs in memory), `rt().vault`. To dial, call `sonare.actions.dial(text)`, which
  raises `ValueError` with the message for the user.
- A screen takes the root state: `def contacts(s: Sonare)`, and reads `s.contacts`. Import `Sonare`
  only under `TYPE_CHECKING`.
- Own tables: created with `CREATE TABLE IF NOT EXISTS` in the area's `boot`, in its own module. Queries
  use parameters and literal SQL (bandit rejects SQL built by f-string or concatenation).
- No SIP and no disk during rendering. Screens only read state.
- Engine commands return at once. The result comes later as an event in `on_event`.
- Missing data shows as "—" (`sonare.fmt.measured`), never zero.
- No button without an action, no made-up data. What cannot be done stays off the screen and goes into
  `docs/feature-matrix.md` as "missing" or "blocked".

## Languages

Code text, logs, technical errors and comments are English. Use `from sonare.i18n import t`:

```python
Button(t('New account'))
Text(t('{n} calls', n=len(records)))
Stat(t('Missed', ctx='plural'), n)  # same English, another translation
```

- Wrap with `t()` everything the user reads. Do not wrap `key=`, icons, classes or technical SIP text.
- Translations live in `src/sonare/locale/<code>/*.json`: one object `{"English text": "translation"}`
  with the same `{fields}`. Missing keys show in English. With `ctx=`, the key is `context|text`.
- `tests/test_i18n.py` fails on a marked text with no translation, a leftover catalog key, or fields that
  do not match.
- To add a language: create `locale/<code>/`, copy the JSON files from `locale/pt-BR/`, translate the
  values, and add the name to `i18n.NAMES`.
- Logs, technical errors and engine command names are not wrapped in `t()`. They stay English.
- Language source, in order: Settings › General, `SONARE_LANG`, the system. It applies at startup. With
  none of them, or a system language other than Portuguese, English applies. The tests pin `pt-BR`.
- Since Ardor 0.0.32, all built-in Ardor text is English. Text the user sees and Ardor lets you change goes
  through `t()`: `Appearance(labels=)` (`LOOK_LABELS`), the `label=` of `Menubar`, the `no=`/`cancel=` of
  `confirm` and `prompt`, the palette's `submit_label=`, and the `Switch`'s `aria_label=`. Text Ardor does
  not let you change stays English.

## Ardor: what is not obvious

- The state is a frozen dataclass; lists are tuples of frozen dataclasses. `Field` is the text of an
  `Input`: `Input(s.contacts.name)`. To clear it: `self.name = Field()`.
- `Switch(ContactsState.favorite)` and `Select(ContactsState.kind, options)` bind directly to a class field.
- `on_click=Handler, value=x` calls `handler(self, x)`. `on_change` calls `handler(self, value)`.
- `Button` takes only `text` and `icon`, no children. An icon-only button needs `tooltip=`.
- Layout props: `gap`, `pad`, `grow`, `width`, `height`, `align`, `justify`. There is no `max_width`.
- Give a stable `key=` to everything repeated in a list and to whatever the tests click.
- A sub-view (generator function) is not passed as a component argument. Use the block form:
  `with Card(): yield sub_view(s)`.
- In `Html(t"...")`, `{{` is a literal brace. A style dict is written `style={ {'left': x} }`.
- Effects only inside a handler: `toast`, `confirm`, `prompt`, `open_file`, `save_file`, `copy`, `every`,
  `navigate`.
- Signatures: `.venv/lib/python3.15/site-packages/ardor/`. Project README:
  <https://github.com/oornnery/ardor>. The PyPI package is `pyardor` (`import ardor`); the version is pinned
  in `pyproject.toml`. Icons are Lucide names; a wrong name errors with suggestions.
- Menu and palette items take `key=` (`item('new-contact', ...)` in `ui/commands.py`). The event is
  `item:<key>`, not the position. Tests find the item by text and send `item["i"]`.
- The palette reacts to typed text: `CommandPalette(on_submit=Sonare.dial_typed, submit_label=...)`. The
  line appears only when no command matches.
- Side-by-side panes: `Resizable(stack_below=...)` (`desk/panes.py`). Narrower than that, Ardor stacks the
  panes, removes the divider and adds the `stacked` class, which each page's CSS uses. The width is the page
  area's, not the window's. The fixed phone is a `SidePanel`; its width is in `dock_width` and in the database.
- Open a folder with `sonare.folder.open_folder` (it creates the folder first; `open_path` needs it to exist).
  `focus_window()` brings the window forward. Hidden in the tray, it needs `window('show')` first
  (`Sonare._raise`).
- Close to tray: `App(on_close=Sonare.shutdown)` calls `keep_open()` and `window('hide')` when
  `DeskState.hides_on_close()` is true (option on and `Tray.running`). `quit_app()` ignores `keep_open()`.
  The `Tester` checks with `try_close()`, which returns `False` if the app stayed open.
- Recording playback: `media_url(file)` inside an `<audio>` (`ui/player.py`). `App(media=...)` is fixed at
  mount (`app.media_folders`: the default folder and the Settings one), so a folder changed later plays only
  after reopening. In `--web` there is no `Range`; in the native window the URL is `file://`.
- `NavItem(badge=)` shows the unread count on Messages (`views.unread`). `ChatMessage(markdown=False)` shows
  the SIP MESSAGE body as plain text. `Text(truncate=True)` and the `Item` description show the full text on
  hover, so previews are cut only at 400 characters (`PREVIEW`).
- Some Ardor JavaScript text skips `t()` and stays English in any language: the palette footer ("move",
  "open", "close"), "No results", the `aria-label` of the `SidePanel` handle and of the `Code` copy button,
  and the base color names in the Appearance panel. It stays so until Ardor accepts them as props.

## Tests

`tests/conftest.py` provides the `desk` fixture: the app mounted without a window (`desk.ui` is Ardor's
`Tester`), with an in-memory database and a fake engine. `desk.engine.commands` stores the commands sent;
`desk.emit(event, ...)` delivers events the way the engine would. See `tests/test_app.py`.

- `desk.ui.navigate('contacts')`, `desk.ui.click(key_or_text)`, `desk.ui.type(key, text)`,
  `desk.ui.change(key, value)`, `desk.ui.texts()`, `desk.ui.toasts`, `desk.ui.answer('yes')`.
- Test names state the behavior: `test_ended_call_survives_in_the_history`.
- Pure logic (parsers, rules) gets a unit test with no interface.

A headless test does not prove the look. Before calling a screen done, open the window:
`uv run python -m sonare --screenshot /path/screen.png --size 1440x900` (Linux with Qt).

`uv run python tests/shots.py` takes the pictures of the README again, with made-up data.
