"""The arithmetic behind the small calculators: MOS (E-model), SIP timers, digest and subnets."""

from __future__ import annotations

import hashlib
import ipaddress
from dataclasses import dataclass

# codec -> (Ie, Bpl) of ITU-T G.113 Appendix I: the codec's own impairment and how it stands loss
IMPAIRMENT = {
    'G.711': (0.0, 25.1),
    'G.729A': (11.0, 19.0),
    'G.723.1': (15.0, 16.1),
    'GSM-EFR': (5.0, 10.0),
    'iLBC': (11.0, 32.0),
}
R_MAX = 93.2  # the E-model's rating with default parameters and nothing impaired
JITTER_BUFFER = 2.0  # the buffer holds about twice the jitter
CODEC_DELAY_MS = 10.0
DELAY_KNEE_MS = 177.3  # past it the delay starts to hurt conversation
T2_MS = 4000  # the ceiling of a non-INVITE retransmission interval (RFC 3261)
TIMEOUT_FACTOR = 64  # Timers B and F: 64 x T1


def mos(codec: str, delay_ms: float, jitter_ms: float, loss_pct: float) -> tuple[float, float]:
    """The R factor and the MOS a call would have (simplified E-model, ITU-T G.107)."""
    ie, bpl = IMPAIRMENT[codec]
    delay = delay_ms + JITTER_BUFFER * jitter_ms + CODEC_DELAY_MS
    late = max(delay - DELAY_KNEE_MS, 0.0)
    r = R_MAX - (0.024 * delay + 0.11 * late) - (ie + (95 - ie) * loss_pct / (loss_pct + bpl))
    r = min(max(r, 0.0), 100.0)
    return r, 1 + 0.035 * r + r * (r - 60) * (100 - r) * 7e-6


def retransmissions(t1_ms: float, *, invite: bool) -> list[float]:
    """When a request with no answer is sent again over UDP, in ms after the first send.

    An INVITE doubles the interval each time; other requests stop doubling at T2. Both give up
    at 64 x T1, the last value returned."""
    limit = TIMEOUT_FACTOR * t1_ms
    times, at, gap = [], 0.0, t1_ms
    while at + gap < limit:
        at += gap
        times.append(at)
        gap = gap * 2 if invite else min(gap * 2, T2_MS)
    return [*times, limit]


def _hash(algorithm: str, text: str) -> str:
    name = 'sha256' if algorithm.upper().startswith('SHA-256') else 'md5'
    return hashlib.new(name, text.encode(), usedforsecurity=False).hexdigest()


def digest(
    user: str, realm: str, password: str, method: str, uri: str, nonce: str,
    *, qop: str = '', nc: str = '', cnonce: str = '', algorithm: str = 'MD5',
) -> str:  # fmt: skip
    """The `response` of a digest Authorization (RFC 2617 and 7616), to compare with a trace."""
    ha1 = _hash(algorithm, f'{user}:{realm}:{password}')
    ha2 = _hash(algorithm, f'{method}:{uri}')
    middle = f'{nonce}:{nc}:{cnonce}:{qop}' if qop else nonce
    return _hash(algorithm, f'{ha1}:{middle}:{ha2}')


@dataclass(frozen=True)
class Subnet:
    network: str
    mask: str
    broadcast: str
    first: str
    last: str
    hosts: int
    private: bool


def subnet(text: str) -> Subnet:
    """`192.168.1.10/24` or with a dotted mask. Raises `ValueError` on anything else."""
    net = ipaddress.ip_network(text.strip().replace(' ', '/'), strict=False)
    if net.version != 4:
        raise ValueError('IPv4 only')
    size = net.num_addresses
    edge = 0 if size <= 2 else 1  # /31 and /32 have no network or broadcast address to skip
    return Subnet(
        str(net), str(net.netmask), str(net.broadcast_address),
        str(net[edge]), str(net[size - 1 - edge]), max(size - 2 * edge, 1), net.is_private,
    )  # fmt: skip
