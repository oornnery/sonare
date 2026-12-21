"""The operations panel: history and account numbers, with a period and chosen widgets."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import (
    BarChart,
    Card,
    Column,
    Empty,
    Grid,
    LineChart,
    PieChart,
    Popover,
    Row,
    Spacer,
    Stat,
    Switch,
    Text,
    ToggleGroup,
)

from sonare.fmt import measured, party
from sonare.i18n import t
from sonare.tools import codes, metrics
from sonare.tools.state import PERIODS, WIDGETS, ToolsState

if TYPE_CHECKING:
    from sonare.state import Sonare
    from sonare.telephony.models import CallRecord
    from sonare.tools.metrics import Summary

RECENT = 6
NO_MOS = t('No MOS sample in the period.')


def dashboard(s: Sonare):
    ts = s.tools
    records = metrics.in_period(s.history, ts.period, time.time())
    summary = metrics.summarize(records)
    with Row(gap=2, align='center'):
        yield ToggleGroup(
            ToolsState.period, list(PERIODS.items()), required=True,
            on_change=ToolsState.set_period, key='period',
        )  # fmt: skip
        yield Spacer()
        with Popover(
            trigger_text=t('Widgets'), trigger_icon='layout-grid', size='sm', align='end',
            key='widgets',
        ), Column(gap=2):  # fmt: skip
            for name, title in WIDGETS.items():
                yield Switch(
                    name in ts.widgets, title, on_change=ToolsState.toggle_widget, value=name,
                    key=f'widget-{name}',
                )  # fmt: skip
    if not ts.widgets:
        yield Empty(icon='layout-grid', title=t('No widget on'), description=t('Use "Widgets".'))
        return
    if 'status' in ts.widgets:
        yield status(s, summary)
    if 'quality' in ts.widgets:
        yield quality(summary)
    charts = [CHARTS[name](summary) for name in CHARTS if name in ts.widgets]
    if charts:
        with Grid(cols=2, gap=3):
            yield from charts
    if 'recent' in ts.widgets:
        yield recent(records)


def status(s: Sonare, summary: Summary):
    registered = sum(v.status == 'registered' for v in s.accounts)
    failed = sum(v.status == 'failed' for v in s.accounts)
    with Grid(cols=4, gap=3, key='w-status'):
        yield Stat(
            t('Registered accounts'), registered, dot='success' if registered else None, size='sm'
        )
        yield Stat(
            t('Accounts with failure'), failed, dot='destructive' if failed else None, size='sm'
        )
        yield Stat(t('Active calls'), len(s.calls), size='sm')
        yield Stat(t('Calls in the period'), summary.total, size='sm')


def quality(summary: Summary):
    rate = summary.success_rate
    with Grid(cols=3, gap=3, key='w-quality'):
        yield Stat(
            t('Success rate'), measured(rate, '%', 0),
            delta=t(
                '{answered} of {total} outgoing answered',
                answered=summary.answered_outgoing,
                total=summary.outgoing,
            ),
            size='sm',
        )  # fmt: skip
        yield Stat(t('Average time to answer'), measured(summary.answer_time, ' s'), size='sm')
        yield Stat(t('Average MOS'), measured(summary.mos, digits=2), size='sm')


def codes_chart(summary: Summary):
    with Card(pad=3, title=t('Final SIP codes'), key='w-codes'):
        if not summary.codes:
            yield Text(t('No calls in the period.'), size='sm', muted=True)
            return
        data = [
            (f'{c} {codes.describe(int(c))}' if c.isdigit() else c, n) for c, n in summary.codes
        ]
        yield PieChart(data, donut=True, legend=True, center=(str(summary.total), t('calls')))


def mos_day_chart(summary: Summary):
    with Card(pad=3, title=t('MOS by day'), key='w-mos_day'):
        if not summary.mos_by_day:
            yield Text(NO_MOS, size='sm', muted=True)
            return
        days = [f'{day[8:]}/{day[5:7]}' for day, _ in summary.mos_by_day]
        yield LineChart({'MOS': [round(v, 2) for _, v in summary.mos_by_day]}, labels=days)


def _mos_bars(title: str, key: str, items: tuple[tuple[str, float], ...]):
    with Card(pad=3, title=title, key=key):
        if not items:
            yield Text(NO_MOS, size='sm', muted=True)
            return
        yield BarChart([(f'{name} ({v:.2f})', round(v, 2)) for name, v in items], horizontal=True)


def mos_account_chart(summary: Summary):
    yield from _mos_bars(t('MOS by account'), 'w-mos_account', summary.mos_by_account)


def mos_target_chart(summary: Summary):
    yield from _mos_bars(t('MOS by destination'), 'w-mos_target', summary.mos_by_target)


CHARTS = {
    'codes': codes_chart,
    'mos_day': mos_day_chart,
    'mos_account': mos_account_chart,
    'mos_target': mos_target_chart,
}


def recent(records: tuple[CallRecord, ...]):
    with Card(pad=3, title=t('Recent calls'), key='w-recent'):
        if not records:
            yield Text(t('No calls in the period.'), size='sm', muted=True)
            return
        for r in records[:RECENT]:
            when = time.strftime('%d/%m %H:%M', time.localtime(r.started_at))
            outcome = f'{r.code} {r.reason}' if r.code is not None else metrics.NO_ANSWER
            with Row(gap=3, align='center', key=f'recent-{r.id}'):
                yield Text(party(r.remote), weight='medium', truncate=True, grow=True)
                yield Text(f'{when} · {outcome} · MOS {measured(r.mos, digits=2)}', size='xs')
