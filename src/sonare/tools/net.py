"""DNS and connectivity with only the stdlib: A/AAAA, SRV (minimal DNS client over UDP) and TCP.

Everything here blocks: the UI calls `check` with Ardor's `background()`.
"""

from __future__ import annotations

import ipaddress
import secrets
import socket
import ssl
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sonare.i18n import t
from sonare.tools.sip import valid_host

DNS_PORT = 53
TIMEOUT_S = 2.0
TYPE_SRV = 33
CLASS_IN = 1
HEADER = struct.Struct('!HHHHHH')
SRV_FIXED = struct.Struct('!HHH')  # priority, weight, port
RR_FIXED = struct.Struct('!HHIH')  # type, class, TTL, length
MAX_NAME_JUMPS = 32  # name compression: more than this is a loop
MAX_PORT = 65535
MAX_LABEL = 63
FLAG_RESPONSE = 0x8000
FLAG_TRUNCATED = 0x0200
FLAG_RECURSION = 0x0100
RCODE_MASK = 0x000F
RCODE_NXDOMAIN = 3
SRV_SERVICES = ('_sip._udp', '_sip._tcp', '_sips._tcp')
RESOLV_CONF = Path('/etc/resolv.conf')


class DnsError(Exception):
    """DNS response missing, malformed or with an error."""


@dataclass(frozen=True)
class Srv:
    priority: int
    weight: int
    port: int
    target: str


@dataclass(frozen=True)
class SrvAnswer:
    name: str  # _sip._udp.example.com
    records: tuple[Srv, ...]
    error: str = ''  # empty: query answered (no records means "does not exist")


@dataclass(frozen=True)
class Report:
    host: str
    port: int
    addresses: tuple[str, ...]
    resolve_error: str
    srv: tuple[SrvAnswer, ...]
    srv_note: str  # why SRV was not queried; empty when it was
    tcp_ms: float | None
    tcp_error: str


# ---------------------------------------------------------------- DNS packet


def build_query(name: str, qtype: int, ident: int) -> bytes:
    """A question, with recursion requested."""
    labels = name.rstrip('.').split('.')
    if not all(0 < len(label.encode()) <= MAX_LABEL for label in labels):
        raise DnsError(f'Invalid DNS name: {name}')
    question = b''.join(bytes([len(p.encode())]) + p.encode() for p in labels) + b'\0'
    return (
        HEADER.pack(ident, FLAG_RECURSION, 1, 0, 0, 0)
        + question
        + struct.pack('!HH', qtype, CLASS_IN)
    )


def read_name(data: bytes, offset: int) -> tuple[str, int]:
    """The name at `offset` (with compression) and where the record continues."""
    labels: list[str] = []
    end: int | None = None
    for _ in range(MAX_NAME_JUMPS):
        if offset >= len(data):
            raise DnsError('Nome cortado na resposta')
        size: int = data[offset]
        if size & 0xC0 == 0xC0:  # compression pointer
            if offset + 1 >= len(data):
                raise DnsError('Ponteiro cortado na resposta')
            end = offset + 2 if end is None else end
            low: int = data[offset + 1]
            offset = ((size & 0x3F) << 8) | low
            continue
        if size == 0:
            return '.'.join(labels), offset + 1 if end is None else end
        label = data[offset + 1 : offset + 1 + size]
        if len(label) != size:
            raise DnsError('Truncated label in the answer')
        labels.append(label.decode('ascii', 'replace'))
        offset += 1 + size
    raise DnsError('Compression loop in the answer')


def parse_srv(data: bytes, ident: int) -> tuple[Srv, ...]:
    """The response SRV records, in priority and weight order. An error becomes `DnsError`."""
    if len(data) < HEADER.size:
        raise DnsError('Resposta curta demais')
    got, flags, questions, answers, _, _ = HEADER.unpack_from(data)
    if got != ident or not flags & FLAG_RESPONSE:
        raise DnsError('Answer does not match the question')
    rcode = flags & RCODE_MASK
    if rcode == RCODE_NXDOMAIN:
        return ()
    if rcode:
        raise DnsError(f'O servidor DNS respondeu com erro (RCODE {rcode})')
    offset = HEADER.size
    for _ in range(questions):
        offset = read_name(data, offset)[1] + 4  # type and class
    records = _answers(data, offset, answers)
    if not records and flags & FLAG_TRUNCATED:
        raise DnsError('Resposta truncada (o servidor pediu TCP)')
    return tuple(sorted(records, key=lambda r: (r.priority, -r.weight)))


def _answers(data: bytes, offset: int, count: int) -> list[Srv]:
    records = []
    for _ in range(count):
        offset = read_name(data, offset)[1]
        if offset + RR_FIXED.size > len(data):
            raise DnsError('Registro cortado na resposta')
        rtype, _, _, size = (int(x) for x in RR_FIXED.unpack_from(data, offset))
        offset += RR_FIXED.size
        if offset + size > len(data):
            raise DnsError('Dados do registro cortados na resposta')
        if rtype == TYPE_SRV and size >= SRV_FIXED.size:
            priority, weight, port = SRV_FIXED.unpack_from(data, offset)
            target = read_name(data, offset + SRV_FIXED.size)[0]
            records.append(Srv(priority, weight, port, target))
        offset += size
    return records


def nameserver(path: Path = RESOLV_CONF) -> str | None:
    """The first resolver in `/etc/resolv.conf`; `None` on Windows or without the file."""
    if sys.platform == 'win32':
        return None
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    for line in text.splitlines():
        parts = line.split()
        if parts[:1] == ['nameserver'] and len(parts) > 1:
            return parts[1]
    return None


def query_srv(name: str, server: str, timeout: float = TIMEOUT_S) -> SrvAnswer:
    ident = secrets.randbits(16)
    family = socket.AF_INET6 if ':' in server else socket.AF_INET
    try:
        packet = build_query(name, TYPE_SRV, ident)
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.sendto(packet, (server.split('%', 1)[0], DNS_PORT))
            data = sock.recv(4096)
        return SrvAnswer(name, parse_srv(data, ident))
    except TimeoutError:
        return SrvAnswer(name, (), t('The resolver {server} did not respond', server=server))
    except (OSError, DnsError) as exc:
        return SrvAnswer(name, (), str(exc) or type(exc).__name__)


# ---------------------------------------------------------------- addresses and TCP


def parse_target(host: str, port: str) -> tuple[str, int]:
    """Validates what the user typed. Raises `ValueError` with the message."""
    host = host.strip().strip('[]')
    if not host:
        raise ValueError(t('Type a host'))
    if not valid_host(host):
        raise ValueError(t('Invalid host: {host}', host=host))
    text = port.strip()
    if not text.isdigit() or not 1 <= int(text) <= MAX_PORT:
        raise ValueError(t('The port must be between 1 and 65535'))
    return host, int(text)


def resolve(host: str) -> tuple[str, ...]:
    """IPv4 and IPv6 addresses of the host, without repeats, in system order."""
    found = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return tuple(dict.fromkeys(str(info[4][0]) for info in found))


def tcp_connect(host: str, port: int, timeout: float = TIMEOUT_S) -> float:
    """Milliseconds until TCP connects; an error propagates as `OSError`."""
    started = time.monotonic()
    with socket.create_connection((host, port), timeout=timeout):
        return (time.monotonic() - started) * 1000


def check(host: str, port: int) -> Report:
    """Resolves, queries the SIP SRVs and tests TCP. No exception escapes."""
    addresses: tuple[str, ...] = ()
    resolve_error = ''
    try:
        addresses = resolve(host)
    except OSError as exc:
        resolve_error = t('Could not resolve: {error}', error=exc)
    srv: tuple[SrvAnswer, ...] = ()
    server = nameserver()
    if _is_ip(host):
        note = t('SRV does not apply to an IP address')
    elif server is None:
        note = t('SRV is not available on this platform (system resolver unknown)')
    else:
        note = ''
        srv = tuple(query_srv(f'{service}.{host}', server) for service in SRV_SERVICES)
    tcp_ms, tcp_error = None, ''
    try:
        tcp_ms = tcp_connect(host, port)
    except OSError as exc:
        tcp_error = str(exc) or type(exc).__name__
    return Report(host, port, addresses, resolve_error, srv, note, tcp_ms, tcp_error)


# ---------------------------------------------------------------- TLS and STUN


@dataclass(frozen=True)
class TlsReport:
    host: str
    port: int
    error: str = ''  # why the certificate or the handshake was refused
    version: str = ''
    cipher: str = ''
    subject: str = ''
    issuer: str = ''
    expires: str = ''
    days_left: int | None = None
    names: tuple[str, ...] = ()


def _name(parts: Any) -> str:
    """`commonName` of a certificate subject or issuer, else its first field."""
    pairs = [pair for group in parts or () for pair in group]
    return next((v for k, v in pairs if k == 'commonName'), pairs[0][1] if pairs else '')


def tls_check(host: str, port: int, timeout: float = TIMEOUT_S) -> TlsReport:
    """Handshake checking the certificate against the system's authorities. Never raises."""
    context = ssl.create_default_context()
    try:
        with (
            socket.create_connection((host, port), timeout=timeout) as raw,
            context.wrap_socket(raw, server_hostname=host) as tls,
        ):
            cert, cipher = tls.getpeercert() or {}, tls.cipher()
            version = tls.version() or ''
    except ssl.SSLCertVerificationError as exc:
        return TlsReport(host, port, t('Certificate refused: {why}', why=exc.verify_message))
    except (OSError, ssl.SSLError) as exc:
        return TlsReport(host, port, str(exc) or type(exc).__name__)
    expires = str(cert.get('notAfter', ''))
    left = int((ssl.cert_time_to_seconds(expires) - time.time()) // 86400) if expires else None
    names = tuple(str(v) for k, v in cert.get('subjectAltName', ()) if k == 'DNS')
    return TlsReport(
        host, port, '', version, cipher[0] if cipher else '',
        _name(cert.get('subject')), _name(cert.get('issuer')), expires, left, names,
    )  # fmt: skip


STUN_PORT = 3478
STUN_MAGIC = 0x2112A442
STUN_BINDING, STUN_SUCCESS = 0x0001, 0x0101
MAPPED, XOR_MAPPED = 0x0001, 0x0020
IPV4 = 1


@dataclass(frozen=True)
class NatReport:
    server: str
    local: str  # the address this machine sent from
    public: str  # how the STUN server saw it; empty with `error`
    error: str = ''

    @property
    def behind_nat(self) -> bool:
        return bool(self.public) and self.public.rsplit(':', 1)[0] != self.local.rsplit(':', 1)[0]


def parse_stun(data: bytes, ident: bytes) -> str:
    """`ip:port` of the mapped address in a Binding success. Raises `ValueError` otherwise."""
    if len(data) < 20:
        raise ValueError(t('Short STUN answer'))
    kind, size, magic = struct.unpack_from('!HHI', data)
    if kind != STUN_SUCCESS or magic != STUN_MAGIC or data[8:20] != ident:
        raise ValueError(t('Not the answer to this STUN request'))
    offset, end = 20, min(20 + size, len(data))
    while offset + 4 <= end:
        attribute, length = struct.unpack_from('!HH', data, offset)
        value = data[offset + 4 : offset + 4 + length]
        if attribute in (MAPPED, XOR_MAPPED) and len(value) >= 8 and value[1] == IPV4:
            port, address = struct.unpack_from('!HI', value, 2)
            if attribute == XOR_MAPPED:
                port, address = port ^ (STUN_MAGIC >> 16), address ^ STUN_MAGIC
            return f'{ipaddress.IPv4Address(address)}:{port}'
        offset += 4 + length + (-length % 4)
    raise ValueError(t('The STUN answer has no IPv4 address'))


def stun(server: str, timeout: float = TIMEOUT_S) -> NatReport:
    """Asks a STUN server how it sees this machine. Never raises."""
    host, _, port = server.strip().rpartition(':') if ':' in server else (server.strip(), '', '')
    ident = secrets.token_bytes(12)
    request = struct.pack('!HHI', STUN_BINDING, 0, STUN_MAGIC) + ident
    local = ''
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.connect((host, int(port) if port.isdigit() else STUN_PORT))
            local = '{}:{}'.format(*sock.getsockname())
            sock.send(request)
            return NatReport(server, local, parse_stun(sock.recv(2048), ident))
    except TimeoutError:
        return NatReport(server, local, '', t('The STUN server did not respond'))
    except (OSError, ValueError) as exc:
        return NatReport(server, local, '', str(exc) or type(exc).__name__)


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True
