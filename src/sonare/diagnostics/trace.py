"""A SIP trace from outside as messages: text pasted from sngrep, ngrep or an Asterisk log.
Sides come from the addresses when the trace has them, else from the Via. Files: `capture.py`."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from sonare.telephony.models import SipMsg

START = re.compile(r'^(?:[A-Z]+ \S+ SIP/2\.0|SIP/2\.0 \d{3}\b.*)$')
_IP = r'\d{1,3}(?:\.\d{1,3}){3}'
ENDS = re.compile(rf'({_IP}:\d+)\s*->\s*({_IP}:\d+)')  # sngrep and ngrep: "a:5060 -> b:5060"
STAMP = re.compile(r'(\d{4})[/-](\d\d)[/-](\d\d)[ T](\d\d):(\d\d):(\d\d)(?:\.(\d+))?')
ASTERISK = re.compile(  # chan_sip and chan_pjsip markers
    rf'<---\s*(?:(Received|SIP read)|(Transmitt\w+|Reliably Transmitting)).*?({_IP}:\d+)', re.I
)
HEADER = re.compile(r'^(call-id|i|cseq|via|v)\s*:\s*(.*)$', re.I | re.M)
STEP_S = 0.001  # between messages that carry no time
MAX_MESSAGES = 2000


@dataclass
class Block:
    """One message being read: where it came from, when, and its lines."""

    source: str = ''
    target: str = ''
    at: float | None = None
    sent: bool | None = None  # known from an Asterisk marker
    lines: list[str] = field(default_factory=list)


def _stamp(line: str) -> float | None:
    found = STAMP.search(line)
    if found is None:
        return None
    year, month, day, hour, minute, second = (int(x) for x in found.groups()[:6])
    whole = time.mktime((year, month, day, hour, minute, second, 0, 0, -1))
    return whole + float(f'0.{found.group(7) or 0}') + 5e-7  # a float second must not round down


def _blocks(text: str) -> list[Block]:
    blocks: list[Block] = []
    hint = Block()
    current: Block | None = None
    for raw in text.replace('\r\n', '\n').split('\n'):
        line = raw.rstrip()
        ends, marker = ENDS.search(line), ASTERISK.search(line)
        if marker and line.lstrip().startswith('<---'):
            sent = marker.group(2) is not None
            hint, current = Block(target=marker.group(3), sent=sent, at=_stamp(line)), None
        elif ends and not START.match(line):
            hint = Block(ends.group(1), ends.group(2), _stamp(line))
            current = None
        elif START.match(line.lstrip('.# ')):
            current = Block(hint.source, hint.target, hint.at, hint.sent, [line.lstrip('.# ')])
            blocks.append(current)
            hint = Block()
        elif line.startswith(('<---', '---', '####')):
            current = None
        elif current is not None:
            current.lines.append(line)
    return blocks[:MAX_MESSAGES]


def _headers(raw: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for name, value in HEADER.findall(raw.partition('\n\n')[0]):
        key = {'i': 'call-id', 'v': 'via'}.get(name.lower(), name.lower())
        found.setdefault(key, value.strip())
    return found


def message(block: Block, at: float, outgoing: bool, peer: str, transport: str = 'udp') -> SipMsg:
    raw = '\n'.join(block.lines).strip('\n') + '\n'
    first = block.lines[0]
    response = first.startswith('SIP/2.0')
    headers = _headers(raw)
    return SipMsg(
        at, outgoing, peer, transport, first,
        None if response else first.split(' ', 1)[0],
        int(first.split(' ')[1]) if response else None,
        headers.get('cseq', ''), headers.get('call-id', ''), raw,
    )  # fmt: skip


def parse(text: str) -> tuple[SipMsg, ...]:
    """The messages of a pasted trace, in the order they appear."""
    blocks = _blocks(text)
    if not blocks:
        return ()
    left = blocks[0].source
    first_via = _headers('\n'.join(blocks[0].lines)).get('via', '')
    messages: list[SipMsg] = []
    clock = 0.0
    for block in blocks:
        clock = block.at if block.at is not None else clock + STEP_S
        if block.sent is not None:  # Asterisk says which way it went
            outgoing, peer = block.sent, block.target
        elif block.source:
            outgoing = block.source == left
            peer = block.target if outgoing else block.source
        else:  # no addresses: a request with the first Via left here, and so did its answers' pair
            same = _headers('\n'.join(block.lines)).get('via', '') == first_via
            outgoing = same != block.lines[0].startswith('SIP/2.0')
            peer = ''
        messages.append(message(block, clock, outgoing, peer))
    return tuple(messages)
