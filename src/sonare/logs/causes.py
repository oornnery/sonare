"""The probable cause of a log line, in plain words: SIP error responses and failures."""

from __future__ import annotations

import re

from sonare.i18n import t

_CODE = re.compile(
    r'SIP/2\.0 (\d{3})|: ([1-6]\d\d) \S'
)  # SIP response or `Ramal 1001: 403 Forbidden`
_ACCOUNT = t(' Check the account.')
_NETWORK = t(' Check the server, port and transport of the account, and the firewall.')
CODES = {
    401: t(
        'The server asked for authentication and did not accept the credentials: user or password.'
    )
    + _ACCOUNT,
    403: t(
        'The server refused the request: wrong password, user without permission or '
        'unauthorized IP.'
    )
    + _ACCOUNT,
    404: t(
        'The destination does not exist on this server: wrong number or extension, '
        'or a changed domain.'
    ),
    405: t('The server does not accept this kind of request (method).'),
    407: t(
        'The proxy asked for authentication and did not accept the credentials: user or password.'
    )
    + _ACCOUNT,
    408: t('Nobody answered in time: destination offline, or firewall/NAT on the way.'),
    410: t('The destination existed but is no longer on this server.'),
    415: t('The other side does not understand the message body format.'),
    420: t('The other side does not support a requested extension (PRACK, session timer).')
    + _ACCOUNT,
    421: t('The other side requires an extension that was not offered (PRACK, session timer).')
    + _ACCOUNT,
    422: t('The requested session timer is too short for the server.') + _ACCOUNT,
    423: t('The registration interval is too short for the server: increase the expiry.')
    + _ACCOUNT,
    480: t('The destination exists but is not available now: not registered or in do-not-disturb.'),
    481: t('The other side does not recognize the dialog (the call already ended on its side).'),
    482: t('The request came back to the same server: routing loop in the proxy.'),
    483: t('The request went through too many proxies: routing loop.'),
    484: t('The number is incomplete.'),
    486: t('The destination is busy.'),
    487: t('The call was cancelled before it was answered.'),
    488: t('The other side did not accept the media: no common codec or a different SRTP.')
    + _ACCOUNT,
    489: t('The server does not accept this subscription (BLF, presence or voicemail).'),
    491: t('Both sides asked for a change at the same time; try again.'),
    500: t('Internal server error.'),
    501: t('The server does not implement this request.'),
    502: t('A gateway on the way received an invalid response from the next server.'),
    503: t('The server is down, overloaded or has no route to the destination.'),
    504: t('A server on the way did not get a response from the next one in time.'),
    600: t('The destination is busy on all devices.'),
    603: t('The destination declined the call.'),
    604: t('The destination does not exist anywhere.'),
    606: t('The destination accepts none of what was offered (media or extensions).'),
}
CLASSES = {
    4: t('The request was refused by the other side (request error).'),
    5: t('The server failed to handle the request.'),
    6: t('The destination rejected the request for good.'),
}
PATTERNS = (
    (
        re.compile(r'time ?out|timed out|no OPTIONS answer', re.I),
        t('No response from the server.') + _NETWORK,
    ),
    (re.compile(r'refused|recusad', re.I), t('The server refused the connection.') + _NETWORK),
    (
        re.compile(r'resolve|getaddrinfo|name or service|dns', re.I),
        t('Could not find the server address (DNS): check the server name in the account.'),
    ),
    (
        re.compile(r'certificate|tls|ssl', re.I),
        t('The secure connection (TLS) failed: invalid certificate or a port without TLS.')
        + _ACCOUNT,
    ),
    (
        re.compile(r'unreachable|no route|network is down', re.I),
        t("No network path to the server: check this computer's connection."),
    ),
    (
        re.compile(r'address already in use|bind', re.I),
        t('The local SIP port is already in use by another program.'),
    ),
    (
        re.compile(r'RTP: nothing received'),
        t(
            'Audio only goes one way: NAT or firewall blocking RTP back, or the '
            'other side sending to the wrong address.'
        ),
    ),
)


def code_of(text: str) -> int | None:
    found = _CODE.search(text)
    return int(found[1] or found[2]) if found else None


def probable(text: str, code: int | None = None, level: str = 'info') -> str:
    """The explanation of the line, or '' when there is nothing to say (requests, success
    responses)."""
    named = level in ('error', 'warning') and next(
        (cause for pattern, cause in PATTERNS if pattern.search(text)), ''
    )
    if named:  # "503 (SSL certificate verification error)": the text says more than the code
        return named
    code = code if code is not None else code_of(text)
    if code is not None:
        return CODES.get(code) or (CLASSES.get(code // 100, '') if code >= 400 else '')
    return ''
