"""The SIP messages of a call as a .pcap that Wireshark opens.

Not a network capture: each message the engine saw is wrapped in an IPv4 and UDP header written
here, whatever transport it travelled on. Credentials are taken out first.
"""

from __future__ import annotations

import ipaddress
import struct
from typing import TYPE_CHECKING

from simple_phone import redact

from sonare.diagnostics.export import local_address

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.telephony.models import SipMsg

MAGIC = 0xA1B2C3D4  # microsecond timestamps
LINKTYPE_RAW = 101  # the packet starts at the IP header
SNAPLEN = 65535
SIP_PORT = 5060
UDP = 17
MAX_PAYLOAD = SNAPLEN - 28  # IPv4 (20) + UDP (8)
UNKNOWN = ('0.0.0.0', SIP_PORT)  # noqa: S104  # nosec B104 - a placeholder in a file, not a bind


def _endpoint(text: str) -> tuple[str, int]:
    """`host:port` as an IPv4 address and a port; a name or IPv6 becomes 0.0.0.0."""
    host, _, port = text.rpartition(':') if ':' in text else (text, '', '')
    try:
        address = str(ipaddress.IPv4Address(host))
    except ValueError:
        return UNKNOWN
    return address, int(port) if port.isdigit() else SIP_PORT


def _packet(source: tuple[str, int], target: tuple[str, int], payload: bytes) -> bytes:
    udp = struct.pack('!HHHH', source[1], target[1], 8 + len(payload), 0)  # checksum 0: not set
    header = struct.pack(
        '!BBHHHBBH4s4s',
        0x45, 0, 20 + len(udp) + len(payload), 0, 0, 64, UDP, 0,
        ipaddress.IPv4Address(source[0]).packed, ipaddress.IPv4Address(target[0]).packed,
    )  # fmt: skip
    return header + udp + payload


def sip_pcap(messages: Sequence[SipMsg]) -> bytes:
    local = _endpoint(local_address(messages))
    out = [struct.pack('<IHHiIII', MAGIC, 2, 4, 0, 0, SNAPLEN, LINKTYPE_RAW)]
    for m in messages:
        peer = _endpoint(m.peer)
        ends = (local, peer) if m.outgoing else (peer, local)
        packet = _packet(*ends, redact(m.raw).encode('utf-8')[:MAX_PAYLOAD])
        seconds = int(m.at)
        micros = int((m.at - seconds) * 1_000_000)
        out.append(struct.pack('<IIII', seconds, micros, len(packet), len(packet)) + packet)
    return b''.join(out)
