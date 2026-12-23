"""Two calls side by side: what each one did, row by row, and whether it is the same."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ardor import Html

from sonare.diagnostics import export
from sonare.diagnostics.timing import pdd
from sonare.fmt import secs
from sonare.i18n import t
from sonare.tools.sdp import parse_sdp

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.telephony.models import CallRecord, SipMsg

FINAL = 200
SAME, DIFFERENT = '=', '≠'
# headers that change on every call and say nothing about the difference
NOISE = {'call-id', 'cseq', 'via', 'from', 'to', 'content-length', 'max-forwards', 'contact'}


@dataclass(frozen=True)
class Row:
    what: str
    here: str
    there: str

    @property
    def same(self) -> str:
        return SAME if self.here == self.there else DIFFERENT


def table(rows: Sequence[Row], here: str, there: str, key: str, *, marked: bool = True) -> Html:
    """`marked=False`: one side is missing, so there is nothing to compare."""
    cells = [
        t'<tr class={marked and r.same == DIFFERENT and "is-different"}>'
        t'<td>{r.what}</td><td>{r.here}</td><td>{r.there}</td>'
        t'<td class="num">{r.same if marked else ""}</td></tr>'
        for r in rows
    ]
    heads = [t'<th>{h}</th>' for h in (t('What'), here, there, '')]
    return Html(
        t'<table class="scr-table diff-table"><thead><tr>{heads}</tr></thead>'
        t'<tbody>{cells}</tbody></table>',
        key=key,
    )


def _sequence(messages: Sequence[SipMsg]) -> str:
    repeated = export.retransmissions(messages)
    return ' '.join(
        f'{"→" if m.outgoing else "←"}{m.label.split(" ")[0]}'
        for i, m in enumerate(messages)
        if i not in repeated
    )


def _final(messages: Sequence[SipMsg]) -> str:
    done = next(
        (
            m
            for m in messages
            if m.code is not None and m.code >= FINAL and m.cseq.upper().endswith('INVITE')
        ),
        None,
    )
    return done.label if done else ''


def _sdp(messages: Sequence[SipMsg], *, outgoing: bool) -> tuple[str, str, str]:
    """Codecs, address and direction of the first SDP this side sent or received."""
    found = next((m for m in messages if m.has_sdp and m.outgoing == outgoing), None)
    if found is None:
        return '', '', ''
    sdp = parse_sdp(found.raw.replace('\r\n', '\n').partition('\n\n')[2])
    audio = next((m for m in sdp.media if m.kind == 'audio'), None)
    if audio is None:
        return '', sdp.connection or '', sdp.direction or ''
    codecs = ', '.join(f.name or f.payload for f in audio.formats)
    crypto = ' (SRTP)' if audio.crypto else ''
    return (
        codecs + crypto,
        audio.connection or sdp.connection or '',
        audio.direction or sdp.direction or 'sendrecv',
    )


def _headers(messages: Sequence[SipMsg]) -> set[str]:
    invite = next((m for m in messages if m.method == 'INVITE'), None)
    if invite is None:
        return set()
    head = invite.raw.replace('\r\n', '\n').partition('\n\n')[0].split('\n')[1:]
    return {line.partition(':')[0].strip() for line in head if ':' in line and line[0] > ' '}


def _seconds(value: float | None) -> str:
    return '' if value is None else secs(value)


def _span(messages: Sequence[SipMsg]) -> str:
    return _seconds(messages[-1].at - messages[0].at) if messages else ''


def rows(
    here: Sequence[SipMsg],
    there: Sequence[SipMsg],
    record: CallRecord | None = None,
    other: CallRecord | None = None,
) -> list[Row]:
    sent, received = _sdp(here, outgoing=True), _sdp(here, outgoing=False)
    sent_b, received_b = _sdp(there, outgoing=True), _sdp(there, outgoing=False)
    names, names_b = _headers(here), _headers(there)
    only = lambda a, b: ', '.join(sorted(x for x in a if x.lower() not in NOISE and x not in b))  # noqa: E731
    return [
        Row(t('Answer to the INVITE'), _final(here), _final(there)),
        Row(t('Messages'), _sequence(here), _sequence(there)),
        Row(
            t('Retransmissions'),
            str(len(export.retransmissions(here))),
            str(len(export.retransmissions(there))),
        ),
        Row(t('Time to ring (PDD)'), _seconds(pdd(here, record)), _seconds(pdd(there, other))),
        Row(t('First to last message'), _span(here), _span(there)),
        Row(t('Codecs sent'), sent[0], sent_b[0]),
        Row(t('Codecs received'), received[0], received_b[0]),
        Row(t('Media address sent'), sent[1], sent_b[1]),
        Row(t('Media address received'), received[1], received_b[1]),
        Row(t('Direction sent'), sent[2], sent_b[2]),
        Row(t('Direction received'), received[2], received_b[2]),
        Row(t('INVITE headers only here'), only(names, names_b), only(names_b, names)),
    ]
