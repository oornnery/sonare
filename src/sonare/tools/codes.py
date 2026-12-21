"""Reference of real-world SIP response codes: meaning and probable cause."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from sonare.i18n import t


@dataclass(frozen=True)
class Code:
    code: int
    phrase: str
    meaning: str
    cause: str


CODES = tuple(
    Code(*row)
    for row in (
        (100, 'Trying', t('Request received; the next hop is working on it.'), t('Normal.')),
        (180, 'Ringing', t('The destination is ringing.'), t('Normal.')),
        (
            181,
            'Call Is Being Forwarded',
            t('The call was forwarded.'),
            t('Follow-me or forwarding on the PBX.'),
        ),
        (182, 'Queued', t('The call went into a queue.'), t('Support queue or IVR.')),
        (
            183,
            'Session Progress',
            t('There is media before answer (early media).'),
            t('Ringback tone or announcement from the carrier.'),
        ),
        (200, 'OK', t('Success.'), t('Normal.')),
        (202, 'Accepted', t('Accepted to be processed later.'), t('REFER (transfer) accepted.')),
        (
            300,
            'Multiple Choices',
            t('The destination has several addresses.'),
            t('Choose one of the Contacts.'),
        ),
        (
            301,
            'Moved Permanently',
            t('The user has permanently moved to another address.'),
            t('Update the URI.'),
        ),
        (
            302,
            'Moved Temporarily',
            t('Temporary redirect to another Contact.'),
            t('Follow-me; the client must redo the call to the Contact.'),
        ),
        (
            305,
            'Use Proxy',
            t('The request must go through the indicated proxy.'),
            t('Outbound proxy missing.'),
        ),
        (400, 'Bad Request', t('Malformed message.'), t('Invalid header or wrong syntax.')),
        (
            401,
            'Unauthorized',
            t('The registrar asks for authentication.'),
            t('Normal on the first REGISTER; if it repeats, wrong user or password.'),
        ),
        (
            402,
            'Payment Required',
            t('Reserved; some carriers use it for lack of credit.'),
            t('Account has no balance.'),
        ),
        (
            403,
            'Forbidden',
            t('Refused, and authenticating again does not help.'),
            t('Wrong password, IP not allowed or destination blocked in the dial plan.'),
        ),
        (
            404,
            'Not Found',
            t('The user does not exist in this domain.'),
            t('Wrong number or extension, or a domain other than expected.'),
        ),
        (
            405,
            'Method Not Allowed',
            t('The method is not accepted by this destination.'),
            t('Server does not accept OPTIONS, MESSAGE or SUBSCRIBE.'),
        ),
        (
            406,
            'Not Acceptable',
            t('The requested content is not acceptable.'),
            t('Incompatible Accept.'),
        ),
        (
            407,
            'Proxy Authentication Required',
            t('The proxy asks for authentication.'),
            t('Normal on the first INVITE; if it repeats, wrong credentials.'),
        ),
        (
            408,
            'Request Timeout',
            t('Nobody answered in time.'),
            t('Destination is off, firewall or NAT blocking, server down.'),
        ),
        (410, 'Gone', t('The user existed but no longer exists.'), t('Number disabled.')),
        (
            413,
            'Request Entity Too Large',
            t('Message too large.'),
            t('SDP too large for UDP; use TCP.'),
        ),
        (414, 'Request-URI Too Long', t('The request URI is too long.'), t('Malformed URI.')),
        (
            415,
            'Unsupported Media Type',
            t('The body type is not accepted.'),
            t('Content-Type the server does not understand.'),
        ),
        (
            416,
            'Unsupported URI Scheme',
            t('URI scheme not accepted.'),
            t('sips: or tel: not supported.'),
        ),
        (
            420,
            'Bad Extension',
            t('Extension required in Require is not supported.'),
            t('Require: 100rel or timer not supported by the other side.'),
        ),
        (
            421,
            'Extension Required',
            t('The server requires an extension.'),
            t('Enable PRACK (100rel) or the session timer.'),
        ),
        (
            422,
            'Session Interval Too Small',
            t('Session-Expires too small.'),
            t('Increase the session timer.'),
        ),
        (
            423,
            'Interval Too Brief',
            t('REGISTER Expires too short.'),
            t('Increase the registration time.'),
        ),
        (
            480,
            'Temporarily Unavailable',
            t('The destination exists but is not available.'),
            t('Extension not registered or in do-not-disturb.'),
        ),
        (
            481,
            'Call/Transaction Does Not Exist',
            t('There is no dialog or transaction with this data.'),
            t('BYE or re-INVITE for a call already ended; NAT changing ports.'),
        ),
        (
            482,
            'Loop Detected',
            t('The request came back to a server it already passed through.'),
            t('Routing loop in the PBX.'),
        ),
        (483, 'Too Many Hops', t('Max-Forwards reached zero.'), t('Routing loop.')),
        (484, 'Address Incomplete', t('Incomplete number.'), t('Missing digits.')),
        (485, 'Ambiguous', t('The address matches more than one destination.'), t('Dial plan.')),
        (486, 'Busy Here', t('The destination is busy.'), t('On another call or declined.')),
        (
            487,
            'Request Terminated',
            t('The request was cancelled.'),
            t('The caller gave up (CANCEL) before answer.'),
        ),
        (
            488,
            'Not Acceptable Here',
            t('The offered session is not accepted.'),
            t('No common codec, or SRTP required on one side only.'),
        ),
        (
            489,
            'Bad Event',
            t('The event requested in SUBSCRIBE is not accepted.'),
            t('Presence or BLF not enabled on the server.'),
        ),
        (
            491,
            'Request Pending',
            t('Another request is already in progress in the dialog.'),
            t('Crossed re-INVITE; try again.'),
        ),
        (493, 'Undecipherable', t('The encrypted body could not be read.'), t('S/MIME.')),
        (494, 'Security Agreement Required', t('Requires a security agreement.'), t('IMS.')),
        (500, 'Server Internal Error', t('Server error.'), t('PBX or carrier failure.')),
        (
            501,
            'Not Implemented',
            t('The method is not implemented.'),
            t('Old or limited server.'),
        ),
        (
            502,
            'Bad Gateway',
            t('A gateway received an invalid response.'),
            t('Trunk with a problem.'),
        ),
        (
            503,
            'Service Unavailable',
            t('Server overloaded or under maintenance.'),
            t('Trunk down, channel limit reached or no route available.'),
        ),
        (
            504,
            'Server Time-out',
            t('A server further on did not respond.'),
            t('Trunk or DNS slow.'),
        ),
        (505, 'Version Not Supported', t('SIP version not supported.'), t('Not SIP/2.0.')),
        (513, 'Message Too Large', t('Message too large.'), t('Use TCP.')),
        (
            580,
            'Precondition Failure',
            t('QoS precondition not met.'),
            t('Carrier network.'),
        ),
        (
            600,
            'Busy Everywhere',
            t('Busy on all destinations.'),
            t('All devices busy.'),
        ),
        (603, 'Decline', t('The destination declined the call.'), t('Explicit rejection.')),
        (
            604,
            'Does Not Exist Anywhere',
            t('The user does not exist anywhere.'),
            t('Nonexistent number.'),
        ),
        (
            606,
            'Not Acceptable',
            t('No aspect of the session is acceptable.'),
            t('Incompatible media.'),
        ),
        (607, 'Unwanted', t('Unwanted call (spam).'), t('Blocked by the destination.')),
        (
            608,
            'Rejected',
            t('Rejected by an intermediary.'),
            t('Carrier call filter.'),
        ),
    )
)


def _fold(text: str) -> str:
    """Accent- and case-insensitive: "autenticacao" finds "autenticação"."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(c for c in decomposed if not unicodedata.combining(c))


def search(query: str) -> tuple[Code, ...]:
    """By code (`48` finds 480 to 489) or by text in the phrase, meaning or cause."""
    needle = _fold(query.strip())
    if not needle:
        return CODES
    if needle.isdigit():
        return tuple(c for c in CODES if str(c.code).startswith(needle))
    return tuple(c for c in CODES if needle in _fold(f'{c.phrase} {c.meaning} {c.cause}'))


def describe(code: int) -> str:
    """The code's phrase, or its class's when it is not in the table."""
    known = next((c for c in CODES if c.code == code), None)
    if known is not None:
        return known.phrase
    return CLASSES.get(code // 100, t('Unknown'))


CLASSES = {
    1: t('Provisional'),
    2: t('Success'),
    3: t('Redirection'),
    4: t('Client error'),
    5: t('Server error'),
    6: t('Global failure'),
}
