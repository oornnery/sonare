"""History > Compare and SDP: two calls, or an offer and its answer, with what differs."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import Element, Empty, Grid, Select, Text

from sonare.diagnostics import compare, export, negotiation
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


def sdp_tab(messages: Sequence[SipMsg]):
    """Each offer of the call beside its answer."""
    found = negotiation.exchanges(messages)
    if not found:
        yield Empty(icon='file-text', title=t('No SDP in this call'))
        return
    for n, x in enumerate(found):
        way = t('Sent offer') if x.offer.outgoing else t('Received offer')
        yield Text(f'{export.stamp(x.offer.at)} · {x.offer.label} · {way}', size='sm', muted=True)
        answer = x.answer.label if x.answer else t('no answer')
        yield compare.table(
            negotiation.rows(x),
            t('Offer', ctx='sdp'),
            f'{t("Answer", ctx="sdp")} ({answer})',
            f'sdp-{n}',
            marked=x.answer is not None,
        )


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
    yield compare.table(rows, t('This call'), t('The other call'), 'compare-rows')
    with Grid(cols=2, gap=3, min_cell='24rem'):
        yield from _ladder(record, messages, 'here-')
        yield from _ladder(other, d.other_sip, 'there-')
