"""The URI, SDP and SIP message inspectors: read the state text and show what was found."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Badge,
    Card,
    Column,
    DescriptionList,
    Grid,
    Input,
    Row,
    Switch,
    Text,
    TextArea,
)

from sonare.i18n import t
from sonare.tools.sdp import parse_sdp, problems
from sonare.tools.sip import parse_message, parse_uri
from sonare.tools.state import ToolsState

if TYPE_CHECKING:
    from sonare.state import Sonare
    from sonare.tools.sdp import Media, Sdp


def _pairs(items: tuple[tuple[str, str], ...]) -> str:
    return '; '.join(f'{k}={v}' if v else k for k, v in items) or '—'


def uri_tab(s: Sonare):
    ts = s.tools
    yield Input(
        ts.uri, label='URI', placeholder=t('sip:1001@pbx.example.com:5060;transport=tcp'),
        key='uri-input', clearable=True,
    )  # fmt: skip
    if not ts.uri.value.strip():
        yield Text(
            t('Accepts sip:, sips: and tel:, also in the form "Name" <sip:...>.'),
            size='sm',
            muted=True,
        )
        return
    try:
        uri = parse_uri(ts.uri.value)
    except ValueError as exc:
        yield Alert(t('Invalid URI'), str(exc), tone='destructive', key='uri-error')
        return
    password = t('present (not shown)') if uri.has_password else t('no')
    default_port = '5061' if uri.scheme == 'sips' else '5060'
    port = str(uri.port) if uri.port is not None else t('default ({port})', port=default_port)
    rows = {t('Scheme'): uri.scheme}
    if uri.scheme == 'tel':
        rows |= {t('Number'): uri.user}
    else:
        rows |= {
            t('User'): uri.user or '—',
            t('Password'): password,
            t('Host'): uri.host,
            t('Port'): port,
        }
    rows |= {t('Parameters'): _pairs(uri.params), 'Headers': _pairs(uri.headers)}
    with Card(pad=3, key='uri-result'):
        yield DescriptionList(rows)


def sdp_tab(s: Sonare):
    ts = s.tools
    yield TextArea(
        ts.sdp, label='SDP', rows=8, key='sdp-input',
        placeholder='v=0\no=- 1 1 IN IP4 203.0.113.5\ns=-\nc=IN IP4 203.0.113.5\n...',
    )  # fmt: skip
    yield Switch(
        ToolsState.behind_nat, t('This SDP leaves from behind NAT'), key='sdp-nat',
        description=t('Turns on the private IP warning in c=.'),
    )  # fmt: skip
    if not ts.sdp.value.strip():
        return
    try:
        sdp = parse_sdp(ts.sdp.value)
    except ValueError as exc:
        yield Alert(t('Invalid SDP'), str(exc), tone='destructive', key='sdp-error')
        return
    yield from sdp_view(sdp, problems(sdp, behind_nat=ts.behind_nat, codecs=s.codecs))


def sdp_view(sdp: Sdp, found: tuple[str, ...]):
    """Problems first, then the session and each media."""
    if found:
        for index, problem in enumerate(found):
            yield Alert(problem, tone='warning', key=f'sdp-problem-{index}')
    else:
        yield Alert(t('No common problem found'), tone='success', key='sdp-ok')
    o = sdp.origin
    origin = (
        t(
            '{address} · session {session} v{version}',
            address=o.address,
            session=o.session_id,
            version=o.version,
        )
        if o is not None
        else '—'
    )
    yield _compact(
        [
            (t('Origin (o=)'), origin),
            (t('Session (s=)'), sdp.session or '—'),
            (t('Connection (c=)'), sdp.connection or '—'),
            (t('Direction'), sdp.direction or t('sendrecv (default)')),
        ]
    )
    for index, media in enumerate(sdp.media):
        yield media_card(media, index)


def _compact(rows: list[tuple[str, object]]):
    """Pairs in two columns: half the height of a single list."""
    with Grid(cols=2, gap=4):
        yield DescriptionList(rows[0::2])
        yield DescriptionList(rows[1::2])


def media_card(m: Media, index: int):
    with Card(pad=3, key=f'sdp-media-{index}'), Column(gap=2):
        with Row(gap=2, align='center'):
            yield Text(m.kind, weight='semibold')
            yield Badge(m.proto, tone='outline')
            if m.port == 0:
                yield Badge(t('port 0'), tone='destructive')
        yield _compact(
            [
                (t('Port'), m.port),
                ('ptime', f'{m.ptime} ms' if m.ptime is not None else '—'),
                (t('Connection (c=)'), m.connection or t("the session's")),
                (t('ICE candidates'), len(m.candidates) or t('none')),
                (t('Direction'), m.direction or t("the session's")),
                (t('Encryption'), t('yes (crypto or fingerprint)') if m.crypto else t('no')),
            ]
        )
        for f in m.formats:
            line = f'{f.payload}  {f.name or t("(dynamic, no rtpmap)")}'
            yield Text(f'{line} · {f.fmtp}' if f.fmtp else line, size='xs', mono=True)
        for candidate in m.candidates:
            yield Text(candidate, size='xs', mono=True, muted=True, truncate=True)


def message_tab(s: Sonare):
    ts = s.tools
    yield TextArea(
        ts.message, label=t('SIP message'), rows=8, key='message-input',
        placeholder='INVITE sip:1002@pbx SIP/2.0\nVia: ...\n\nv=0...',
    )  # fmt: skip
    if not ts.message.value.strip():
        return
    try:
        msg = parse_message(ts.message.value)
    except ValueError as exc:
        yield Alert(t('Invalid message'), str(exc), tone='destructive', key='message-error')
        return
    kind = (
        t('Request {method}', method=msg.method)
        if msg.method is not None
        else t('Response {code} {reason}', code=msg.code, reason=msg.reason).strip()
    )
    with Row(gap=2, align='center'):
        yield Badge(kind, tone='outline')
        yield Text(msg.first_line, mono=True, size='sm', truncate=True)
    for index, error in enumerate(msg.errors):
        yield Alert(error, tone='warning', key=f'message-problem-{index}')
    if msg.headers:
        with Card(pad=3, title='Headers'):
            yield DescriptionList(msg.headers)
    if msg.sdp is not None:
        yield Text(t('SDP body'), weight='semibold')
        yield Switch(ToolsState.behind_nat, t('This SDP leaves from behind NAT'), key='message-nat')
        yield from sdp_view(msg.sdp, problems(msg.sdp, behind_nat=ts.behind_nat, codecs=s.codecs))
    elif msg.body.strip():
        yield Text(msg.body, mono=True, size='xs')
