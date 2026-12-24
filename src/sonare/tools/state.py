"""SIP engineering tools and the operations panel."""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from ardor import Field, State, background, open_file, toast

from sonare.diagnostics import capture
from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.models import DIRECT, CommandFailed, RequestResult
from sonare.tools import net

if TYPE_CHECKING:
    from sonare.telephony.models import Event, SipMsg

KEEP_PROBES = 20
PERIODS = {
    'today': t('Today'),
    '7d': t('7 days'),
    '30d': t('30 days'),
    'all': t('All', ctx='period'),
}
PERIOD_KEY = 'dashboard.period'
# the fields each calculator reads
CALC_FIELDS = {
    'bandwidth': ('calc_codec', 'calc_ptime', 'calc_calls', 'calc_srtp'),
    'traffic': ('erl_calls', 'erl_secs', 'erl_block'),
    'mos': ('mos_codec', 'mos_delay', 'mos_jitter', 'mos_loss'),
    'timers': ('t1',),
    'digest': (
        'dg_user', 'dg_realm', 'dg_password', 'dg_method', 'dg_uri', 'dg_nonce',
        'dg_qop', 'dg_nc', 'dg_cnonce', 'dg_algorithm',
    ),
    'subnet': ('subnet',),
}  # fmt: skip


@dataclass(frozen=True)
class Probe:
    """An OPTIONS requested in this session: waiting until `done`."""

    key: str
    account_id: str
    target: str
    at: float
    done: bool = False
    uri: str = ''  # what the engine actually sent
    code: int | None = None  # None with done: no response (or error)
    reason: str = ''
    elapsed_ms: float | None = None
    error: str = ''  # the command did not even go out (CommandFailed)


class ToolsState(State):
    tab: str = 'options'
    account: str = DIRECT  # the account sending the OPTIONS
    target: Field = Field()
    probes: tuple[Probe, ...] = ()  # newest first
    uri: Field = Field()
    sdp: Field = Field()
    behind_nat: bool = False
    message: Field = Field()
    code_query: Field = Field()
    dial: Field = Field()
    host: Field = Field()
    port: Field = Field('5060')
    net_busy: bool = False
    net_error: str = ''
    report: net.Report | None = None
    calc: str = 'bandwidth'  # the calculator on screen
    calc_ran: tuple[tuple[str, tuple[object, ...]], ...] = ()  # (calculator, what it was run with)
    calc_codec: str = 'G.711 (PCMA/PCMU)'
    calc_ptime: str = '20'
    calc_calls: Field = Field('10')
    calc_srtp: bool = False
    erl_calls: Field = Field('100')
    erl_secs: Field = Field('180')
    erl_block: Field = Field('1')
    tls: net.TlsReport | None = None
    stun_server: Field = Field()
    nat: net.NatReport | None = None
    trace: Field = Field()  # a pasted trace
    trace_file: tuple[SipMsg, ...] = ()  # the messages of an opened .pcap
    trace_name: str = ''
    mos_codec: str = 'G.711'
    mos_delay: Field = Field('80')
    mos_jitter: Field = Field('10')
    mos_loss: Field = Field('1')
    t1: Field = Field('500')
    dg_user: Field = Field()
    dg_realm: Field = Field()
    dg_password: Field = Field()
    dg_method: Field = Field('REGISTER')
    dg_uri: Field = Field()
    dg_nonce: Field = Field()
    dg_qop: Field = Field()
    dg_nc: Field = Field('00000001')
    dg_cnonce: Field = Field()
    dg_algorithm: str = 'MD5'
    subnet: Field = Field('192.168.1.10/24')
    period: str = '7d'

    def boot(self) -> None:
        """Runs once, when the application opens (inside a handler)."""
        store = rt().store
        saved_period = store.get(PERIOD_KEY, self.period)
        self.period = saved_period if saved_period in PERIODS else self.period

    def on_event(self, event: Event) -> None:
        """Receives each engine event (inside a handler)."""
        match event:
            case RequestResult(method='OPTIONS') if any(p.key == event.key for p in self.probes):
                self.probes = tuple(
                    replace(
                        p, done=True, uri=event.target, code=event.code,
                        reason=event.reason, elapsed_ms=event.elapsed_ms,
                    ) if p.key == event.key else p
                    for p in self.probes
                )  # fmt: skip
            case CommandFailed(action='OPTIONS'):
                # no key on the error: commands run in order, so it is the oldest pending one
                waiting = [p for p in self.probes if not p.done]
                if waiting:
                    oldest = waiting[-1]
                    self.probes = tuple(
                        replace(p, done=True, error=event.error) if p is oldest else p
                        for p in self.probes
                    )
            case _:
                pass  # other events do not touch the tools

    # ------------------------------------------------------------ OPTIONS

    def send_options(self) -> None:
        target = self.target.value.strip()
        if not target or any(c.isspace() for c in target):
            toast(t('Type a destination without spaces'), tone='warning')
            return
        probe = Probe(f'tools-{uuid4().hex[:8]}', self.account, target, time.time())
        self.probes = (probe, *self.probes)[:KEEP_PROBES]
        rt().engine.options(probe.account_id, target, probe.key)

    def clear_probes(self) -> None:
        self.probes = ()

    # ------------------------------------------------------------ network

    def check_net(self) -> None:
        try:
            host, port = net.parse_target(self.host.value, self.port.value)
        except ValueError as exc:
            self.net_error = str(exc)
            return
        self.net_error, self.net_busy = '', True
        background(
            net.check, host, port,
            on_done=ToolsState.net_done, on_error=ToolsState.net_failed, key='tools-net',
        )  # fmt: skip

    def net_done(self, report: net.Report) -> None:
        self.report, self.net_busy = report, False

    def net_failed(self, error: Exception) -> None:
        self.net_error, self.net_busy = t('The test failed: {error}', error=error), False

    def check_tls(self) -> None:
        try:
            host, port = net.parse_target(self.host.value, self.port.value)
        except ValueError as exc:
            self.net_error = str(exc)
            return
        self.net_error, self.net_busy = '', True
        background(
            net.tls_check, host, port,
            on_done=ToolsState.tls_done, on_error=ToolsState.net_failed, key='tools-tls',
        )  # fmt: skip

    def tls_done(self, report: net.TlsReport) -> None:
        self.tls, self.net_busy = report, False

    def check_nat(self) -> None:
        server = self.stun_server.value.strip()
        if not server or any(c.isspace() for c in server):
            self.net_error = t('Type a STUN server, like stun.example.com:3478')
            return
        self.net_error, self.net_busy = '', True
        background(
            net.stun, server,
            on_done=ToolsState.nat_done, on_error=ToolsState.net_failed, key='tools-nat',
        )  # fmt: skip

    def nat_done(self, report: net.NatReport) -> None:
        self.nat, self.net_busy = report, False

    def pick(self, name: str) -> None:
        """An entry of the side menu: a calculator or any other tool."""
        if name in CALC_FIELDS:
            self.tab, self.calc = 'calc', name
        else:
            self.tab = name

    # ------------------------------------------------------------ calculators

    def run_calc(self) -> None:
        others = tuple(ran for ran in self.calc_ran if ran[0] != self.calc)
        self.calc_ran = (*others, (self.calc, self._calc_inputs()))

    def calculated(self) -> bool:
        """The result shows only for the values it was asked for: an edit hides it."""
        return (self.calc, self._calc_inputs()) in self.calc_ran

    def _calc_inputs(self) -> tuple[object, ...]:
        found = (getattr(self, name) for name in CALC_FIELDS[self.calc])
        return tuple(x.value if isinstance(x, Field) else x for x in found)

    # ------------------------------------------------------------ trace

    def open_trace(self) -> None:
        open_file(ToolsState.trace_opened, types=('PCAP (*.pcap *.pcapng *.cap)',))

    def trace_opened(self, paths: str | tuple[str, ...]) -> None:
        path = Path(paths[0] if isinstance(paths, tuple) else paths)
        try:
            found = capture.parse_pcap(path.read_bytes())
        except (OSError, ValueError) as exc:
            toast(t('Could not open'), description=str(exc), tone='destructive')
            return
        if not found:
            toast(t('No SIP in this file'), tone='warning')
            return
        self.trace_file, self.trace_name = found, path.name

    def clear_trace(self) -> None:
        self.trace_file, self.trace_name, self.trace = (), '', Field()

    # ------------------------------------------------------------ engine

    def list_devices(self) -> None:
        rt().engine.list_devices()

    # ------------------------------------------------------------ panel

    def set_period(self, period: str) -> None:
        self.period = period
        rt().store.set(PERIOD_KEY, period)
