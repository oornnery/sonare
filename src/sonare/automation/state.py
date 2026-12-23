"""Scripts: the page state (list, editor, run, allowed destinations)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import Field, confirm, copy, open_file, save_file, toast

from sonare.automation import store
from sonare.automation.check import dump, read_file
from sonare.automation.editing import EditMixin
from sonare.automation.model import new_id
from sonare.automation.running import RunMixin
from sonare.automation.summary import to_csv
from sonare.automation.templates import build
from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.models import AccountOpened, CallChanged, EngineStarted, RegistrationChanged

if TYPE_CHECKING:
    from sonare.automation.model import Script
    from sonare.telephony.models import Event

JSON_TYPES = ('JSON (*.json)',)
CSV_TYPES = ('CSV (*.csv)',)
MAX_PATTERN = 200
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.5, 1.5, 0.25


def _pick(paths: str | tuple[str, ...]) -> str:
    return paths if isinstance(paths, str) else paths[0]


class AutomationState(RunMixin, EditMixin):
    # ------------------------------------------------------------ lifecycle

    def boot(self) -> None:
        """Runs once, when the app opens (inside a handler)."""
        db = rt().store.db
        store.create(db)
        self.scripts = store.scripts(db)
        self.runs = store.runs(db)
        self.destinations = store.destinations(db)
        self.load_accounts()
        self.arm()
        self.on_open()

    def on_event(self, event: Event) -> None:
        """Receives each engine event (inside a handler)."""
        if isinstance(event, CallChanged):
            self.on_incoming(event.call)
        elif isinstance(event, RegistrationChanged):
            self.on_registration(event)
        elif isinstance(event, (EngineStarted, AccountOpened)):
            self.forget_registrations('' if isinstance(event, EngineStarted) else event.account_id)
            self.load_accounts()
            self.arm()  # the incoming-call trigger now listens to the account that opened
        if self.last is not None and self.last.ok is None:
            self.drain()

    # ------------------------------------------------------------ list

    def open_new(self) -> None:
        self.dialog = 'new'

    def create_from(self, template_id: str) -> None:
        """A template chosen in the New script dialog."""
        script = build(template_id)
        self._add(script)
        toast(t('Script created'), description=script.name, tone='success')

    def _add(self, script: Script) -> None:
        store.save(rt().store.db, script)
        self.scripts = tuple(sorted((*self.scripts, script), key=lambda s: s.name.lower()))
        self.dialog = ''
        self.open(script.id)

    def duplicate_script(self, script_id: str) -> None:
        found = self.find(script_id)
        if found is None:
            return
        copy_ = replace(
            found,
            id=new_id(),
            name=t('{name} (copy)', name=found.name)[:80],
            active=False,
            pinned=False,
        )
        self._add(copy_)
        toast(
            t('Script duplicated'),
            description=t('The copy stays off until you turn on Active.'),
        )

    def ask_delete(self, script_id: str) -> None:
        found = self.stored(script_id)
        if found is not None:
            confirm(
                t(
                    '{name} and its triggers are removed. Runs stay in the history.',
                    name=found.name,
                ),
                AutomationState.delete,
                value=script_id,
                title=t('Delete the script?'),
                yes=t('Delete'),
                no=t('Cancel'),
                destructive=True,
            )

    def delete(self, script_id: str) -> None:
        store.delete(rt().store.db, script_id)
        self.scripts = tuple(s for s in self.scripts if s.id != script_id)
        if self.current == script_id:
            self.leave()
        self.arm()
        toast(t('Script deleted'))

    def toggle_pin(self, script_id: str) -> None:
        """Pinning applies immediately (it does not wait for Save), as in the open draft."""
        found = self.stored(script_id)
        if found is None:
            return
        fixed = replace(found, pinned=not found.pinned)
        store.save(rt().store.db, fixed)
        self.scripts = tuple(fixed if s.id == script_id else s for s in self.scripts)
        if self.work is not None and self.work.id == script_id:
            self.work = replace(self.work, pinned=fixed.pinned)
            self.past = tuple(replace(s, pinned=fixed.pinned) for s in self.past)
            self.ahead = tuple(replace(s, pinned=fixed.pinned) for s in self.ahead)
        toast(
            t('Pinned to Home') if fixed.pinned else t('Removed from Home'),
            description=found.name,
        )

    # ------------------------------------------------------------ file

    def ask_import(self) -> None:
        open_file(AutomationState.imported, types=JSON_TYPES)

    def imported(self, paths: str | tuple[str, ...]) -> None:
        try:
            script, cleared = read_file(_pick(paths))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            toast(t('Script not imported'), description=str(exc), tone='destructive')
            return
        self._add(script)
        audio = t(' Choose {n} audio file(s) again.', n=cleared) if cleared else ''
        toast(
            t('Script imported'),
            description=t('Check the steps before running.{audio}', audio=audio),
        )

    def ask_export(self) -> None:
        if self.work is not None:
            save_file(
                AutomationState.exported, name=f'{_slug(self.work.name)}.json', types=JSON_TYPES
            )

    def exported(self, path: str | tuple[str, ...]) -> None:
        if self.work is not None:
            self._write(_pick(path), dump(self.work), t('Script exported'))

    def copy_json(self) -> None:
        if self.work is not None:
            copy(dump(self.work))
            toast(t('Script JSON copied'))

    def ask_csv(self, run_id: int) -> None:
        self.export_run = run_id
        save_file(AutomationState.exported_csv, name=f'sonare-run-{run_id}.csv', types=CSV_TYPES)

    def exported_csv(self, path: str | tuple[str, ...]) -> None:
        run = next((r for r in self.runs if r.id == self.export_run), None)
        if run is not None:
            self._write(_pick(path), to_csv(run.calls), t('CSV saved'))

    def _write(self, path: str, text: str, done: str) -> None:
        try:
            Path(path).write_text(text, 'utf-8')
        except OSError as exc:
            toast(t('Could not save'), description=str(exc), tone='destructive')
            return
        toast(done, description=path, tone='success')

    # ------------------------------------------------------------ dialogs and panel

    def show_dialog(self, name: str) -> None:
        self.dialog = name

    def close_dialog(self, *_: object) -> None:
        self.dialog = ''

    def zoom_by(self, step: float) -> None:
        """Zooms the flow in or out; 0 returns to normal size."""
        self.zoom = min(ZOOM_MAX, max(ZOOM_MIN, self.zoom + step)) if step else 1.0

    def toggle_panel(self) -> None:
        self.panel_open = not self.panel_open

    def show_run(self, run_id: object) -> None:
        self.shown_run = int(str(run_id or 0))
        self.panel_open = True

    def compare_run(self, run_id: str) -> None:
        self.other_run = int(run_id or 0)

    def add_destination(self) -> None:
        pattern = self.pattern.value.strip()
        if not pattern or any(c in pattern for c in ' \t;?<>"') or len(pattern) > MAX_PATTERN:
            toast(
                t('Invalid pattern'),
                description=t('No spaces, ; or ?, up to 200 characters.'),
                tone='warning',
            )
            return
        db = rt().store.db
        store.add_destination(db, pattern)
        self.destinations = store.destinations(db)
        self.pattern = Field()

    def remove_destination(self, pattern: str) -> None:
        db = rt().store.db
        store.remove_destination(db, pattern)
        self.destinations = store.destinations(db)


def _slug(name: str) -> str:
    kept = ''.join(c if c.isalnum() else '-' for c in name.lower()).strip('-')
    return kept[:40] or 'script'
