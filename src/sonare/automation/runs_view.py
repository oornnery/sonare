"""The run bar and panel (steps, calls, Summary) and the charts dialog."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import (
    BarChart,
    Button,
    Column,
    Dialog,
    Grid,
    Html,
    Item,
    LineChart,
    Progress,
    Row,
    Stat,
    Table,
    TableColumn,
    Tabs,
    Text,
)

from sonare.automation import summary as sm
from sonare.automation.flow import STATUS_LABEL, badge
from sonare.automation.running import running
from sonare.automation.runs_compare import compare_panel
from sonare.automation.state import AutomationState
from sonare.fmt import ms, num, pct, secs
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable

    from ardor.components.content import Tone

    from sonare.automation.model import Script
    from sonare.automation.store import RunRecord

S = AutomationState
RUN_TABS = [
    ('steps', t('Steps')),
    ('calls', t('Calls')),
    ('summary', t('Summary')),
    ('compare', t('Compare')),
]
ROW_PX = 32
STATUS_TONE: dict[str, Tone] = {'passed': 'success', 'failed': 'destructive', 'running': 'info'}
METRICS: dict[str, tuple[str, Callable[[float | None], str]]] = {}


def with_max(text: str, top: str) -> str:
    return t('{text} · max {top}', text=text, top=top)


def avg_max(avg: float | None, top: float | None, fmt: Callable[[float | None], str]) -> str:
    return '—' if avg is None else with_max(fmt(avg), fmt(top))


METRICS.update(
    {
        'mos_avg': (t('Average MOS'), num),
        'rate': (t('Answered'), pct),
        'pdd_avg': (t('Average PDD'), secs),
        'jitter_avg': (t('Average jitter'), ms),
        'loss_avg': (t('Average loss'), pct),
        'rtt_avg': (t('Average RTT'), ms),
    }
)


def shown(a: AutomationState, sc: Script) -> RunRecord | None:
    if a.shown_run:
        return next((r for r in a.runs if r.id == a.shown_run), None)
    return a.last_run(sc.id)


def when(run: RunRecord) -> str:
    return time.strftime('%H:%M', time.localtime(run.started_at))


def duration(run: RunRecord) -> str:
    seconds = run.duration if run.duration is not None else time.time() - run.started_at
    return secs(seconds)


# ---------------------------------------------------------------- bar


def run_bar(a: AutomationState, sc: Script):
    run = shown(a, sc)
    with Column(gap=2, cls='scr-runbar', key='scr-runbar'):
        with Row(gap=3, align='center'):
            yield Button(
                icon='chevron-down' if a.panel_open else 'chevron-up',
                variant='ghost',
                size='sm',
                tooltip=t('Show or hide the run'),
                on_click=S.toggle_panel,
                key='scr-panel',
            )
            yield Text(t('Run', ctx='noun'), weight='semibold')
            if run is None:
                yield Text(t('Run the script or pick a run'), size='sm', muted=True)
            else:
                yield from run_head(run)
        if a.panel_open:
            yield from run_panel(a, sc, run)


def run_head(run: RunRecord):
    done = sum(s.status not in {'pending', 'running'} for s in run.steps)
    total = len(run.steps)
    yield Html(badge(run.status))
    line = ' · '.join(x for x in (when(run), run.trigger, run.reason) if x)
    yield Text(line, size='sm', muted=True, truncate=True, grow=True)
    yield Progress(done, max=max(total, 1), width='130px')
    yield Text(f'{done}/{total} · {duration(run)}', size='xs', mono=True, muted=True)
    if run.ok is None and running():
        yield Button(
            t('Stop'),
            icon='square',
            variant='destructive',
            size='sm',
            on_click=S.cancel,
            key='scr-stop',
        )


def run_panel(a: AutomationState, sc: Script, run: RunRecord | None):
    mine = [r for r in a.runs if r.scenario_id == sc.id]
    if a.last is not None and a.last.scenario_id == sc.id and a.last.ok is None:
        mine.insert(0, a.last)
    with Row(gap=4, align='start', height='280px'):
        with Column(gap=1, width='230px', height='100%', cls='scr-run-list'):
            yield Text(t('Runs of this script'), size='xs', muted=True)
            if not mine:
                yield Text(t('Has not run yet.'), size='sm', muted=True)
            for r in mine[:30]:
                done = sum(c.status == 'passed' for c in r.calls)
                calls = t(' · {done}/{total} calls', done=done, total=len(r.calls))
                yield Item(
                    title=time.strftime('%d/%m %H:%M:%S', time.localtime(r.started_at)),
                    description=f'{STATUS_LABEL.get(r.status, r.status)}'
                    f'{calls if r.calls else ""} · {r.trigger}',
                    icon='loader' if r.ok is None else 'circle-check' if r.ok else 'circle-x',
                    size='sm',
                    variant='muted' if run is not None and r.id == run.id else 'default',
                    on_click=S.show_run,
                    value=r.id,
                    key=f'run-{r.id}',
                )
        with Column(gap=2, grow=True, height='100%', cls='scr-run-detail'):
            yield Tabs(value=S.run_tab, tabs=RUN_TABS, variant='line', key='scr-run-tabs')
            if run is None:
                yield Text(t('No run selected.'), size='sm', muted=True)
            elif a.run_tab == 'calls':
                yield calls_table(run)
            elif a.run_tab == 'summary':
                yield from summary_panel(run, full=False)
            elif a.run_tab == 'compare':
                yield from compare_panel(a, run)
            else:
                yield steps_table(run)


def _status(label: str) -> TableColumn:
    return TableColumn(
        'status', label, width='7rem', format=lambda v: STATUS_LABEL.get(v, v), badge=STATUS_TONE
    )


def steps_table(run: RunRecord) -> Table:
    rows = [
        (
            s.index + 1,
            s.label + (t('  (iteration {n})', n=s.iteration) if s.iteration else ''),
            s.status,
            s.detail,
            secs(s.seconds) if s.seconds is not None else '',
        )
        for s in run.steps
    ]
    columns = [
        TableColumn('n', '#', width='3rem'),
        TableColumn('step', t('Step'), width='12rem'),
        _status(t('Status')),
        TableColumn('detail', t('Detail')),
        TableColumn('time', t('Time'), width='6rem', align='right'),
    ]
    return Table(rows, columns, row_height=ROW_PX, fit=True, key='scr-steps')


def calls_table(run: RunRecord):
    if not run.calls:
        return Text(t('No calls in this run.'), size='sm', muted=True)
    rows = [
        (
            c.n,
            c.number,
            c.status,
            f'{c.code or ""} {c.reason}'.strip() or '—',
            c.amd or '—',
            c.dtmf or '—',
            num(c.mos),
            secs(c.seconds),
        )
        for c in run.calls
    ]
    columns = [
        TableColumn('n', '#', width='3rem'),
        TableColumn('number', t('Destination')),
        _status(t('Result')),
        TableColumn('sip', 'SIP'),
        TableColumn('amd', 'AMD', width='6rem'),
        TableColumn('dtmf', 'DTMF', width='6rem'),
        TableColumn('mos', 'MOS', width='5rem', align='right'),
        TableColumn('duration', t('Duration'), width='6rem', align='right'),
    ]
    return Table(rows, columns, row_height=ROW_PX, fit=True, key='scr-calls')


# ---------------------------------------------------------------- Summary


def summary_panel(run: RunRecord, *, full: bool):
    if run.ok is None:
        yield Text(t('The summary appears when the run ends.'), size='sm', muted=True)
        return
    if not run.calls:
        yield Text(t('No calls in this run.'), size='sm', muted=True)
        return
    total = sm.total(run.calls)
    with Grid(cols=5, gap=2):
        yield Stat(t('Calls'), total.calls, size='sm')
        yield Stat(
            t('Answered'),
            f'{total.answered} · {pct(total.rate)}',
            size='sm',
            dot='success' if total.rate >= 95 else 'warning' if total.rate >= 80 else 'destructive',
        )
        yield Stat(t('Average MOS'), num(total.mos_avg), size='sm')
        yield Stat(t('Minimum MOS'), num(total.mos_min), size='sm')
        yield _peak('Jitter', total.jitter_avg, total.jitter_max, ms)
        yield _peak(t('Loss'), total.loss_avg, total.loss_max, pct)
        yield _peak('RTT', total.rtt_avg, total.rtt_max, ms)
        yield Stat(t('Average PDD'), secs(total.pdd_avg), size='sm')
        yield Stat(t('To answer'), secs(total.answer_avg), size='sm')
        yield Stat(t('On the line'), secs(total.seconds_avg), size='sm')
    yield numbers_table(run)
    with Row(gap=2):
        if not full:
            yield Button(
                t('View charts'),
                icon='chart-column',
                variant='outline',
                size='sm',
                on_click=S.show_dialog,
                value='summary',
                key='scr-charts',
            )
        yield Button(
            t('Export CSV'),
            icon='download',
            variant='ghost',
            size='sm',
            tooltip=t('One line per call, with the metrics'),
            on_click=S.ask_csv,
            value=run.id,
            disabled=not run.id,
            key='scr-csv',
        )


def _peak(label: str, avg: float | None, top: float | None, fmt: Callable[[float | None], str]):
    """The average highlighted; the peak in the label (the card is narrow)."""
    return Stat(label if top is None else with_max(label, fmt(top)), fmt(avg), size='sm')


def numbers_table(run: RunRecord) -> Table:
    columns = [
        TableColumn('number', t('Number'), width='11rem'),
        *(
            TableColumn(name, label, width=width, align='right')
            for name, label, width in (
                ('calls', t('Calls'), '6rem'),
                ('answered', t('Answered'), '8rem'),
                ('sip', 'SIP', '8rem'),
                ('mos', t('MOS avg.'), '7rem'),
                ('mos_min', t('MOS min.'), '7rem'),
                ('jitter', 'Jitter', '11rem'),
                ('loss', t('Loss'), '10rem'),
                ('rtt', 'RTT', '11rem'),
                ('pdd', 'PDD', '5rem'),
                ('answer', t('To answer'), '7rem'),
                ('line', t('On the line'), '7rem'),
            )
        ),
    ]
    rows = [
        (
            g.number or '—',
            g.calls,
            f'{g.answered} · {pct(g.rate)}',
            '  '.join(f'{c}\N{MULTIPLICATION SIGN}{k}' for c, k in g.codes),
            num(g.mos_avg),
            num(g.mos_min),
            avg_max(g.jitter_avg, g.jitter_max, ms),
            avg_max(g.loss_avg, g.loss_max, pct),
            avg_max(g.rtt_avg, g.rtt_max, ms),
            secs(g.pdd_avg),
            secs(g.answer_avg),
            secs(g.seconds_avg),
        )
        for g in sm.by_number(run.calls)
    ]
    return Table(rows, columns, row_height=ROW_PX, fit=True, key='scr-numbers')


def summary_dialog(a: AutomationState, sc: Script):
    run = shown(a, sc)
    if run is None:
        return
    stamp = time.strftime('%d/%m/%Y %H:%M:%S', time.localtime(run.started_at))
    with Dialog(
        open=True,
        on_change=S.close_dialog,
        title=t('{name} · Summary', name=sc.name),
        description=stamp,
        size='xl',
        key='scr-summary',
    ):
        yield from summary_panel(run, full=True)
        if run.calls:
            yield from charts(a, run)


def charts(a: AutomationState, run: RunRecord):
    groups = sm.by_number(run.calls)
    label, _ = METRICS.get(a.metric, METRICS['mos_avg'])
    metric = a.metric if a.metric in METRICS else 'mos_avg'
    with Grid(cols=2, gap=4):
        with Column(gap=2):
            yield Tabs(
                value=S.metric, tabs=[(k, v[0]) for k, v in METRICS.items()], key='scr-metric'
            )
            yield Text(t('{label} per number', label=label), size='sm', weight='medium')
            values = [(g.number or '—', getattr(g, metric)) for g in groups]
            measured = [(n, round(v, 3)) for n, v in values if v is not None]
            if measured:
                yield BarChart(measured, label=t('{label} per number', label=label))
            else:
                yield Text(t('Not measured for any number.'), size='sm', muted=True)
        with Column(gap=2):
            answered = [c for c in run.calls if c.answered and c.mos is not None]
            yield Text(
                t('MOS of each call, in order (answered only)'),
                size='sm',
                weight='medium',
            )
            if answered:
                yield LineChart(
                    {'MOS': [round(c.mos or 0, 2) for c in answered]},
                    labels=[f'#{c.n}' for c in answered],
                )
            else:
                yield Text(t('No call with measured MOS.'), size='sm', muted=True)
    yield Text(t('SIP codes'), size='sm', weight='medium')
    yield BarChart(list(sm.codes(list(run.calls))), horizontal=True, label=t('SIP codes'))
