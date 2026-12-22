"""What leaves Sonare as a file: signaling, report and logs, always without credentials."""

from __future__ import annotations

import re
import time
from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from sonare.diagnostics import timing

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from sonare.journal import LogLine
    from sonare.telephony.models import CallRecord, RtpSample, SipMsg

# the whole header, with the (folded) continuation lines that start with a space
_AUTH_HEADER = re.compile(
    r'^((?:proxy-)?authorization|www-authenticate|proxy-authenticate)\s*:.*(?:\r?\n[ \t].*)*$',
    re.I | re.M,
)
_PASSWORD = re.compile(r'(sips?:[^:@\s;>]+):[^@\s;>]+@', re.I)


def sanitize(text: str) -> str:
    """Strips what identifies a credential: auth headers and passwords embedded in URIs."""
    text = _AUTH_HEADER.sub(lambda m: f'{m.group(1)}: [oculto]', text)
    return _PASSWORD.sub(r'\1:[oculto]@', text)


def local_address(messages: Sequence[SipMsg]) -> str:
    """This side's address: the Via of the first request that left here."""
    for m in messages:
        found = re.search(r'^Via:\s*SIP/2\.0/\w+\s+([^;\s,]+)', m.raw, re.MULTILINE | re.IGNORECASE)
        if m.outgoing and found is not None:
            return str(found.group(1))
    return ''


def stamp(at: float) -> str:
    return time.strftime('%H:%M:%S', time.localtime(at)) + f'.{int(at % 1 * 1000):03d}'


def retransmissions(messages: Sequence[SipMsg]) -> set[int]:
    """Indexes of messages that repeat an earlier one (same direction, line, CSeq and branch)."""
    seen: set[tuple[bool, str, str, str]] = set()
    repeated = set()
    for index, message in enumerate(messages):
        branch = re.search(r'branch=([^;\s,]+)', message.raw)
        key = (
            message.outgoing,
            message.first_line,
            message.cseq,
            branch.group(1) if branch else '',
        )
        if key in seen:
            repeated.add(index)
        seen.add(key)
    return repeated


def ladder_text(messages: Sequence[SipMsg]) -> str:
    """The ladder as text: one line per message, the arrow pointing at the receiver."""
    if not messages:
        return ''
    start, repeated = messages[0].at, retransmissions(messages)
    lines = ['tempo      Sonare            outro lado']
    for index, m in enumerate(messages):
        arrow = '──────────────▶' if m.outgoing else '◀──────────────'
        extra = ' (SDP)' if m.has_sdp else ''
        extra += ' (retransmission)' if index in repeated else ''
        lines.append(f'+{m.at - start:8.3f}  {arrow}  {m.peer}  {m.label}{extra}')
    return '\n'.join(lines) + '\n'


def sip_text(messages: Iterable[SipMsg]) -> str:
    """Raw messages, with time, direction and the other side, without credentials."""
    parts = []
    for m in messages:
        way = 'enviada para' if m.outgoing else 'recebida de'
        parts.append(
            f'--- {stamp(m.at)} {way} {m.peer} ({m.transport}) ---\n{sanitize(m.raw).strip()}\n'
        )
    return '\n'.join(parts)


def logs_text(lines: Iterable[LogLine]) -> str:
    return ''.join(f'{stamp(x.at)} {x.level:<7} {x.source:<9} {sanitize(x.text)}\n' for x in lines)


def report(
    record: CallRecord | None, messages: Sequence[SipMsg], samples: Sequence[RtpSample]
) -> dict[str, Any]:
    """The full report of a call, ready for JSON."""
    return {
        'gerado_por': 'Sonare',
        'chamada': asdict(record) if record is not None else None,
        'sinalizacao': [asdict(m) | {'raw': sanitize(m.raw)} for m in messages],
        'retransmissoes': sorted(retransmissions(messages)),
        'pdd': timing.pdd(messages, record),
        'encerrada_por': timing.ended_by(messages, record),
        'rtp': [asdict(sample) for sample in samples],
        'captura_de_rede': 'not available: the report comes from engine events, not from a PCAP',
    }
