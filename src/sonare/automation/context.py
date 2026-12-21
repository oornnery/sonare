"""The state of a run in the engine loop: the whole run (`Run`) and each branch (`Ctx`)."""

from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from simple_phone import Call, PhoneError

from sonare.automation.model import MAX_JUMPS, allowed
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable

    from sonare.automation.model import Script, Step
    from sonare.automation.runner import Live
    from sonare.automation.summary import CallRow

HANGUP_TIMEOUT_S = 10
__all__ = ['MAX_JUMPS', 'Ctx', 'Note', 'Pace', 'Run', 'StepError']


class StepError(Exception):
    pass


@dataclass(frozen=True)
class Note:
    """A progress step. `index=-1` is the whole run; `status='reset'` starts over (a
    repeat after a failure)."""

    index: int
    status: str  # running, passed, failed, skipped, info, reset
    text: str
    seconds: float | None = None
    iteration: int = 0


@dataclass
class Run:
    """The whole run: limits, open calls, Summary rows."""

    phone_of: Callable[[str], Any]
    script: Script
    patterns: tuple[str, ...]
    live: Live
    account: str  # the default account, resolved on the UI thread
    steps: tuple[Step, ...]  # only the enabled ones
    origin: tuple[int, ...]  # each one's index in the script
    ends: dict[int, int]
    opened: list[Any] = field(default_factory=list)
    rows: list[CallRow] = field(default_factory=list)
    amd: dict[str, tuple[Any, bool]] = field(default_factory=dict)  # account -> (phone, before)
    count: int = 0
    jumps: int = 0
    passed: int = 0

    def note(self, index: int, status: str, text: str, seconds: float | None = None,
             iteration: int = 0) -> None:  # fmt: skip
        where = self.origin[index] if index >= 0 else index
        self.live.notes.put(Note(where, status, text, seconds, iteration))

    def phone(self, account_id: str) -> Any:
        try:
            return self.phone_of(account_id)
        except LookupError:
            raise StepError(t('account {id} is not open in the engine', id=account_id)) from None

    def destination(self, target: str) -> str:
        if not self.patterns:
            raise StepError(t('no authorized destination: add one in "Authorized destinations"'))
        if not allowed(self.patterns, target):
            raise StepError(t('destination outside the authorized list: {target}', target=target))
        return target

    def take_slot(self) -> None:
        if self.count >= self.script.max_calls:
            raise StepError(t('call limit of {max} per run reached', max=self.script.max_calls))
        self.count += 1

    def add_row(self, row: CallRow) -> int:
        self.rows.append(row)
        self.live.notes.put(row)
        return len(self.rows) - 1

    def update_row(self, index: int, **changes: Any) -> None:
        self.rows[index] = replace(self.rows[index], **changes)
        self.live.notes.put(self.rows[index])

    async def hangup_all(self) -> None:
        for call in self.opened:
            if call.report is None:
                try:
                    await asyncio.wait_for(call.hangup(), HANGUP_TIMEOUT_S)
                except (PhoneError, TimeoutError) as exc:
                    self.note(
                        -1,
                        'info',
                        t('Could not hang up a call: {error}', error=exc),
                    )

    async def cleanup(self) -> None:
        await self.hangup_all()
        for phone, before in self.amd.values():
            with contextlib.suppress(PhoneError):
                await phone.configure(amd=before)
        self.amd.clear()
        for index, row in enumerate(self.rows):
            if row.status == 'running':
                self.update_row(index, status='failed')


@dataclass
class Ctx:
    """A branch of the run: the current variables, number and call."""

    run: Run
    vars: dict[str, str]
    number: str = ''
    numbers: tuple[str, ...] = ()
    call: Any = None
    row: int = -1
    account: str = ''
    goto: str | None = None
    iteration: int = 0
    failed: bool = False

    def fork(self) -> Ctx:
        """A parallel turn: the same variables, without the parent branch call."""
        return Ctx(self.run, dict(self.vars), self.number, self.numbers, account=self.account,
                   iteration=self.iteration)  # fmt: skip

    def need_call(self, label: str) -> Any:
        if self.call is None:
            raise StepError(t('{label}: no open call', label=label))
        return self.call

    async def hangup(self) -> None:
        """Hangs up the branch call (if still alive) and closes its Summary row."""
        call, self.call = self.call, None
        report = None if call is None else call.report
        if call is not None and report is None:
            with contextlib.suppress(PhoneError, TimeoutError):
                report = await asyncio.wait_for(call.hangup(), HANGUP_TIMEOUT_S)
        self.finish_row(call, report)

    def finish_row(self, call: Any, report: Any) -> None:
        if self.row < 0:
            return
        index, self.row = self.row, -1
        row = self.run.rows[index]
        changes = metrics(call, report, row.started) if call is not None else {}
        status = 'failed' if self.failed else 'passed'
        self.run.update_row(index, status=row.status if row.status != 'running' else status,
                            **changes)  # fmt: skip


def metrics(call: Any, report: Any, dialed_at: float) -> dict[str, Any]:
    """What the call report measured (anything missing stays `None`)."""
    timeline = getattr(call, 'timeline', [])
    early = [e.at for e in timeline if isinstance(e, Call.StateChanged) and e.state == 'EARLY']
    moses = [e.stats.mos for e in timeline if isinstance(e, Call.Stats) and e.stats.mos is not None]
    out: dict[str, Any] = {'dtmf': _dtmf(call)}
    if early:
        out['pdd'] = round(early[0] - dialed_at, 3)
    if report is None:
        return out
    stats = report.stats
    out.update(
        code=report.code,
        reason=report.reason or '',
        seconds=report.connected_seconds or 0.0,
        answer=report.answer_time_seconds,
    )
    if report.amd is not None:
        out['amd'] = report.amd.result
    if stats is not None:
        measured = stats.rx_packets + stats.rx_lost > 0
        out.update(mos=stats.mos, jitter=stats.jitter_ms, rtt=stats.rtt_ms)
        out['loss'] = stats.rx_loss_percent if measured else None
        out['mos_min'] = min([*moses, stats.mos]) if stats.mos is not None else None
    return out


def _dtmf(call: Any) -> str:
    sent, got = getattr(call, 'dtmf_sent', ''), getattr(call, 'dtmf_received', '')
    return '  '.join(x for x in (f'→{sent}' if sent else '', f'←{got}' if got else '') if x)


class Pace:
    """At most `cps` starts per second (0: no limit)."""

    def __init__(self, cps: float) -> None:
        self.cps, self.last = cps, 0.0
        self.lock = asyncio.Lock()

    async def wait(self) -> None:
        if not self.cps:
            return
        async with self.lock:
            delay = self.last + 1 / self.cps - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self.last = time.monotonic()
