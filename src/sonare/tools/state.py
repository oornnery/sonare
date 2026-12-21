"""SIP engineering tools and the operations panel."""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING
from uuid import uuid4

from ardor import Field, State, background, toast

from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.models import DIRECT, CommandFailed, RequestResult
from sonare.tools import net

if TYPE_CHECKING:
    from sonare.telephony.models import Event

KEEP_PROBES = 20
WIDGETS = {
    'status': t('Accounts and calls'),
    'quality': t('Success and quality'),
    'codes': t('Final SIP codes'),
    'mos_day': t('MOS by day'),
    'mos_account': t('MOS by account'),
    'mos_target': t('MOS by destination'),
    'recent': t('Recent calls'),
}
PERIODS = {
    'today': t('Today'),
    '7d': t('7 days'),
    '30d': t('30 days'),
    'all': t('All', ctx='period'),
}
PERIOD_KEY, WIDGETS_KEY = 'dashboard.period', 'dashboard.widgets'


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
    calc_codec: str = 'G.711 (PCMA/PCMU)'
    calc_ptime: str = '20'
    calc_calls: Field = Field('10')
    calc_srtp: bool = False
    erl_calls: Field = Field('100')
    erl_secs: Field = Field('180')
    erl_block: Field = Field('1')
    period: str = '7d'
    widgets: tuple[str, ...] = tuple(WIDGETS)

    def boot(self) -> None:
        """Runs once, when the application opens (inside a handler)."""
        store = rt().store
        saved_period = store.get(PERIOD_KEY, self.period)
        self.period = saved_period if saved_period in PERIODS else self.period
        saved = store.get(WIDGETS_KEY, ','.join(WIDGETS))
        self.widgets = tuple(w for w in saved.split(',') if w in WIDGETS)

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

    # ------------------------------------------------------------ engine

    def list_devices(self) -> None:
        rt().engine.list_devices()

    # ------------------------------------------------------------ panel

    def set_period(self, period: str) -> None:
        self.period = period
        rt().store.set(PERIOD_KEY, period)

    def toggle_widget(self, name: str) -> None:
        self.widgets = tuple(w for w in WIDGETS if (w in self.widgets) != (w == name))
        rt().store.set(WIDGETS_KEY, ','.join(self.widgets))
