"""History: the list on the left and, on the right, the chosen call (in progress or ended)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import (
    Badge,
    Button,
    Card,
    DatePicker,
    Element,
    Empty,
    Input,
    Item,
    Popover,
    Row,
    Scroll,
    Select,
    Spacer,
    Tabs,
    Text,
    save_file,
    toast,
)

from sonare.desk.panes import page_top, panes
from sonare.desk.state import DeskState
from sonare.diagnostics.state import DiagState
from sonare.fmt import clock, num, party
from sonare.i18n import t
from sonare.runtime import rt
from sonare.ui.history_clear import clear_dialog
from sonare.ui.history_detail import Shown, call_card, detail, shown
from sonare.ui.history_filter import RANGES, matching, to_csv
from sonare.ui.history_notes import tags_of
from sonare.ui.home import outcome
from sonare.ui.views import call_state

if TYPE_CHECKING:
    from sonare.state import Sonare
    from sonare.telephony.models import CallInfo, CallRecord

FILTERS = [
    ('all', t('All')),
    ('missed', t('Missed', ctx='plural')),
    ('failed', t('Failures')),
    ('scripts', t('Scripts')),
]
CSV_TYPES = ('CSV (*.csv)',)
MAX_TAG_BADGES = 3
WAYS = [('all', t('Both')), ('in', t('Received', ctx='plural')), ('out', t('Made'))]


def history(s: Sonare):
    current = shown(s)
    yield clear_dialog(s)
    yield from page_top(
        t('History'), description=t('Calls made and received, with the SIP exchange and quality.')
    )
    with panes(s, 'history', 'split open' if current else 'split'):
        yield Card(
            Element('div', *filters(s), classes='pane-head'),
            *rows(s, current),
            pad=0,
            gap=0,
            key='history-list',
        )
        if current is None:
            yield Empty(
                icon='phone',
                title=t('No call selected'),
                description=t('Choose a call from the list, or call from the phone in the corner.'),
            )
        else:
            with Card(key='call-card'):
                yield from call_card(s, current)
                yield from detail(s, current)


# ---------------------------------------------------------------- list


def filters(s: Sonare):
    d = s.desk
    used = sum(v != 'all' for v in (d.history_account, d.history_range, d.history_way))
    yield Row(
        Input(
            d.history_search,
            placeholder=t('Number, note or tag'),
            type='search',
            icon='search',
            clearable=True,
            key='search',
            grow=True,
        ),
        Popover(
            Element('div', *more_filters(s, used), classes='history-filters'),
            trigger_text=t('Filters · {n}', n=used) if used else t('Filters'),
            trigger_icon='list-filter',
            variant='secondary' if used else 'outline',
            align='end',
            key='history-more',
        ),
        gap=2,
        align='center',
    )
    yield Tabs(value=DeskState.history_filter, tabs=FILTERS, key='history-filter')


def more_filters(s: Sonare, used: int):
    """What the Filters button opens: account, direction and period."""
    accounts = [
        ('all', t('All accounts')),
        *((v.account.id, v.account.label) for v in s.accounts),
    ]
    yield Select(DeskState.history_account, accounts, label=t('Account'), key='history-account')
    yield Select(DeskState.history_way, WAYS, label=t('Direction'), key='history-way')
    yield Select(DeskState.history_range, RANGES, label=t('Period'), key='history-range')
    if s.desk.history_range == 'custom':
        yield DatePicker(
            DeskState.history_dates,
            mode='range',
            placeholder=t('Pick the period'),
            key='history-dates',
        )
    yield Button(
        t('Clear filters'),
        icon='x',
        variant='ghost',
        size='sm',
        on_click=DeskState.reset_filters,
        disabled=not used,
        key='history-reset',
    )


def ask_csv(s: Sonare) -> None:
    save_file(write_csv, name=f'sonare-history-{time.strftime("%Y-%m-%d")}.csv', types=CSV_TYPES)


def write_csv(s: Sonare, path: str | tuple[str, ...]) -> None:
    """The calls the list shows, with its filters."""
    target = Path(path[0] if isinstance(path, tuple) else path)
    try:
        target.write_text(to_csv(matching(s)), encoding='utf-8-sig', newline='')
    except OSError as exc:
        toast(t('Could not save'), description=str(exc), tone='destructive')
        return
    toast(t('Saved to {name}', name=target.name), tone='success')


def refresh(s: Sonare) -> None:
    s.history = rt().store.calls()
    toast(t('History refreshed'))


def count(n: int) -> str:
    return t('1 call') if n == 1 else t('{n} calls', n=n)


def rows(s: Sonare, current: Shown | None):
    records = matching(s)
    yield Element(
        'div',
        Text(count(len(records)), size='xs', muted=True),
        Spacer(),
        Button(
            icon='refresh-cw',
            variant='ghost',
            size='sm',
            tooltip=t('Refresh'),
            on_click=refresh,
            key='refresh-history',
        ),
        Button(
            icon='download',
            variant='ghost',
            size='sm',
            tooltip=t('Export these calls (CSV)'),
            on_click=ask_csv,
            disabled=not records,
            key='export-history',
        ),
        Button(
            icon='trash-2',
            variant='ghost',
            size='sm',
            tooltip=t('Clear the history'),
            on_click=DeskState.ask_clear,
            disabled=not s.history,
            key='clear-history',
        ),
        classes='pane-bar',
    )
    live = [live_row(s, call, current is not None and current.call is call) for call in s.calls]
    chosen = current.record.id if current is not None and current.record is not None else None
    # counted from the open call: an old one is drawn too, and the end of the list still adds more
    last = next((n for n, r in enumerate(records, 1) if r.id == chosen), 0)
    drawn = records[: last + s.desk.history_rows]
    ended = [record_row(r, r.id == chosen) for r in drawn]
    if not live and not ended:
        text = t('No calls yet.') if not s.history else t('Nothing matches this filter.')
        yield Element('div', Text(text, size='sm', muted=True), classes='pane-head')
        return
    yield Scroll(
        Element('div', *live, *ended, classes='list pane-body'),
        on_scroll=DeskState.history_scrolled,
    )


def dotted(*parts: str) -> str:
    """Joins with ' · ' only what has text: a deleted account leaves no stray dot."""
    return ' · '.join(p for p in parts if p.strip())


def live_row(s: Sonare, call: CallInfo, active: bool):
    state = call_state(s, call)
    time_ = clock(s.now - call.answered_at) if call.answered_at is not None else ''
    return Item(
        title=party(call.remote),
        description=dotted(s.label_of(call.account_id), time_),
        icon='phone-incoming' if call.incoming else 'phone-outgoing',
        size='sm',
        variant='muted' if active else 'default',
        actions=[Badge(state)],
        on_click=DiagState.choose,
        value=call.call_id,
        key=f'live-{call.ref}',
    )


def record_row(r: CallRecord, active: bool):
    icon, result, bad = outcome(r)
    when = time.strftime('%d/%m %H:%M', time.localtime(r.started_at))
    extra = f' · MOS {num(r.mos)}' if r.mos is not None else ''
    item = Item(
        title=party(r.remote),
        description=dotted(r.account_label, f'{result}{extra}'),
        icon=icon,
        size='sm',
        variant='muted' if active else 'default',
        actions=[Text(when, size='xs', muted=True, mono=True)],
        on_click=DiagState.open_record,
        value=r.id,
        key=f'record-{r.id}',
    )
    marks = badges(r)
    if not marks and not bad:
        return item
    below = [Element('div', *marks, classes='row-tags').on('click', DiagState.open_record, r.id)]
    return Element('div', item, *(below if marks else []), classes='row-bad' if bad else None)


def badges(r: CallRecord) -> list[Badge | Text]:
    """The "script" badge and the tags (the first ones; the rest becomes "+n") under the row."""
    tags = tags_of(r)
    found: list[Badge | Text] = [Badge(t('script'), tone='outline')] if r.script else []
    found += [Badge(tag, tone='outline') for tag in tags[:MAX_TAG_BADGES]]
    if len(tags) > MAX_TAG_BADGES:
        found.append(Text(f'+{len(tags) - MAX_TAG_BADGES}', size='xs', muted=True))
    return found
