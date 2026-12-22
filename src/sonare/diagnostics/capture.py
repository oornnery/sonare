"""The SIP messages in a capture file: .pcap or .pcapng, over UDP or TCP, IPv4 or IPv6.

TLS is not read (it is encrypted), and neither are IPv6 extension headers or IP fragments.
"""

from __future__ import annotations

import ipaddress
import re
import struct
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from sonare.diagnostics.trace import MAX_MESSAGES, START, Block, message
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sonare.telephony.models import SipMsg

PCAP_MAGICS = {
    0xA1B2C3D4: ('<', 1e6),
    0xD4C3B2A1: ('>', 1e6),
    0xA1B23C4D: ('<', 1e9),
    0x4D3CB2A1: ('>', 1e9),
}
PCAPNG = 0x0A0D0D0A  # reads the same in both byte orders
NG_ORDER = 0x1A2B3C4D
NG_INTERFACE, NG_PACKET = 1, 6
NG_TSRESOL = 9
LINK_SKIP = {1: 14, 101: 0, 113: 16, 276: 20}  # Ethernet, raw IP, Linux cooked v1 and v2
VLAN = b'\x81\x00'
UDP, TCP = 17, 6
IPV4_MIN, IPV6_HEAD, UDP_HEAD, TCP_MIN = 20, 40, 8, 20
LENGTH = re.compile(rb'^(?:content-length|l)[ \t]*:[ \t]*(\d+)', re.I | re.M)
MAX_PENDING = 65536  # bytes kept of a TCP stream that has not completed a message
SEQ_HALF = 1 << 31

Frame = tuple[float, int, bytes]  # when, link type, bytes on the wire


def _classic(data: bytes) -> Iterator[Frame]:
    order, ticks = PCAP_MAGICS[struct.unpack_from('<I', data)[0]]
    link = struct.unpack_from(f'{order}I', data, 20)[0]
    offset = 24
    while offset + 16 <= len(data):
        seconds, fraction, size, _ = struct.unpack_from(f'{order}IIII', data, offset)
        at = float(seconds) + float(fraction) / ticks
        yield at, int(link), data[offset + 16 : offset + 16 + size]
        offset += 16 + size


def _resolution(options: bytes, order: str) -> float:
    """Ticks per second of a pcapng interface, from its if_tsresol option."""
    offset = 0
    while offset + 4 <= len(options):
        code, size = struct.unpack_from(f'{order}HH', options, offset)
        if code == NG_TSRESOL and size >= 1:
            value = options[offset + 4]
            return float(2 ** (value & 0x7F)) if value & 0x80 else float(10**value)
        if code == 0:
            break
        offset += 4 + (size + 3) // 4 * 4
    return 1e6


def _pcapng(data: bytes) -> Iterator[Frame]:
    order, offset = '<', 0
    interfaces: list[tuple[int, float]] = []
    while offset + 12 <= len(data):
        kind = struct.unpack_from(f'{order}I', data, offset)[0]
        if kind == PCAPNG:  # a new section says its own byte order
            order = '<' if struct.unpack_from('<I', data, offset + 8)[0] == NG_ORDER else '>'
            interfaces = []
        size = struct.unpack_from(f'{order}I', data, offset + 4)[0]
        if size < 12:
            return
        body = data[offset + 8 : offset + size - 4]
        offset += size
        if kind == NG_INTERFACE and len(body) >= 8:
            interfaces.append(
                (struct.unpack_from(f'{order}H', body)[0], _resolution(body[8:], order))
            )
        elif kind == NG_PACKET and len(body) >= 20:
            index, high, low, captured = struct.unpack_from(f'{order}IIII', body)
            if index < len(interfaces):
                link, ticks = interfaces[index]
                at: float = float((int(high) << 32) | int(low)) / float(ticks)
                yield at, int(link), body[20 : 20 + captured]


def _frames(data: bytes) -> Iterator[Frame]:
    if len(data) < 24:
        raise ValueError(t('Not a capture file'))
    magic = struct.unpack_from('<I', data)[0]
    if magic == PCAPNG:
        return _pcapng(data)
    if magic in PCAP_MAGICS:
        return _classic(data)
    raise ValueError(t('Not a capture file'))


def _ip(packet: bytes) -> tuple[int, str, str, bytes] | None:
    """Protocol, source, target and payload of an IP packet; `None` for anything else."""
    version = packet[0] >> 4 if packet else 0
    if version == 4 and len(packet) >= IPV4_MIN:
        size = (packet[0] & 0x0F) * 4
        total = struct.unpack_from('!H', packet, 2)[0] or len(packet)
        source, target = '.'.join(map(str, packet[12:16])), '.'.join(map(str, packet[16:20]))
        return packet[9], source, target, packet[size:total]
    if version == 6 and len(packet) >= IPV6_HEAD:
        source = f'[{ipaddress.IPv6Address(packet[8:24])}]'
        target = f'[{ipaddress.IPv6Address(packet[24:40])}]'
        return packet[6], source, target, packet[IPV6_HEAD:]
    return None


@dataclass
class _Stream:
    """One direction of a TCP connection: the bytes that have not made a whole message yet."""

    pending: bytearray = field(default_factory=bytearray)
    next_seq: int | None = None

    def add(self, seq: int, payload: bytes) -> None:
        if self.next_seq is not None and (seq - self.next_seq) % (1 << 32) >= SEQ_HALF:
            return  # sent again: these bytes are already here
        self.next_seq = (seq + len(payload)) % (1 << 32)
        self.pending += payload

    def messages(self) -> Iterator[bytes]:
        while self.pending:
            line, newline, _ = bytes(self.pending).partition(b'\n')
            if newline and not START.match(line.decode('utf-8', 'replace').rstrip()):
                self.pending.clear()  # not SIP (TLS, or a stream caught in the middle)
                return
            end = self.pending.find(b'\r\n\r\n')
            if end < 0:
                if len(self.pending) > MAX_PENDING:
                    self.pending.clear()
                return
            length = LENGTH.search(bytes(self.pending[:end]))
            size = end + 4 + (int(length.group(1)) if length else 0)
            if len(self.pending) < size:
                return
            yield bytes(self.pending[:size])
            del self.pending[:size]


def _payloads(data: bytes) -> Iterator[tuple[float, str, str, str, bytes]]:
    """When, transport, source, target and bytes of each SIP-sized unit in the capture."""
    streams: dict[tuple[str, str], _Stream] = {}
    for at, link, frame in _frames(data):
        if link not in LINK_SKIP:
            raise ValueError(t('Link type {link} is not read', link=link))
        skip = LINK_SKIP[link] + (4 if link == 1 and frame[12:14] == VLAN else 0)
        found = _ip(frame[skip:])
        if found is None:
            continue
        protocol, source, target, body = found
        if protocol == UDP and len(body) >= UDP_HEAD:
            ports = struct.unpack_from('!HH', body)
            yield at, 'udp', f'{source}:{ports[0]}', f'{target}:{ports[1]}', body[UDP_HEAD:]
        elif protocol == TCP and len(body) >= TCP_MIN:
            source_port, target_port, seq = struct.unpack_from('!HHI', body)
            payload = body[(body[12] >> 4) * 4 :]
            if not payload:
                continue
            ends = (f'{source}:{source_port}', f'{target}:{target_port}')
            stream = streams.setdefault(ends, _Stream())
            stream.add(seq, payload)
            for whole in stream.messages():
                yield at, 'tcp', *ends, whole


def parse_pcap(data: bytes) -> tuple[SipMsg, ...]:
    """The SIP messages of a .pcap or .pcapng file. Raises `ValueError` when it is neither."""
    blocks: list[tuple[Block, str]] = []
    for at, transport, source, target, payload in _payloads(data):
        lines = payload.decode('utf-8', 'replace').replace('\r\n', '\n').split('\n')
        if START.match(lines[0]):
            blocks.append((Block(source, target, at, None, lines), transport))
        if len(blocks) >= MAX_MESSAGES:
            break
    left = blocks[0][0].source if blocks else ''
    return tuple(
        message(
            b, b.at or 0.0, b.source == left, b.target if b.source == left else b.source, transport
        )
        for b, transport in blocks
    )
