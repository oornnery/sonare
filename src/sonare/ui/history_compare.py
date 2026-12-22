"""History > Compare: the open call beside another one, with what differs."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import Element, Grid, Html, Select, Text

from sonare.diagnostics import compare, export
from sonare.diagnostics import views as diag
from sonare.diagnostics.state import DiagState
from sonare.fmt import party
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.state import Sonare
    from sonare.telephony.models import CallRecord, SipMsg

CHOICES = 200  # calls offered to compare with: the most recent ones


def _name(r: CallRecord) -> str:
    when = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(r.started_at))
    return f'{when} · {"←" if r.incoming else "→"} {party(r.remote)} · {r.code or ""} {r.reason}'


def _ladder(record: CallRecord, messages: Sequence[SipMsg], prefix: str):
    with Element('div', classes='trace-pane'):
        if not messages:
            yield Text(t('No SIP messages for this call.'), size='sm', muted=True)
            return
        sides = ((record.account_label, export.local_address(messages)), (party(record.remote), ''))
        lines = diag.trace_lines(messages, ended=True)
        yield diag.ladder(-1, lines, messages, sides, prefix)


def compare_tab(s: Sonare, record: CallRecord, messages: Sequence[SipMsg]):
    d = s.diag
    others = [(str(r.id), _name(r)) for r in s.history[:CHOICES] if r.id != record.id]
    yield Select(
        d.other, others, placeholder=t('Choose a call to compare with'),
        on_change=DiagState.compare_with, key='compare-with',
    )  # fmt: skip
    other = d.other_record
    if other is None:
        return
    rows = compare.rows(messages, d.other_sip, record, other)
    cells = [
        t'<tr class={r.same == compare.DIFFERENT and "is-different"}>'
        t'<td>{r.what}</td><td>{r.here}</td><td>{r.there}</td><td class="num">{r.same}</td></tr>'
        for r in rows
    ]
    head = [t('What'), t('This call'), t('The other call'), '']
    yield Html(
        t'<table class="scr-table"><thead><tr>{[t"<th>{h}</th>" for h in head]}</tr></thead>'
        t'<tbody>{cells}</tbody></table>',
        key='compare-rows',
    )
    with Grid(cols=2, gap=3, min_cell='24rem'):
        yield from _ladder(record, messages, 'here-')
        yield from _ladder(other, d.other_sip, 'there-')
