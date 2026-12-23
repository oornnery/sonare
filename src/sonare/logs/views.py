"""The logs screen: filters on top, the lines on the left, the chosen line on the right."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Badge,
    Button,
    Card,
    Code,
    Column,
    Empty,
    Grid,
    Input,
    List,
    Row,
    Scroll,
    Select,
    Text,
    ToggleGroup,
)
from simple_phone import redact

from sonare.desk.panes import page_top, panes
from sonare.diagnostics.export import stamp
from sonare.diagnostics.state import DiagState
from sonare.i18n import t
from sonare.logs import causes
from sonare.logs.feed import feed
from sonare.logs.state import FILTERS, LogsState, is_error
from sonare.runtime import rt
from sonare.state import DIRECT_LABEL
from sonare.telephony.models import DIRECT

if TYPE_CHECKING:
    from ardor.components.content import Tone

    from sonare.journal import LogLine
    from sonare.logs.feed import Tag
    from sonare.state import Sonare

LOGS_CSS = Path(__file__).with_name('logs.css').read_text(encoding='utf-8')
SHOWN = 500  # lines drawn; Copy takes all the filtered ones
_TONES: dict[str, Tone] = {'error': 'destructive', 'warning': 'warning'}
_KINDS: dict[str, Tone] = {'sip': 'info', 'rtp': 'success', 'dtmf': 'warning'}
_ROW = '6.5rem 6rem 7rem 1fr'


def tone_of(line: LogLine) -> Tone:
    if is_error(line):
        return 'destructive'
    return _TONES.get(line.level) or _KINDS.get(line.source, 'secondary')


def logs(s: Sonare):
    lg = s.logs
    journal = rt().journal
    tags = feed(journal).tags
    accounts = {DIRECT: DIRECT_LABEL} | {v.account.id: v.account.label for v in s.accounts}
    lines = lg.shown()
    errors = sum(
        1
        for x in journal.logs
        if is_error(x)
        and (not lg.account or ((tag := tags.get(x)) is not None and tag.account_id == lg.account))
    )
    options = [(k, f'{v} ({errors})' if k == 'error' and errors else v) for k, v in FILTERS.items()]
    yield from page_top(
        t('Logs'),
        description=t('What the engine and the accounts said, with the whole SIP message.'),
    )
    with Row(gap=3, align='center', wrap=True):
        yield ToggleGroup(LogsState.kind, options, required=True, key='log-kind')
        yield Input(
            lg.search, placeholder=t('Search the lines…'), type='search', icon='search',
            clearable=True, debounce=150, key='log-search', grow=True,
        )  # fmt: skip
        yield Select(
            LogsState.account, [('', t('All accounts')), *accounts.items()], size='sm',
            key='log-account', width='12rem',
        )  # fmt: skip
    with panes(s, 'logs', 'log-grid'):
        with Card(pad=0, css={'min-height': '0', 'display': 'flex', 'flex-direction': 'column'}):
            yield from toolbar(lg.paused_at, len(lines), len(journal.logs), pending(lg.paused_at))
            yield from rows(s, lines, tags, accounts)
        with Card(
            pad=4,
            css={
                'min-height': '0',
                'overflow': 'auto',
                'padding-bottom': '4.5rem',
            },  # under the floating button
            key='log-detail',
        ):
            yield from detail(lg.selected, tags.get(lg.selected) if lg.selected else None, accounts)


def pending(paused_at: float) -> int:
    if not paused_at:
        return 0
    return sum(1 for x in reversed(rt().journal.logs) if x.at > paused_at)


def toolbar(paused_at: float, shown: int, total: int, waiting: int):
    count = (
        t('{n} new while paused', n=waiting)
        if waiting
        else t('{shown} of {total} lines', shown=shown, total=total)
    )
    with Row(gap=1, align='center', pad='0.5rem 0.75rem 0.5rem 1rem', key='log-bar'):
        yield Text(count, size='xs', muted=True, grow=True, key='log-count')
        yield Button(
            t('Follow') if paused_at else t('Pause'), icon='play' if paused_at else 'pause',
            variant='ghost', size='sm', tooltip=t('Pause or follow new lines'),
            on_click=LogsState.toggle_follow, key='log-follow',
        )  # fmt: skip
        yield Button(
            t('Copy'), icon='copy', variant='ghost', size='sm',
            tooltip=t('Copy the filtered lines'),
            on_click=LogsState.copy_lines, disabled=not shown, key='log-copy',
        )  # fmt: skip
        yield Button(
            t('Clear'), icon='trash-2', variant='ghost', size='sm',
            tooltip=t('Clear the list (does not delete the history)'), on_click=LogsState.clear,
            disabled=not total, key='log-clear',
        )  # fmt: skip


def rows(s: Sonare, lines: list[LogLine], tags: dict[LogLine, Tag], accounts: dict[str, str]):
    if not lines:
        title = t('Nothing matches this filter') if rt().journal.logs else t('No lines yet')
        yield Empty(icon='scroll-text', title=title, css={'flex': '1'})
        return
    tail = lines[-SHOWN:]

    def render(line: LogLine):
        tag = tags.get(line)
        where = accounts.get(tag.account_id, tag.account_id) if tag and tag.account_id else ''
        return Grid(
            Text(stamp(line.at), size='xs', mono=True, muted=True),
            Badge(line.source.upper(), tone='outline', dot=tone_of(line)),
            Text(where, size='xs', muted=True, truncate=True),
            Text(redact(line.text), size='xs', mono=True, truncate=True),
            cols=_ROW, gap=2, align='center', css={'line-height': '1.4'},
        )  # fmt: skip

    selected = s.logs.selected
    index = tail.index(selected) if selected in tail else None
    with Scroll(
        grow=True,
        follow=not s.logs.paused_at,
        on_scroll=LogsState.scrolled,
        css={'min-height': '0'},
        key='log-scroll',
    ):
        yield List(
            tail,
            render,
            on_pick=LogsState.pick,
            selected=index,
            key='log-list',
            cls='log-list',  # dense, no border: the card already scrolls and already has a border
            css={'max-height': 'none'},
        )


def detail(line: LogLine | None, tag: Tag | None, accounts: dict[str, str]):
    if line is None:
        yield Empty(
            icon='scroll-text', title=t('Choose a line'),
            description=t('The full SIP message and the likely cause of errors appear here.'),
            css={'height': '100%'}, cls='log-empty',
        )  # fmt: skip
        return
    sip = tag.sip if tag else None
    with Row(gap=2, align='center'):
        yield Badge(line.source.upper(), tone='outline', dot=tone_of(line))
        yield Text(redact(line.text), weight='medium', truncate=True, grow=True, key='log-title')
        yield Button(
            t('Copy'), icon='copy', variant='ghost', size='sm',
            tooltip=t('Copy the line, without credentials'), on_click=LogsState.copy_line,
            key='log-copy-line',
        )  # fmt: skip
    when = time.strftime('%d/%m/%Y, %H:%M:%S', time.localtime(line.at))
    where = (
        accounts.get(tag.account_id, tag.account_id) if tag and tag.account_id else t('no account')
    )
    with Row(gap=3, align='center', wrap=True):
        yield Text(f'{when} · {where}', size='xs', muted=True, key='log-meta')
        if tag and tag.call_id:
            yield Button(
                t('View the call'), icon='phone', variant='outline', size='sm',
                on_click=DiagState.open_live, value=tag.call_id, key='log-call',
            )  # fmt: skip
    cause = causes.probable(line.text, sip.code if sip else None, line.level)
    if cause:
        tone = 'destructive' if is_error(line) else 'warning'
        yield Alert(t('Likely cause'), cause, tone=tone, icon='triangle-alert', key='log-cause')
    with Column(gap=1):
        yield Code(redact(sip.raw if sip else line.text).strip(), key='log-raw')
