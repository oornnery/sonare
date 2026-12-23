"""A call's SIP trace as a SIPp scenario: what this side sent becomes `<send>`, the rest `<recv>`.

A starting point to repeat the call outside Sonare: Call-ID, Via and Content-Length become SIPp
keywords, credentials are taken out, and retransmissions are left out.
"""

from __future__ import annotations

import re
from html import escape
from typing import TYPE_CHECKING

from simple_phone import redact

from sonare.diagnostics import export

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.telephony.models import SipMsg

PROVISIONAL = 200
_KEYWORDS = (
    (re.compile(r'^(Call-ID|i)\s*:.*$', re.I | re.M), 'Call-ID: [call_id]'),
    (
        re.compile(r'^(Via|v)\s*:.*$', re.I | re.M),
        'Via: SIP/2.0/[transport] [local_ip]:[local_port];branch=[branch]',
    ),
    (re.compile(r'^(Content-Length|l)\s*:.*$', re.I | re.M), 'Content-Length: [len]'),
    (re.compile(r'^(?:(?:proxy-)?authorization)\s*:.*\n', re.I | re.M), ''),
)


def _send(m: SipMsg) -> str:
    raw = redact(m.raw).replace('\r\n', '\n').strip('\n')
    for pattern, keyword in _KEYWORDS:
        raw = pattern.sub(keyword, raw, count=1 if 'Via' in keyword else 0)
    if 'Content-Length:' not in raw:
        head, gap, body = raw.partition('\n\n')
        raw = f'{head}\nContent-Length: [len]{gap}{body}'
    body = raw.replace(']]>', ']]]]><![CDATA[>')  # the only text CDATA cannot hold
    return f'  <send>\n    <![CDATA[\n\n{body}\n\n    ]]>\n  </send>'


def _recv(m: SipMsg) -> str:
    if m.code is None:
        return f'  <recv request="{escape(m.method or "")}" />'
    optional = ' optional="true"' if m.code < PROVISIONAL else ''
    return f'  <recv response="{m.code}"{optional} />'


def scenario(messages: Sequence[SipMsg], name: str = 'Sonare call') -> str:
    repeated = export.retransmissions(messages)
    steps = [
        _send(m) if m.outgoing else _recv(m) for i, m in enumerate(messages) if i not in repeated
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8" ?>\n'
        '<!DOCTYPE scenario SYSTEM "sipp.dtd">\n'
        f'<scenario name="{escape(name)}">\n' + '\n'.join(steps) + '\n</scenario>\n'
    )
