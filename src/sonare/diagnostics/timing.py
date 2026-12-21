"""What a call's SIP trace says about it: the PDD and who ended it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.telephony.models import CallRecord, SipMsg

RINGING = range(180, 190)  # the first 18x (180 Ringing, 183 Session Progress) ends the PDD
FAILED = 300  # from here on the final response to the INVITE is a rejection


def _answers_invite(m: SipMsg) -> bool:
    return m.code is not None and m.cseq.upper().endswith('INVITE')


WHO = {'local': t('You'), 'remote': t('Other side'), 'network': t('Network')}
REASONS = {
    'hangup': t('hung up'),
    'cancelled': t('cancelled'),
    'rejected': t('rejected'),
    'timeout': t('no response'),
    'transport': t('network failure'),
}


def pdd(messages: Sequence[SipMsg], record: CallRecord | None = None) -> float | None:
    """Seconds from the sent INVITE to the first 18x; made calls only, `None` if it never rang.

    Comes from simple-phone when the record has it; the trace only counts for old calls."""
    if record is not None and (record.pdd is not None or record.ended_by):
        return record.pdd  # simple-phone measured it: no PDD on received calls
    first = next((m for m in messages if m.method == 'INVITE'), None)
    if first is None or not first.outgoing:
        return None
    ring = next((m for m in messages if _answers_invite(m) and m.code in RINGING), None)
    return max(ring.at - first.at, 0.0) if ring is not None else None


def ended_by(messages: Sequence[SipMsg], record: CallRecord | None = None) -> str:
    """Who ended it and how; from simple-phone when the record has it, else from the SIP trace."""
    if record is not None and record.ended_by:
        who = WHO.get(record.ended_by, record.ended_by)
        why = REASONS.get(record.end_reason, record.end_reason)
        return f'{who} ({why})' if why else who
    for m in messages:
        if m.method in ('BYE', 'CANCEL'):
            return _who(m, m.method)
    for m in messages:
        if _answers_invite(m) and m.code is not None and m.code >= FAILED:
            return _who(m, str(m.code))
    return ''


def _who(m: SipMsg, what: str) -> str:
    return f'{t("You") if m.outgoing else t("Other side")} ({what})'
