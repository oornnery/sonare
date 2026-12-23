"""What simple-phone reports, as the domain types the application reads."""

from __future__ import annotations

from typing import Any

from simple_phone import Call, redact

from sonare.telephony.models import Digit, RtpSample, SipMsg


def sip(message: Any) -> SipMsg:
    cseq = f'{message.cseq_number or ""} {message.cseq_method or ""}'.strip()
    return SipMsg(
        at=message.at,
        outgoing=message.direction == 'TX',
        peer=message.peer,
        transport=message.transport,
        first_line=message.first_line,
        method=message.method,
        code=message.code,
        cseq=cseq,
        call_id=message.call_id,
        raw=redact(message.raw),  # no secret reaches the journal or the database
    )


def rtp(at: float, stats: Any) -> RtpSample:
    tx = stats.raw.get('tx') or {}
    return RtpSample(
        at=at,
        codec=stats.codec,
        rx_packets=stats.rx_packets,
        rx_lost=stats.rx_lost,
        rx_loss_pct=stats.rx_loss_percent,
        rx_jitter_ms=stats.jitter_ms,
        tx_packets=stats.tx_packets,
        tx_lost=tx.get('lost_packets'),
        tx_jitter_ms=(tx.get('jitter_ms') or {}).get('mean'),
        rtt_ms=stats.rtt_ms,
        mos=stats.mos,
    )


def digit(event: Call.Dtmf | Call.DtmfSent) -> Digit:
    if isinstance(event, Call.DtmfSent):
        return Digit(event.at, event.digit, True, event.method, event.duration_ms)
    return Digit(event.at, event.digit, False, event.method)


def presence(event: Any) -> str:
    if event.online is None:
        return 'unknown'
    if not event.online:
        return 'offline'
    return 'busy' if 'busy' in f'{event.status} {event.note}'.lower() else 'available'
