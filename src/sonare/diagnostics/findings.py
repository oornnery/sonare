"""What stands out in a call's SIP trace, said in a line each."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from sonare.diagnostics import export, timing
from sonare.fmt import secs
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from sonare.telephony.models import CallRecord, SipMsg

SLOW_PDD_S = 4.0  # from here the caller hears silence long enough to give up
AUTH_CODES = (401, 407)
FAILED = 400
_CONNECTION = re.compile(r'^c=IN IP4 (\S+)', re.MULTILINE)
_VIA = re.compile(r'^(?:via|v)\s*:\s*SIP/2\.0/\w+\s+([^;\s,]+)([^\r\n,]*)', re.I | re.M)
_BRANCH = re.compile(r';\s*branch=([^;\s]+)', re.I)


@dataclass(frozen=True)
class Finding:
    tone: Literal['warning', 'destructive']
    text: str


def _private(host: str) -> bool:
    try:
        return ipaddress.ip_address(host.rsplit(':', 1)[0]).is_private
    except ValueError:
        return False  # a name: not known


def _is_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host.rsplit(':', 1)[0])
    except ValueError:
        return False
    return True


def _private_sdp(messages: Sequence[SipMsg]) -> Iterator[Finding]:
    for m in messages:
        offered = _CONNECTION.search(m.raw) if m.outgoing and m.has_sdp else None
        if offered and _private(offered.group(1)) and _is_address(m.peer) and not _private(m.peer):
            yield Finding(
                'warning',
                t(
                    'The SDP sent offers the private address {address} to a public peer: '
                    'audio may go one way only.',
                    address=offered.group(1),
                ),
            )
            return


def _sent_by(raw: str) -> tuple[str, str] | None:
    """Branch and sent-by (with its port) of the top Via."""
    found = _VIA.search(raw)
    branch = _BRANCH.search(found.group(2)) if found else None
    if found is None or branch is None:
        return None
    host = str(found.group(1)).lower()
    address = host if re.search(r':\d+$', host) else f'{host}:5060'
    return str(branch.group(1)), address


def _rewritten_via(messages: Sequence[SipMsg]) -> Iterator[Finding]:
    """A response returns our Via as we sent it, plus received and rport (RFC 3261, 18.2 and
    8.2.6): NAT alone does not change its host and port, something that edits SIP does."""
    sent: dict[str, str] = {}
    for m in messages:
        via = _sent_by(m.raw)
        if via is None:
            continue
        branch, address = via
        if m.outgoing and m.method is not None:
            sent[branch] = address
        elif not m.outgoing and m.code is not None and sent.get(branch, address) != address:
            yield Finding(
                'warning',
                t(
                    'The Via left as {sent} and came back as {seen}: something on the way '
                    'rewrites SIP, like the SIP ALG of a router. Turn it off, or use TLS.',
                    sent=sent[branch],
                    seen=address,
                ),
            )
            return


def _answers(messages: Sequence[SipMsg]) -> Iterator[Finding]:
    invites = [m for m in messages if m.method == 'INVITE']
    finals = [m for m in messages if m.code is not None and m.cseq.upper().endswith('INVITE')]
    if invites and not finals:
        yield Finding('destructive', t('No response to the INVITE.'))
    challenges = [m for m in finals if m.code in AUTH_CODES]
    if len(challenges) > 1:
        yield Finding(
            'destructive',
            t('Authentication asked {n} times: user or password refused.', n=len(challenges)),
        )
    failure = next(
        (m for m in finals if (m.code or 0) >= FAILED and m.code not in AUTH_CODES), None
    )
    if failure is not None:
        yield Finding('destructive', t('The call was refused with {line}.', line=failure.label))


def findings(messages: Sequence[SipMsg], record: CallRecord | None = None) -> list[Finding]:
    found: list[Finding] = []
    repeated = len(export.retransmissions(messages))
    if repeated:
        found.append(
            Finding(
                'warning',
                t('{n} retransmissions: packets lost or a slow answer.', n=repeated),
            )
        )
    found += _private_sdp(messages)
    found += _rewritten_via(messages)
    found += _answers(messages)
    delay = timing.pdd(messages, record)
    if delay is not None and delay > SLOW_PDD_S:
        text = t('It took {time} to start ringing (PDD).', time=secs(delay))
        found.append(Finding('warning', text))
    return found
