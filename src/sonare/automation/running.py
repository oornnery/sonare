"""The run: ask for inputs, run, follow, store, and the automatic triggers."""

from __future__ import annotations

import queue
import time
from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING, override

from ardor import every, stop_every, toast

from sonare.actions import outgoing_account
from sonare.automation import store, watch
from sonare.automation.catalog import KINDS
from sonare.automation.check import validate
from sonare.automation.fields import ScriptsData
from sonare.automation.model import (
    MAX_CHAIN,
    after_matches,
    cron_matches,
    incoming_matches,
    resolve_inputs,
    split_list,
)
from sonare.automation.runner import Live, Note, execute
from sonare.automation.store import RunRecord, StepView
from sonare.automation.summary import CallRow
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import prefs as prefs_mod

if TYPE_CHECKING:
    from concurrent.futures import Future

    from sonare.automation.model import Script
    from sonare.telephony.models import CallInfo, RegistrationChanged

DRAIN_SECONDS = 0.25
SCHEDULE_SECONDS = 20
WAITING_SECONDS = 1
LOG_LINES = 500
STALL_SECONDS = 60  # past the max duration: the engine did not respond

_live: Live | None = None  # one run at a time, across the whole app
_watcher: Future[None] | None = None
_fired: dict[str, str] = {}  # script -> the minute the cron fired
_seen: set[str] = set()  # incoming calls already seen by the trigger
_registered: set[str] = (
    set()
)  # registered accounts: the Registration trigger fires once per registration
_waiting: list[tuple[float, str, str, int]] = []  # (time, script, reason, chain) waiting its turn


def running() -> bool:
    return _live is not None


def title(script: Script, index: int) -> str:
    step = script.steps[index]
    return f'#{step.label}' if step.label else KINDS[step.kind].label


class RunMixin(ScriptsData):
    # ------------------------------------------------------------ request to run

    def request_run(self, script_id: str) -> None:
        """The Run button (list, editor, Home): asks for the inputs, if any."""
        script = self.find(script_id)
        if script is None or not self._can_start(script):
            return
        if not script.inputs:
            self._start(script, {}, 'manual')
            return
        last = dict(dict(self.remembered).get(script.id, ()))
        self.answers = tuple((a.name, last.get(a.name, a.default)) for a in script.inputs)
        self.ask_id, self.ask_error, self.dialog = script.id, '', 'ask'

    def set_answer(self, name: str, value: object) -> None:
        self.answers = tuple((k, str(value) if k == name else v) for k, v in self.answers)

    def toggle_answer(self, where: tuple[str, str], on: bool) -> None:
        """Accounts: checks or unchecks an account in the input list."""
        name, account = where
        current = split_list(dict(self.answers).get(name, ''))
        chosen = [a for a in current if a != account] + ([account] if on else [])
        self.set_answer(name, ', '.join(chosen))

    def confirm_ask(self) -> None:
        script = self.find(self.ask_id)
        if script is None:
            self.dialog = ''
            return
        try:
            variables = resolve_inputs(script.inputs, dict(self.answers))
        except ValueError as exc:
            self.ask_error = str(exc)
            return
        others = tuple(r for r in self.remembered if r[0] != script.id)
        self.remembered = (*others, (script.id, self.answers))
        self.dialog = ''
        if self._can_start(script):
            self._start(script, variables, 'manual')

    def _can_start(self, script: Script) -> bool:
        if _live is not None:
            toast(t('A run is already in progress'), tone='warning')
            return False
        self.load_accounts()
        problems = validate(script, self.account_ids())
        if problems:
            if self.work is not None and script.id == self.work.id:
                self.problems = problems
            toast(
                t(
                    '{name}: fix {count} problems before running',
                    name=script.name,
                    count=len(problems),
                ),
                description=str(problems[0]),
                tone='warning',
            )
            return False
        return True

    # ------------------------------------------------------------ run and follow

    def _start(
        self, script: Script, variables: dict[str, str], trigger: str, ref: str = '', chain: int = 0
    ) -> None:
        global _live
        db = rt().store.db
        patterns, account = store.destinations(db), script.account or outgoing_account()
        live = Live(
            script,
            prefs=prefs_mod.load(rt().store),
            chain=chain,
            mark=lambda ref: rt().engine.mark_script(ref, script.id),
        )
        live.future = rt().engine.run(
            lambda engine: execute(engine.phone, script, patterns, live, variables, account, ref)
        )
        _live = live
        steps = tuple(StepView(i, title(script, i)) for i in range(len(script.steps)))
        self.last = RunRecord(script.id, script.name, live.started, steps=steps, trigger=trigger)
        self.shown_run = 0
        every(DRAIN_SECONDS, RunMixin.drain)

    def cancel(self) -> None:
        if _live is not None:
            _live.cancel()

    def drain(self) -> None:
        """Drains the run notes (own timer and each engine event)."""
        live = _live
        if live is None or self.last is None:
            stop_every(RunMixin.drain)
            return
        final = None
        while True:
            try:
                note = live.notes.get_nowait()
            except queue.Empty:
                break
            if isinstance(note, CallRow):
                self._row(note)
                continue
            self._note(note)
            final = note if note.index < 0 and note.status in {'passed', 'failed'} else final
        self._finish(live, final or _broken(live))

    def _row(self, row: CallRow) -> None:
        last = self.last
        if last is not None:
            calls = tuple(c for c in last.calls if c.n != row.n)
            self.last = replace(last, calls=tuple(sorted((*calls, row), key=lambda c: c.n)))

    def _note(self, note: Note) -> None:
        last = self.last
        if last is None:
            return
        where = t('Step {n}', n=note.index + 1) if note.index >= 0 else t('Run', ctx='noun')
        line = f'{time.strftime("%H:%M:%S")} {where}: {note.text}'
        steps = last.steps
        if note.status == 'reset':
            steps = tuple(replace(s, status='pending', detail='', seconds=None) for s in steps)
        elif 0 <= note.index < len(steps) and note.status != 'info':
            seconds = note.seconds if note.status != 'running' else None
            steps = tuple(
                replace(s, status=note.status, detail=note.text, seconds=seconds,
                        iteration=note.iteration)
                if s.index == note.index else s
                for s in steps
            )  # fmt: skip
        self.last = replace(last, steps=steps, log=(*last.log[-LOG_LINES + 1 :], line))

    def _finish(self, live: Live, final: Note | None) -> None:
        global _live
        if final is None or self.last is None:
            return
        _live = None
        stop_every(RunMixin.drain)
        ok = final.status == 'passed'
        steps = tuple(
            replace(s, status='skipped') if s.status in {'pending', 'running'} else s
            for s in self.last.steps
        )
        record = replace(
            self.last,
            ok=ok,
            reason=final.text,
            steps=steps,
            duration=final.seconds or time.time() - live.started,
        )
        db = rt().store.db
        self.last = replace(record, id=store.add_run(db, record))
        self.runs = store.runs(db)
        toast(
            t('{name}: passed', name=record.name) if ok else t('{name}: failed', name=record.name),
            description=record.reason,
            tone='success' if ok else 'destructive',
        )
        self._follow(live, ok)

    # ------------------------------------------------------------ automatic triggers

    @override
    def arm(self) -> None:
        """Turns on the clock (interval, cron) and the listener (incoming call) of the active
        scripts."""
        global _watcher
        modes = {s.mode for s in self.scripts if s.active}
        if modes & {'interval', 'cron'}:
            every(SCHEDULE_SECONDS, RunMixin.schedule_tick)
        else:
            stop_every(RunMixin.schedule_tick)
        if _watcher is not None:
            _watcher.cancel()
            _watcher = None
        if 'incoming' in modes:
            self.load_accounts()
            accounts = tuple(self.account_ids())
            _watcher = rt().engine.run(lambda engine: watch.watch(engine, accounts))

    def schedule_tick(self) -> None:
        """Runs the first active interval or cron script that is due."""
        if _live is not None:
            return
        now = datetime.now()
        for script in self.scripts:
            if script.active and self._due(script, now):
                self._automatic(script, script.mode)
                return

    def _due(self, script: Script, now: datetime) -> bool:
        trigger = script.trigger
        if script.mode == 'interval':
            minutes = float(trigger.get('every') or 15)
            last = store.last_started(rt().store.db, script.id)
            return last is None or now.timestamp() - last >= minutes * 60
        if script.mode != 'cron':
            return False
        minute = now.strftime('%Y%m%d%H%M')
        try:
            hit = cron_matches(trigger.get('cron'), now) and _fired.get(script.id) != minute
        except ValueError:
            return False
        if hit:
            _fired[script.id] = minute
        return hit

    def on_incoming(self, call: CallInfo) -> None:
        """A call arriving: runs the first active script whose trigger picks it."""
        if not call.incoming or call.state != 'INCOMING' or call.ref in _seen:
            return
        _seen.add(call.ref)
        matches = [
            s
            for s in self.scripts
            if s.active
            and s.mode == 'incoming'
            and incoming_matches(s.trigger, call.account_id, call.remote)
        ]
        if matches:
            self._automatic(matches[0], 'chamada recebida', call.ref)

    def on_registration(self, event: RegistrationChanged) -> None:
        """The Registration trigger: once when the account registers, not at each renewal."""
        if not event.active:
            _registered.discard(event.account_id)
            return
        if event.account_id in _registered:
            return
        _registered.add(event.account_id)
        for script in self.scripts:
            if (
                script.active
                and script.mode == 'registered'
                and script.trigger.get('on_account') in {'', event.account_id}
            ):
                self._queue(script, 0, t('account registered'))

    def forget_registrations(self, account_id: str = '') -> None:
        """The engine or account reopened: the next registration fires the trigger again."""
        if account_id:
            _registered.discard(account_id)
        else:
            _registered.clear()

    def on_open(self) -> None:
        """The After trigger with no script: after Sonare opens."""
        for script in self.scripts:
            trigger = script.trigger
            if script.active and script.mode == 'after' and not trigger.get('after').strip():
                self._queue(script, _delay(trigger.get('delay')), t('Sonare start'))

    def _follow(self, live: Live, ok: bool) -> None:
        """Schedules the "After" scripts that were waiting for this one to end."""
        for script in self.scripts:
            if not (script.active and script.mode == 'after'):
                continue
            if not after_matches(script.trigger, live.script, ok):
                continue
            if live.chain >= MAX_CHAIN:
                toast(
                    t('{name}: did not run', name=script.name),
                    description=t('Too many chained scripts: an After loop?'),
                    tone='warning',
                )
                continue
            why = t('after {name}', name=live.script.name)
            self._queue(script, _delay(script.trigger.get('delay')), why, live.chain + 1)

    def _queue(self, script: Script, delay: float, why: str, chain: int = 0) -> None:
        if all(w[1] != script.id for w in _waiting):
            _waiting.append((time.monotonic() + delay, script.id, why, chain))
            every(WAITING_SECONDS, RunMixin.waiting_tick)

    def waiting_tick(self) -> None:
        """Runs, one at a time, what is past due and was waiting for the run in progress."""
        due = next((w for w in _waiting if w[0] <= time.monotonic()), None)
        if due is not None and _live is None:
            _waiting.remove(due)
            script = self.stored(due[1])
            if script is not None and script.active:
                self._automatic(script, due[2], chain=due[3])
        if not _waiting:
            stop_every(RunMixin.waiting_tick)

    def _automatic(self, script: Script, trigger: str, ref: str = '', chain: int = 0) -> None:
        if _live is not None:
            toast(
                t('{name}: did not run', name=script.name),
                description=t('A run is already in progress.'),
            )
            return
        self.load_accounts()
        reasons = [str(p) for p in validate(script, self.account_ids())]
        try:
            variables = resolve_inputs(script.inputs, {})
        except ValueError as exc:
            reasons.append(str(exc))
            variables = {}
        if reasons:
            self._disarm(script, reasons[0])
            return
        self._start(script, variables, trigger, ref, chain)

    def _disarm(self, script: Script, reason: str) -> None:
        fixed = replace(script, active=False)
        store.save(rt().store.db, fixed)
        self.scripts = tuple(fixed if s.id == fixed.id else s for s in self.scripts)
        toast(
            t('{name}: trigger turned off', name=script.name),
            description=reason,
            tone='warning',
        )
        self.arm()


def _delay(text: str) -> float:
    try:
        return max(0.0, float(text.replace(',', '.')))
    except ValueError:
        return 0.0  # still has ${var}: the run checks the real value


def _broken(live: Live) -> Note | None:
    """The final note that never arrived: internal error or engine stopped."""
    future = live.future
    if future is not None and future.done() and not future.cancelled():
        error = future.exception()
        if error is not None:
            text = t('Internal error: {kind}: {error}', kind=type(error).__name__, error=error)
            return Note(-1, 'failed', text)
    if time.time() - live.started > live.script.max_seconds + STALL_SECONDS:
        return Note(-1, 'failed', t('The engine did not respond'))
    return None
