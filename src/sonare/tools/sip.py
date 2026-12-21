"""SIP URI and SIP message parsers: pure functions returning frozen dataclasses.

`parse_uri`, `parse_sdp` and `parse_message` are the public interface (diagnostics uses it).
Invalid input raises `ValueError` with the message for the user.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import unquote

from sonare.i18n import t
from sonare.tools.sdp import Sdp, parse_sdp

__all__ = ['SipMessage', 'SipUri', 'parse_message', 'parse_sdp', 'parse_uri']

_LABEL = r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?'
_HOSTNAME = re.compile(rf'(?=.{{1,253}}$){_LABEL}(?:\.{_LABEL})*\.?')
_TEL_NUMBER = re.compile(r'\+?[0-9A-Fa-f*#().\-]+')
_REQUEST = re.compile(r'([A-Z][A-Z-]*) (\S+) SIP/2\.0')
_RESPONSE = re.compile(r'SIP/2\.0 ([1-6][0-9]{2})(?: (.*))?')
MAX_PORT = 65535
# compact header forms (RFC 3261 and common extensions)
COMPACT = {
    'i': 'Call-ID',
    'm': 'Contact',
    'f': 'From',
    't': 'To',
    'v': 'Via',
    'l': 'Content-Length',
    'c': 'Content-Type',
    'k': 'Supported',
    's': 'Subject',
    'e': 'Content-Encoding',
    'o': 'Event',
    'r': 'Refer-To',
    'b': 'Referred-By',
    'x': 'Session-Expires',
    'u': 'Allow-Events',
}


@dataclass(frozen=True)
class SipUri:
    scheme: str  # sip, sips, tel
    user: str  # the number, in tel:
    has_password: bool  # the password never leaves here
    host: str  # empty in tel:
    port: int | None
    params: tuple[tuple[str, str], ...]
    headers: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SipMessage:
    first_line: str
    method: str | None  # requests
    uri: str | None
    code: int | None  # responses
    reason: str
    headers: tuple[tuple[str, str], ...]  # compact names already expanded, in message order
    body: str
    sdp: Sdp | None
    errors: tuple[str, ...]

    def header(self, name: str) -> str | None:
        """The first value of the header, case-insensitive."""
        wanted = name.lower()
        return next((v for n, v in self.headers if n.lower() == wanted), None)


# ---------------------------------------------------------------- URI


def parse_uri(text: str) -> SipUri:
    """`sip:1001:secret@pbx:5060;transport=tcp?Subject=hi`, `sips:...`, `tel:+551140028922`.

    Also accepts the form with a name and angle brackets: `"Ana" <sip:ana@pbx>`.
    """
    uri = text.strip()
    if '<' in uri:
        if '>' not in uri:
            raise ValueError(t('Missing ">" closing the URI'))
        uri = uri.split('<', 1)[1].split('>', 1)[0].strip()
    if not uri:
        raise ValueError(t('Type a URI'))
    scheme, colon, rest = uri.partition(':')
    scheme = scheme.lower()
    if not colon or scheme not in ('sip', 'sips', 'tel'):
        raise ValueError(t('Unknown scheme: the URI must start with sip:, sips: or tel:'))
    if any(c.isspace() for c in rest):
        raise ValueError(t('The URI cannot contain spaces'))
    if scheme == 'tel':
        return _tel(rest)
    rest, _, query = rest.partition('?')
    userinfo, at, hostpart = rest.rpartition('@')
    if not at:
        hostpart = userinfo or hostpart
        userinfo = ''
    if at and not userinfo:
        raise ValueError(t('Empty user before "@"'))
    user, has_colon, password = userinfo.partition(':')
    hostport, *raw_params = hostpart.split(';')
    host, port = _hostport(hostport)
    return SipUri(
        scheme, unquote(user), bool(has_colon and password), host, port,
        _pairs(raw_params), _pairs(query.split('&')) if query else (),
    )  # fmt: skip


def _tel(rest: str) -> SipUri:
    number, *raw_params = rest.split(';')
    if not number:
        raise ValueError(t('Missing number after tel:'))
    if not _TEL_NUMBER.fullmatch(number):
        raise ValueError(t('Invalid number: {number}', number=number))
    params = _pairs(raw_params)
    if not number.startswith('+') and not any(k.lower() == 'phone-context' for k, _ in params):
        raise ValueError(t('A local number needs the phone-context parameter (or start with +)'))
    return SipUri('tel', number, False, '', None, params, ())


def _hostport(text: str) -> tuple[str, int | None]:
    if not text:
        raise ValueError(t('Missing host'))
    if text.startswith('['):
        end = text.find(']')
        if end < 0:
            raise ValueError(t('IPv6 without the closing "]"'))
        host, tail = text[1:end], text[end + 1 :]
        if tail and not tail.startswith(':'):
            raise ValueError(t('Junk after IPv6: {tail}', tail=tail))
        port_text = tail[1:] if tail else None
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            raise ValueError(t('Invalid IPv6: {host}', host=host)) from None
        return host, _port(port_text)
    host, colon, port_text = text.partition(':')
    if not valid_host(host):
        raise ValueError(t('Invalid host: {host}', host=host or t('(empty)', ctx='masc')))
    return host, _port(port_text if colon else None)


def _port(text: str | None) -> int | None:
    if text is None:
        return None
    if not text.isdigit() or not 1 <= int(text) <= MAX_PORT:
        raise ValueError(t('Invalid port: {port}', port=text or t('(empty)')))
    return int(text)


def _pairs(items: list[str]) -> tuple[tuple[str, str], ...]:
    found = []
    for item in items:
        if not item:
            raise ValueError(t('Empty parameter (";" or "&" left over)'))
        name, _, value = item.partition('=')
        found.append((unquote(name), unquote(value)))
    return tuple(found)


def valid_host(host: str) -> bool:
    """DNS name, IPv4 or IPv6 (without brackets)."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return bool(_HOSTNAME.fullmatch(host)) and not host.replace('.', '').isdigit()
    return True


# ---------------------------------------------------------------- message


def parse_message(text: str) -> SipMessage:
    """First line, headers and body of a pasted or captured SIP message (`SipMsg.raw`).

    The SDP body goes through `parse_sdp`. A header line without ":" becomes `errors`.
    """
    lines = text.replace('\r\n', '\n').lstrip('\n').split('\n')
    first = lines[0].strip()
    if not first:
        raise ValueError(t('Paste a SIP message'))
    method = uri = None
    code = None
    reason = ''
    if match := _REQUEST.fullmatch(first):
        method, uri = match.groups()
    elif match := _RESPONSE.fullmatch(first):
        code, reason = int(match.group(1)), match.group(2) or ''
    else:
        raise ValueError(
            t('The first line is neither a request ("INVITE sip:... SIP/2.0") nor a response')
        )
    headers, errors, rest = _headers(lines[1:])
    body = '\n'.join(rest)
    sdp = None
    content_type = next((v for n, v in headers if n.lower() == 'content-type'), '')
    if body.strip() and ('application/sdp' in content_type.lower() or body.startswith('v=')):
        try:
            sdp = parse_sdp(body)
        except ValueError as exc:
            errors.append(t('SDP body: {error}', error=exc))
    return SipMessage(first, method, uri, code, reason, tuple(headers), body, sdp, tuple(errors))


def _headers(lines: list[str]) -> tuple[list[tuple[str, str]], list[str], list[str]]:
    """Headers up to the blank line (folded lines join the previous one); the rest is the body."""
    headers: list[tuple[str, str]] = []
    errors: list[str] = []
    for index, line in enumerate(lines):
        if not line.strip():
            return headers, errors, lines[index + 1 :]
        if line[0] in ' \t' and headers:
            name, value = headers[-1]
            headers[-1] = (name, f'{value} {line.strip()}')
            continue
        name, colon, value = line.partition(':')
        if not colon or not name.strip():
            errors.append(
                t('Line {n} is not a header: {line}', n=index + 2, line=line.strip()[:60])
            )
            continue
        name = name.strip()
        headers.append((COMPACT.get(name.lower(), name) if len(name) == 1 else name, value.strip()))
    return headers, errors, []
