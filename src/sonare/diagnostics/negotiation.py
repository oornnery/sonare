"""The SDP offers and answers of a call, paired, and what the answer changed."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sonare.diagnostics import export
from sonare.diagnostics.compare import Row
from sonare.i18n import t
from sonare.tools.sdp import parse_sdp

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.telephony.models import SipMsg

AUTH_CODES = (401, 407)


@dataclass(frozen=True)
class Exchange:
    offer: SipMsg
    answer: SipMsg | None  # `None`: refused, or the call ended before it


def exchanges(messages: Sequence[SipMsg]) -> list[Exchange]:
    """One per INVITE, UPDATE or PRACK that carried SDP. With early media and a 200 the last answer
    counts; an INVITE without SDP takes the offer from the 200 and the answer from the ACK."""
    repeated = export.retransmissions(messages)
    groups: dict[tuple[str, bool], list[SipMsg]] = {}
    challenged = set()
    for i, m in enumerate(messages):
        # both sides count their own CSeq, so the side that asked is part of the key
        key = (m.cseq.split(' ')[0], m.outgoing if m.method is not None else not m.outgoing)
        if m.code in AUTH_CODES:
            challenged.add(key)
        if m.has_sdp and i not in repeated:
            groups.setdefault(key, []).append(m)
    found = []
    for key, group in groups.items():
        offer = group[0]
        answers = [m for m in group if m.outgoing != offer.outgoing]
        if answers or key not in challenged:  # after a 401 the same offer goes again
            found.append(Exchange(offer, answers[-1] if answers else None))
    return found


def _values(message: SipMsg | None) -> tuple[str, ...]:
    """Codecs, packet time, direction, address, port and protocol of the audio."""
    empty = ('',) * 6
    if message is None:
        return empty
    try:
        sdp = parse_sdp(message.raw.replace('\r\n', '\n').partition('\n\n')[2])
    except ValueError:
        return empty
    audio = next((m for m in sdp.media if m.kind == 'audio'), None)
    if audio is None:
        return empty
    return (
        ', '.join(f.name or f.payload for f in audio.formats),
        f'{audio.ptime} ms' if audio.ptime is not None else '',
        audio.direction or sdp.direction or 'sendrecv',
        audio.connection or sdp.connection or '',
        str(audio.port),
        audio.proto,
    )


def rows(exchange: Exchange) -> list[Row]:
    names = (t('Codecs'), t('Packet time'), t('Direction'), t('Address'), t('Port'), t('Protocol'))
    offered, answered = _values(exchange.offer), _values(exchange.answer)
    return [Row(*values) for values in zip(names, offered, answered, strict=True)]
