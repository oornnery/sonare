"""A SIP trace from outside as messages: text pasted from sngrep, ngrep or an Asterisk log, or a
.pcap file. Sides come from the addresses when the trace has them, else from the Via."""

from __future__ import annotations

import re
import struct
import time
from dataclasses import dataclass, field

from sonare.i18n import t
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
PCAP_MAGICS = {0xA1B2C3D4: ('<', 1e6), 0xD4C3B2A1: ('>', 1e6), 0xA1B23C4D: ('<', 1e9)}
PCAP_MAGICS[0x4D3CB2A1] = ('>', 1e9)
LINK_SKIP = {1: 14, 101: 0, 113: 16, 276: 20}  # Ethernet, raw IP, Linux cooked v1 and v2
VLAN = b'\x81\x00'
UDP = 17


@dataclass
class _Block:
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


def _blocks(text: str) -> list[_Block]:
    blocks: list[_Block] = []
    hint = _Block()
    current: _Block | None = None
    for raw in text.replace('\r\n', '\n').split('\n'):
        line = raw.rstrip()
        ends, marker = ENDS.search(line), ASTERISK.search(line)
        if marker and line.lstrip().startswith('<---'):
            sent = marker.group(2) is not None
            hint, current = _Block(target=marker.group(3), sent=sent, at=_stamp(line)), None
        elif ends and not START.match(line):
            hint = _Block(ends.group(1), ends.group(2), _stamp(line))
            current = None
        elif START.match(line.lstrip('.# ')):
            current = _Block(hint.source, hint.target, hint.at, hint.sent, [line.lstrip('.# ')])
            blocks.append(current)
            hint = _Block()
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


def _message(block: _Block, at: float, outgoing: bool, peer: str) -> SipMsg:
    raw = '\n'.join(block.lines).strip('\n') + '\n'
    first = block.lines[0]
    response = first.startswith('SIP/2.0')
    headers = _headers(raw)
    return SipMsg(
        at, outgoing, peer, 'udp', first,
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
        messages.append(_message(block, clock, outgoing, peer))
    return tuple(messages)


def _udp(packet: bytes) -> tuple[str, str, bytes] | None:
    """Source, target and payload of an IPv4 UDP packet; `None` for anything else."""
    if len(packet) < 28 or packet[0] >> 4 != 4 or packet[9] != UDP:
        return None
    size = (packet[0] & 0x0F) * 4
    source_port, target_port = struct.unpack_from('!HH', packet, size)
    source = '.'.join(map(str, packet[12:16]))
    target = '.'.join(map(str, packet[16:20]))
    return f'{source}:{source_port}', f'{target}:{target_port}', packet[size + 8 :]


def parse_pcap(data: bytes) -> tuple[SipMsg, ...]:
    """The SIP messages over UDP and IPv4 in a classic .pcap. Raises `ValueError` otherwise."""
    if len(data) < 24:
        raise ValueError(t('Not a .pcap file'))
    magic = struct.unpack_from('<I', data)[0]
    if magic not in PCAP_MAGICS:
        raise ValueError(t('Not a classic .pcap file (pcapng is not read)'))
    order, ticks = PCAP_MAGICS[magic]
    link = struct.unpack_from(f'{order}I', data, 20)[0]
    if link not in LINK_SKIP:
        raise ValueError(t('Link type {link} is not read', link=link))
    blocks, offset = [], 24
    while offset + 16 <= len(data) and len(blocks) < MAX_MESSAGES:
        seconds, fraction, size, _ = struct.unpack_from(f'{order}IIII', data, offset)
        frame = data[offset + 16 : offset + 16 + size]
        offset += 16 + size
        skip = LINK_SKIP[link] + (4 if link == 1 and frame[12:14] == VLAN else 0)
        found = _udp(frame[skip:])
        if found is None:
            continue
        lines = found[2].decode('utf-8', 'replace').replace('\r\n', '\n').split('\n')
        if START.match(lines[0]):
            blocks.append(_Block(found[0], found[1], seconds + fraction / ticks, None, lines))
    left = blocks[0].source if blocks else ''
    return tuple(
        _message(b, b.at or 0.0, b.source == left, b.target if b.source == left else b.source)
        for b in blocks
    )
