"""The Keep alive tab of Home's accounts card: state, latency, OPTIONS and history."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import Button, Element, Item, Switch, Text

from sonare.i18n import t
from sonare.state import Sonare

if TYPE_CHECKING:
    from sonare.accounts.handlers import AccountView, Ping

MIN_BAR = 8  # minimum height of a bar, in %
SCALE_MS = 50  # a full bar is worth at least this


def clock_of(at: float) -> str:
    return time.strftime('%H:%M:%S', time.localtime(at))


def ping_title(p: Ping) -> str:
    ms = '' if p.latency_ms is None else f' · {p.latency_ms:.0f} ms'
    return f'{p.code or t("no response")} {p.reason}{ms} · {clock_of(p.at)}'.strip()


def bars(pings: tuple[Ping, ...]):
    top = max(SCALE_MS, *(p.latency_ms or 0.0 for p in pings))
    for p in pings:
        full = not p.ok or p.latency_ms is None
        pct = 100 if full else max(MIN_BAR, round(100 * (p.latency_ms or 0) / top))
        yield Element(
            'span',
            classes='bar bad' if not p.ok else 'bar',
            style={'height': f'{pct}%'},
            attrs={'title': ping_title(p)},
        )


def latency_text(view: AccountView) -> str:
    if view.latency_ms is not None:
        return t('{ms:.0f} ms', ms=view.latency_ms)
    if not view.pings:
        return '—'
    last = view.pings[-1]
    return str(last.code) if last.code is not None else t('no response')


def sub_line(view: AccountView) -> str:
    server = view.account.server
    if not view.pings:
        return server
    last = view.pings[-1]
    reason = f'{last.code} {last.reason}' if last.code is not None else t('no response')
    return f'{server} · {reason} · {clock_of(last.at)}'


def dot(view: AccountView) -> Text:
    tone = '' if view.reachable is None else 'success' if view.reachable else 'destructive'
    return Text('', cls=f'ui-dot {tone}'.strip(), muted=view.reachable is None)


def keepalive_row(s: Sonare, view: AccountView):
    a = view.account
    return Element(
        'div',
        Item(
            title=a.label,
            description=sub_line(view),
            size='sm',
            media=dot(view),
            actions=[
                Text(latency_text(view), size='xs', mono=True, muted=True),
                Button(
                    icon='radar',
                    variant='ghost',
                    size='sm',
                    tooltip=t('Send an OPTIONS now'),
                    on_click=Sonare.ping_account,
                    value=a.id,
                    disabled=not a.enabled or s.engine != 'running',
                    key=f'ping-{a.id}',
                ),
                Switch(
                    a.monitor,
                    aria_label=t('Monitor with OPTIONS'),
                    on_change=Sonare.toggle_monitor,
                    value=a.id,
                    key=f'monitor-{a.id}',
                ),
            ],
            key=f'keepalive-{a.id}',
        ),
        *([Element('div', *bars(view.pings), classes='bars')] if view.pings else []),
        classes='keepalive-row',
    )


def keepalive_footer(s: Sonare) -> Text:
    if any(v.account.monitor for v in s.accounts):
        text = t('Every {n} s on monitored accounts', n=s.prefs.monitor_interval)
    else:
        text = t('Turn the monitor on to send OPTIONS from time to time.')
    return Text(text, size='xs', muted=True)
