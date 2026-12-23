"""Two runs of the same script side by side: the result, the metrics and the steps that differ."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import Select, Text

from sonare.automation import summary as sm
from sonare.automation.flow import STATUS_LABEL
from sonare.automation.state import AutomationState
from sonare.diagnostics.compare import DIFFERENT, Row, table
from sonare.fmt import ms, num, pct, secs
from sonare.i18n import t

if TYPE_CHECKING:
    from sonare.automation.store import RunRecord, StepView


def _status(value: str) -> str:
    return STATUS_LABEL.get(value, value)


def _step(step: StepView | None) -> str:
    if step is None:
        return '—'
    return ' · '.join(x for x in (_status(step.status), step.detail) if x)


def rows(run: RunRecord, other: RunRecord) -> list[Row]:
    a, b = sm.total(run.calls), sm.total(other.calls)
    found = [
        Row(t('Result'), _status(run.status), _status(other.status)),
        Row(t('Reason'), run.reason or '—', other.reason or '—'),
        Row(t('Duration'), secs(run.duration), secs(other.duration)),
        Row(t('Calls'), str(a.calls), str(b.calls)),
    ]
    if a.calls or b.calls:
        found += [
            Row(t('Answered'), pct(a.rate), pct(b.rate)),
            Row(t('Average MOS'), num(a.mos_avg), num(b.mos_avg)),
            Row(t('Average jitter'), ms(a.jitter_avg), ms(b.jitter_avg)),
            Row(t('Average loss'), pct(a.loss_avg), pct(b.loss_avg)),
            Row(t('Average RTT'), ms(a.rtt_avg), ms(b.rtt_avg)),
            Row(t('Average PDD'), secs(a.pdd_avg), secs(b.pdd_avg)),
            Row(t('To answer'), secs(a.answer_avg), secs(b.answer_avg)),
        ]
    return found + steps(run, other)


def steps(run: RunRecord, other: RunRecord) -> list[Row]:
    """Only the steps that differ. A step is the same one by position and iteration."""
    here = {(s.index, s.iteration): s for s in run.steps}
    there = {(s.index, s.iteration): s for s in other.steps}
    found = []
    for key in sorted(here.keys() | there.keys()):
        one, two = here.get(key), there.get(key)
        named = one or two
        label = f'{key[0] + 1}. {named.label if named else ""}'
        if key[1]:
            label += t('  (iteration {n})', n=key[1])
        row = Row(label, _step(one), _step(two))
        if row.same == DIFFERENT:
            found.append(row)
    return found


def compare_panel(a: AutomationState, run: RunRecord):
    others = [
        r
        for r in a.runs
        if r.scenario_id == run.scenario_id and r.id != run.id and r.ok is not None
    ]
    if run.ok is None:
        yield Text(t('The comparison appears when the run ends.'), size='sm', muted=True)
        return
    if not others:
        yield Text(t('Run this script again to compare.'), size='sm', muted=True)
        return
    yield Select(
        str(a.other_run) if a.other_run else '',
        [(str(r.id), f'{_stamp(r)} · {_status(r.status)}') for r in others],
        placeholder=t('Choose a run to compare with'),
        on_change=AutomationState.compare_run,
        key='scr-compare-with',
    )
    other = next((r for r in others if r.id == a.other_run), None)
    if other is not None:
        yield table(rows(run, other), t('This run'), t('The other run'), 'scr-compare')


def _stamp(run: RunRecord) -> str:
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(run.started_at))
