"""Hides the DTMF digits of a call in what leaves as a file: a PIN may be among them.

The time, method and duration stay, so the diagnosis still works.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from sonare.journal import LogLine
    from sonare.telephony.models import Digit, SipMsg

HIDDEN = 'x'  # not a key of the keypad, as `*` would be, and the body keeps its length
_DTMF_BODY = re.compile(r'^(?:Content-Type|c)\s*:\s*application/dtmf', re.MULTILINE | re.IGNORECASE)
_SIGNAL = re.compile(r'^(\s*Signal\s*=\s*)\S', re.MULTILINE | re.IGNORECASE)
_RECEIVED = re.compile(r'^(Received )\S$')


def digits(items: Sequence[Digit]) -> list[Digit]:
    return [replace(x, digit=HIDDEN) for x in items]


def messages(items: Sequence[SipMsg]) -> list[SipMsg]:
    return [replace(m, raw=_info(m.raw)) for m in items]


def logs(items: Iterable[LogLine]) -> list[LogLine]:
    return [
        replace(x, text=_RECEIVED.sub(rf'\g<1>{HIDDEN}', x.text)) if x.source == 'dtmf' else x
        for x in items
    ]


def _info(raw: str) -> str:
    """A SIP INFO without its digit: `Signal=5` (dtmf-relay) or a body with only the digit."""
    head, blank, body = raw.partition('\r\n\r\n')
    if not _DTMF_BODY.search(head):
        return raw
    masked, found = _SIGNAL.subn(rf'\g<1>{HIDDEN}', body)
    return head + blank + (masked if found else re.sub(r'\S', HIDDEN, body))
