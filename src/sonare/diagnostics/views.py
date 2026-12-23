"""The pieces of a call's diagnostics: the signaling ladder and the RTP report.

History uses them both for the call in progress and the ended one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ardor import (
    Badge,
    Button,
    Card,
    Column,
    DescriptionList,
    Element,
    Empty,
    Html,
    LineChart,
    Row,
    Spacer,
    Tabs,
    Text,
)
from simple_phone import redact

from sonare.diagnostics import export, highlight
from sonare.diagnostics.state import DiagState
from sonare.fmt import measured
from sonare.i18n import t
from sonare.paths import ASSETS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.telephony.models import Digit, RtpSample, SipMsg

LADDER_CSS = (ASSETS / 'css' / 'ladder.css').read_text(encoding='utf-8')
CHART_POINTS = 120
METHODS = {'rfc4733': 'RFC 4733', 'info': 'SIP INFO', 'inband': 'in-band'}
LEVELS = {'all': (), 'warning': ('warning', 'error'), 'error': ('error',)}


def tone_of(message: SipMsg) -> str:
    """The arrow color: request, provisional, ringing, success or failure."""
    if message.code is None:
        return 'request'
    if message.code in (180, 183):
        return 'ringing'
    return {1: 'info', 2: 'success', 3: 'warning'}.get(message.code // 100, 'destructive')


@dataclass(frozen=True)
class Line:
    """A ladder row: a SIP message (with `index`), the RTP or a DTMF."""

    at: float
    label: str
    outgoing: bool
    kind: str  # sip, rtp or dtmf
    tone: str
    index: int | None = None


def digit_label(x: Digit) -> str:
    lasted = '' if x.duration_ms is None else f' · {x.duration_ms} ms'
    return f'DTMF {x.digit} · {METHODS.get(x.method, x.method)}{lasted}'


def trace_lines(
    messages: Sequence[SipMsg],
    samples: Sequence[RtpSample] = (),
    digits: Sequence[Digit] = (),
    *,
    ended: bool = False,
) -> list[Line]:
    """The call trace in time order: SIP, the RTP (start and end) and the DTMFs, whatever exists."""
    lines = [
        Line(m.at, m.label + (' (SDP)' if m.has_sdp else ''), m.outgoing, 'sip', tone_of(m), i)
        for i, m in enumerate(messages)
    ]
    flowing = (
        (t('RTP sent'), True, next((x for x in samples if x.tx_packets), None)),
        (t('RTP received'), False, next((x for x in samples if x.rx_packets), None)),
    )
    lines += [
        Line(x.at, f'{label} · {x.codec}', out, 'rtp', 'rtp') for label, out, x in flowing if x
    ]
    if ended and len(samples) > 1:
        lines.append(Line(samples[-1].at, t('RTP end'), False, 'rtp', 'rtp'))
    lines += [Line(x.at, digit_label(x), x.sent, 'dtmf', 'dtmf') for x in digits]
    return sorted(lines, key=lambda line: line.at)


def ladder(
    selected: int,
    lines: Sequence[Line],
    messages: Sequence[SipMsg],
    parties: tuple[tuple[str, str], tuple[str, str]],
    prefix: str = '',  # a second ladder on the same screen needs its own keys
):
    # two lanes, as in a softphone: this side and the other (first pair; the rest go in the label)
    peers = list(dict.fromkeys(m.peer for m in messages))
    center = ['25%', '75%']
    ends = list(parties)
    ends[1] = (ends[1][0], ends[1][1] or peers[0] + (f' +{len(peers) - 1}' if peers[1:] else ''))
    marks = [t'<i class="ladder-line" style={ {"left": c} }></i>' for c in center]
    heads = [
        t'<span class="ladder-who" style={ {"left": c} }><b>{name}</b><small>{addr}</small></span>'
        for c, (name, addr) in zip(center, ends, strict=True)
    ]
    with Column(gap=0, key=f'{prefix}ladder'):
        yield Html(
            t'<div class="trace-head ladder-head"><span></span>'
            t'<div class="ladder-lanes">{heads}</div></div>'
        )
        repeated = export.retransmissions(messages)
        for n, line in enumerate(lines):
            m = messages[line.index] if line.index is not None else None
            classes = [
                'ladder-row',
                line.index is not None and line.index == selected and 'is-selected',
                line.index in repeated and 'is-repeat',
                line.index is None and 'is-info',
            ]
            # the first row shows the time; the others, the interval since the previous one
            when = (
                f'+{measured(line.at - lines[n - 1].at, digits=3)}' if n else export.stamp(line.at)
            )
            arrow = ['ladder-arrow', 'is-out' if line.outgoing else 'is-in', f'tone-{line.tone}']
            arrow.append(f'kind-{line.kind}')
            notes = ' · '.join(
                x
                for x in (
                    t('retransmission') if line.index in repeated else '',
                    m.peer if m and len(peers) > 1 else '',
                )
                if x
            )
            place = {'left': center[0], 'width': '50%'}
            inner = (
                t'<span class="ladder-time">{when}</span>'
                t'<div class="ladder-lanes">{marks}<div class={arrow} style={place}>'
                t'<span class="ladder-label">{line.label}<small>{notes}</small></span></div></div>'
            )
            key = f'{prefix}sip-{line.index}' if m else f'{prefix}line-{n}'
            if line.index is None or prefix:  # the second ladder only shows, it does not choose
                row = Html(t'<div class={classes}>{inner}</div>', key=key)
            else:
                row = Html(
                    t'<div class={classes} onclick={DiagState.select_message}>{inner}</div>',
                    key=key,
                )
            if line.index is not None and not prefix:
                for name in list(row.events):  # the click carries the message index
                    row.on(name, DiagState.select_message, line.index)
            yield row


def message_title(m: SipMsg) -> str:
    """ "200 OK · CANCEL": the response and the request it answers."""
    method = m.cseq.split()[-1] if m.cseq else ''
    return f'{m.label} · {method}' if m.code is not None and method else m.label


def table_rows(raw: str, tone: str):
    """The message as a table: the first line, the headers and, if there is a body, the SDP."""
    head, _, body = raw.partition('\n\n')
    first, *fields = head.split('\n')
    headers = [(n.strip(), v.strip()) for n, _, v in (f.partition(':') for f in fields) if n]
    sdp = [
        (n.strip(), v.strip()) for n, _, v in (ln.partition('=') for ln in body.split('\n')) if v
    ]
    title = [
        t'<span class={c}>{text}</span>' for c, text in highlight.spans(first, tone, body=False)
    ]
    ids = {'call-id': 'kv-id'}
    blocks = [
        t'<div class="kv"><span>{n}</span><b class={ids.get(n.lower(), "")}>{v}</b></div>'
        for n, v in headers
    ]
    if sdp:
        blocks.append(t'<div class="kv-title">SDP</div>')
        blocks += [t'<div class="kv"><span>{n}</span><b>{v}</b></div>' for n, v in sdp]
    return Html(t'<div class="kvs"><p class="kv-first">{title}</p>{blocks}</div>', key='sip-table')


def message_detail(mode: str, m: SipMsg):
    raw = redact(m.raw).replace('\r\n', '\n')
    with Element('div', classes='trace-pane msg-pane', key='sip-detail'):
        with Element('div', classes='trace-head msg-head'):
            yield Text(message_title(m), size='sm', weight='medium', truncate=True)
            yield Spacer()
            yield Tabs(
                value=DiagState.detail,
                tabs=[('table', t('Table')), ('raw', 'Raw')],
                key='sip-view',
            )
            yield Button(icon='copy', variant='ghost', size='sm', tooltip=t('Copy the message'),
                         on_click=DiagState.copy_message)  # fmt: skip
        with Element('div', classes='msg-body'):
            way = t('Sent') if m.outgoing else t('Received')
            yield Text(
                f'{way} · {export.stamp(m.at)} · {m.peer} · {m.transport}',
                size='xs',
                muted=True,
                mono=True,
            )
            yield (
                table_rows(raw, tone_of(m)) if mode != 'raw' else highlight.render(raw, tone_of(m))
            )


# ---------------------------------------------------------------- RTP


def rtp(samples: Sequence[RtpSample]):
    if not samples:
        yield Empty(
            icon='audio-lines',
            title=t('No RTP samples'),
            description=t('Statistics arrive once per second after the media starts.'),
        )
        return
    last = samples[-1]
    flowing = len(samples) > 1 and last.rx_packets > samples[-2].rx_packets
    with Row(align='center', gap=2):
        yield Badge(last.codec or t('unknown codec'), tone='outline')
        yield Badge(t('Audio arriving') if flowing else t('No new audio'), tone='outline',
                    dot='success' if flowing else 'warning')  # fmt: skip
        yield Text(
            t(
                '{n} samples · {seconds:.0f} s of media',
                n=len(samples),
                seconds=samples[-1].at - samples[0].at,
            ),
            size='xs',
            muted=True,
        )
    with Element('div', classes='auto-grid'):
        with Card(title=t('Received (RX)'), icon='arrow-down-to-line', pad=3):
            yield DescriptionList({
                t('Packets'): last.rx_packets,
                t('Lost'): last.rx_lost,
                t('Loss'): measured(last.rx_loss_pct, ' %', 2),
                'Jitter': measured(last.rx_jitter_ms, ' ms'),
            })  # fmt: skip
        with Card(title=t('Sent (TX)'), icon='arrow-up-from-line', pad=3):
            yield DescriptionList({
                t('Packets'): last.tx_packets,
                t('Lost (RTCP)'): '—' if last.tx_lost is None else last.tx_lost,
                'Jitter (RTCP)': measured(last.tx_jitter_ms, ' ms'),
            })  # fmt: skip
        with Card(title=t('Quality'), icon='gauge', pad=3):
            yield DescriptionList({
                t('Estimated MOS'): measured(last.mos, digits=2),
                'RTT': measured(last.rtt_ms, ' ms'),
            })  # fmt: skip
    step = max(len(samples) // CHART_POINTS, 1)
    points = samples[::step]
    labels = [f'{p.at - samples[0].at:.0f}s' for p in points]
    with Element('div', classes='auto-grid wide'):
        yield chart(t('Received jitter (ms)'), labels, [p.rx_jitter_ms for p in points])
        yield chart(t('Received loss (%)'), labels, [p.rx_loss_pct for p in points])
        yield chart(t('Estimated MOS'), labels, [p.mos for p in points])
        yield chart('RTT (ms)', labels, [p.rtt_ms for p in points])


def chart(title: str, labels: Sequence[str], values: Sequence[float | None]):
    """A chart of only what was measured; with no measurement, says so instead of drawing zeros."""
    known = [
        (label, value) for label, value in zip(labels, values, strict=True) if value is not None
    ]
    with Card(title=title, pad=3):
        if len(known) < 2:
            yield Text(t('Not measured yet.'), size='sm', muted=True)
            return
        yield LineChart(
            {title: [v for _, v in known]}, labels=[x for x, _ in known], aspect=3, label=title
        )
