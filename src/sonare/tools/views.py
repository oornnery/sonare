"""SIP engineering tools and the operations panel."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Badge,
    Button,
    Card,
    Column,
    DescriptionList,
    Element,
    Empty,
    Grid,
    Input,
    Row,
    Select,
    Spacer,
    Spinner,
    Text,
)

from sonare.desk.panes import nav_button, page_top
from sonare.fmt import measured
from sonare.i18n import t
from sonare.state import DIRECT_LABEL
from sonare.telephony import dialplan
from sonare.telephony.models import DIRECT
from sonare.tools import codes
from sonare.tools.inspectors import message_tab, sdp_tab, uri_tab
from sonare.tools.sipcalc import CALCULATORS
from sonare.tools.state import ToolsState
from sonare.tools.tracing import trace_tab
from sonare.ui.manage import ENGINE, STATUS

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any

    from ardor.components.content import Tone

    from sonare.state import Sonare
    from sonare.tools.net import NatReport, Report, TlsReport
    from sonare.tools.state import Probe

    type Entry = tuple[str, str, Callable[[Sonare], Any]]

__all__ = ['tools']

FIRST_FAILURE = 300
AUTH_CODES = (401, 407)
OPTIONS_NOTE = t(
    'PJSUA sends OPTIONS without credentials: a 401 or 407 from a PBX means '
    '"alive, but asks for authentication".'
)


def tools(s: Sonare):
    yield from page_top(
        t('Tools'),
        description=t('SIP tests without placing a call: OPTIONS, URI, SDP and network.'),
    )
    chosen = s.tools.calc if s.tools.tab == 'calc' else s.tools.tab
    with Element('div', classes='st-layout'):
        with Element('nav', classes='st-nav', style={'min-height': '0'}):
            yield from entries(SECTIONS, chosen)
            yield Text(t('Calculators'), size='xs', muted=True, cls='st-nav-title')
            yield from entries(CALCULATORS, chosen)
        with Column(gap=3, key=f'tool-{chosen}-pane', css={'min-width': '0'}):
            yield from {**SECTIONS, **CALCULATORS}[chosen][2](s)


def entries(group: Mapping[str, Entry], chosen: str):
    for name, (label, icon, _) in group.items():
        yield nav_button(
            label,
            icon,
            chosen=name == chosen,
            on_click=ToolsState.pick,
            value=name,
            key=f'tool-{name}',
        )


# ---------------------------------------------------------------- OPTIONS


def options_tab(s: Sonare):
    ts = s.tools
    choices = [(DIRECT, DIRECT_LABEL, 'dot:info')]
    choices += [
        (v.account.id, v.account.label, f'dot:{STATUS[v.status][1]}')
        for v in s.accounts
        if v.account.enabled
    ]
    with Row(gap=2, align='end'):
        yield Select(ToolsState.account, choices, label=t('Account'), key='options-account')
        yield Input(
            ts.target, label=t('Destination'), placeholder=t('sip:pbx.example.com or 1001'),
            key='options-target', on_submit=ToolsState.send_options, grow=True,
        )  # fmt: skip
        yield Button(
            t('Send OPTIONS'), icon='send', variant='primary', key='options-send',
            on_click=ToolsState.send_options, disabled=s.engine != 'running',
        )  # fmt: skip
    yield Text(OPTIONS_NOTE, size='sm', muted=True)
    if not ts.probes:
        return
    with Row(align='center'):
        yield Text(t('Results from this session'), weight='semibold')
        yield Spacer()
        yield Button(
            icon='trash-2', variant='ghost', size='sm', tooltip=t('Clear results'),
            on_click=ToolsState.clear_probes,
        )  # fmt: skip
    with Column(gap=1):
        for probe in ts.probes:
            yield probe_row(s, probe)


def _probe_badge(p: Probe) -> tuple[str, Tone]:
    if not p.done:
        return t('waiting'), 'secondary'
    if p.error:
        return t('error'), 'destructive'
    if p.code is None:
        return t('no response'), 'destructive'
    if p.code < FIRST_FAILURE:
        return str(p.code), 'success'
    if p.code in AUTH_CODES:
        return str(p.code), 'info'
    return str(p.code), 'warning'


def probe_row(s: Sonare, p: Probe):
    label, tone = _probe_badge(p)
    when = time.strftime('%H:%M:%S', time.localtime(p.at))
    detail = f'{s.label_of(p.account_id)} · {when}'
    if p.done:
        detail += f' · {measured(p.elapsed_ms, " ms", 0)}'
    with Row(gap=3, align='center', pad=2, key=f'probe-{p.key}'):
        yield Badge(label, tone=tone, key=f'probe-code-{p.key}')
        with Column(gap=0, grow=True):
            yield Text(p.uri or p.target, mono=True, size='sm', truncate=True)
            yield Text(detail, size='xs', muted=True)
        if p.error or p.reason:
            yield Text(p.error or p.reason, size='sm', key=f'probe-reason-{p.key}')


# ---------------------------------------------------------------- reference and dialing


def codes_tab(s: Sonare):
    query = s.tools.code_query
    yield Input(
        query, placeholder=t('Code (48) or word (authentication)'), type='search',
        icon='search', clearable=True, key='codes-search',
    )  # fmt: skip
    found = codes.search(query.value)
    if not found:
        yield Empty(icon='search-x', title=t('No code found'))
        return
    with Column(gap=1):
        for c in found:
            with Row(gap=3, align='start', pad=2, key=f'code-{c.code}'):
                yield Badge(str(c.code), tone='outline')
                with Column(gap=0, grow=True):
                    yield Text(c.phrase, weight='medium')
                    cause = t('Probable cause: {cause}', cause=c.cause)
                    yield Text(f'{c.meaning} {cause}', size='xs', muted=True)


def dialplan_tab(s: Sonare):
    text = s.tools.dial
    yield Input(text, label=t('Typed text'), placeholder=t('(11) 4002-8922'), key='dial-input')
    if not text.value.strip():
        yield Text(t('Shows what the dialer sends to the engine.'), size='sm', muted=True)
        return
    try:
        target = dialplan.normalize(text.value)
    except ValueError as exc:
        yield Alert(t('Cannot dial'), str(exc), tone='destructive', key='dial-error')
        return
    route = (
        t('direct call: the destination already gives the host')
        if dialplan.has_host(target)
        else t('goes to the domain of the chosen account')
    )
    with Card(pad=3, key='dial-result'):
        yield DescriptionList({t('Destination'): target, t('Route'): route})


# ---------------------------------------------------------------- network


def net_tab(s: Sonare):
    ts = s.tools
    with Row(gap=2, align='end'):
        yield Input(
            ts.host, label=t('Host'), placeholder='pbx.exemplo.com', key='net-host',
            on_submit=ToolsState.check_net, grow=True,
        )  # fmt: skip
        yield Input(ts.port, label=t('TCP port'), type='number', key='net-port', width='110px')
        yield Button(
            t('Test'), icon='radar', variant='primary', key='net-check',
            on_click=ToolsState.check_net, disabled=ts.net_busy,
        )  # fmt: skip
        yield Button(
            t('Test TLS'), icon='lock', variant='outline', key='tls-check',
            on_click=ToolsState.check_tls, disabled=ts.net_busy,
        )  # fmt: skip
    with Row(gap=2, align='end'):
        yield Input(
            ts.stun_server, label=t('STUN server'), placeholder='stun.example.com:3478',
            key='stun-server', on_submit=ToolsState.check_nat, grow=True,
        )  # fmt: skip
        yield Button(
            t('Test NAT'), icon='waypoints', variant='outline', key='nat-check',
            on_click=ToolsState.check_nat, disabled=ts.net_busy,
        )  # fmt: skip
    if ts.net_busy:
        with Row(gap=2, align='center'):
            yield Spinner()
            yield Text(t('Resolving and connecting...'), size='sm', muted=True)
    if ts.net_error:
        yield Alert(ts.net_error, tone='destructive', key='net-error')
    if ts.report is not None:
        yield from report_view(ts.report)
    if ts.tls is not None:
        yield tls_view(ts.tls)
    if ts.nat is not None:
        yield nat_view(ts.nat)


def tls_view(r: TlsReport):
    with Card(pad=3, title=f'TLS · {r.host}:{r.port}', key='tls-report'):
        if r.error:
            yield Alert(r.error, tone='destructive', key='tls-error')
            return
        left = '—' if r.days_left is None else t('{n} days left', n=r.days_left)
        yield DescriptionList(
            {
                t('Certificate'): t('accepted by the authorities of this system'),
                t('Issued to'): r.subject or '—',
                t('Issued by'): r.issuer or '—',
                t('Names'): ', '.join(r.names) or '—',
                t('Expires'): f'{r.expires} ({left})',
                t('Protocol'): f'{r.version} · {r.cipher}',
            }
        )


def nat_view(r: NatReport):
    with Card(pad=3, title=f'NAT · {r.server}', key='nat-report'):
        if r.error:
            yield Alert(r.error, tone='destructive', key='nat-error')
            return
        verdict = (
            t('Behind NAT: the address was rewritten on the way out')
            if r.behind_nat
            else t('No NAT: the server saw the address this machine used')
        )
        yield DescriptionList(
            {t('Sent from'): r.local, t('Seen from outside as'): r.public, 'NAT': verdict}
        )


def report_view(r: Report):
    tcp = (
        t('connected in {time}', time=measured(r.tcp_ms, ' ms', 0))
        if r.tcp_ms is not None
        else r.tcp_error
    )
    with Card(pad=3, title=f'{r.host}:{r.port}', key='net-report'):
        yield DescriptionList(
            {
                'A/AAAA': ', '.join(r.addresses) or r.resolve_error,
                'TCP': tcp,
            }
        )
    with Card(pad=3, title=t('SRV records')):
        if r.srv_note:
            yield Text(r.srv_note, size='sm', muted=True)
        for answer in r.srv:
            if answer.error:
                value = answer.error
            elif answer.records:
                value = ', '.join(
                    t(
                        '{target}:{port} (prio {priority}, weight {weight})',
                        target=x.target,
                        port=x.port,
                        priority=x.priority,
                        weight=x.weight,
                    )
                    for x in answer.records
                )
            else:
                value = t('no record')
            yield Text(f'{answer.name}: {value}', size='sm', mono=True)


# ---------------------------------------------------------------- engine


def engine_tab(s: Sonare):
    with Card(pad=3, title=t('SIP engine'), icon='cpu'):
        yield DescriptionList(
            {
                t('State'): ENGINE[s.engine][0],
                t('Version'): s.engine_detail or '—',
                t('Transports'): ', '.join(x.upper() for x in s.transports),
            }
        )
    with Card(pad=3, title=t('Codecs, in priority order'), icon='audio-lines'):
        if not s.codecs:
            yield Text(t('The engine has not reported the codecs yet.'), size='sm', muted=True)
        with Grid(cols=3, gap=2):
            for index, codec in enumerate(s.codecs, 1):
                yield Text(f'{index}. {codec}', mono=True, size='sm', key=f'codec-{index}')
    with Card(pad=3, title=t('Audio devices'), icon='headphones'):
        with Row():
            yield Button(
                t('List devices'), icon='refresh-cw', size='sm', variant='outline',
                key='devices-list',
                on_click=ToolsState.list_devices, disabled=s.engine != 'running',
            )  # fmt: skip
        if not s.devices:
            yield Text(t('No devices listed yet.'), size='sm', muted=True)
        for d in s.devices:
            yield Text(
                t(
                    '{name} · {inputs} inputs · {outputs} outputs',
                    name=d.name,
                    inputs=d.inputs,
                    outputs=d.outputs,
                ),
                size='sm',
                key=f'dev-{d.id}',
            )


# name -> (label, icon, view)
SECTIONS: dict[str, Entry] = {
    'options': ('OPTIONS', 'radar', options_tab),
    'uri': ('URI', 'link', uri_tab),
    'sdp': ('SDP', 'file-text', sdp_tab),
    'message': (t('Message'), 'mail', message_tab),
    'codes': (t('Codes'), 'hash', codes_tab),
    'dialplan': (t('Dialing'), 'phone', dialplan_tab),
    'net': (t('Network'), 'globe', net_tab),
    'trace': (t('Trace'), 'waypoints', trace_tab),
    'engine': (t('Engine'), 'cpu', engine_tab),
}
