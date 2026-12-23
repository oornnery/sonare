"""The Notices, Quality and Mode cards of Home."""

from __future__ import annotations

import os
import shutil
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any
from weakref import WeakKeyDictionary

from ardor import Button, Card, Element, Grid, Icon, Item, Row, Stat, Switch, Tabs, Text, navigate

from sonare import __version__
from sonare.desk.state import DeskState
from sonare.fmt import measured, num
from sonare.i18n import t
from sonare.runtime import rt
from sonare.state import Sonare
from sonare.tools import metrics

if TYPE_CHECKING:
    from sonare.storage import Store
    from sonare.telephony.models import CallRecord
    from sonare.ui.home_lists import ACTION

LOW_DISK = 1 << 30  # under 1 GiB free, recording is at risk
LOW_MOS = 3.5  # the threshold when the Settings alert is off (0)
RANGES = {'24h': metrics.DAY_S, '7d': 7 * metrics.DAY_S}
_RTP: WeakKeyDictionary[Store, dict[tuple[int, float], tuple[float | None, float | None]]] = (
    WeakKeyDictionary()
)


@dataclass(frozen=True)
class Problem:
    key: str
    icon: str
    title: str
    detail: str
    button: str
    handler: Any
    value: Any = None


def open_accounts(s: Sonare, tab: str) -> None:
    s.account_tab = tab
    navigate('accounts')


def existing(path: Path) -> Path:
    """The nearest folder that exists: the recordings one only appears on the first recording."""
    return next((p for p in (path, *path.parents) if p.is_dir()), Path(path.anchor or '.'))


def problems(s: Sonare) -> list[Problem]:
    found = [*engine_problem(s), *account_problems(s), *disk_problems()]
    if (update := s.desk.update) is not None:
        found.append(
            Problem(
                'update',
                'download',
                t('Sonare {version} is available', version=update.version),
                t('You have {version}', version=__version__),
                t('Download'),
                DeskState.open_update,
            )
        )
    if n := sum(v.account.dnd for v in s.accounts):
        detail = t('On {n} accounts', n=n)
        found.append(
            Problem(
                'dnd',
                'bell-off',
                t('Do not disturb is on'),
                detail,
                t('Turn off'),
                Sonare.toggle_dnd_all,
            )
        )
    return found


def engine_problem(s: Sonare) -> list[Problem]:
    if s.engine != 'failed':
        return []
    return [
        Problem(
            'engine',
            'cpu',
            t('The SIP engine stopped'),
            s.engine_detail,
            t('Reconnect'),
            Sonare.reconnect,
        )
    ]


def account_problems(s: Sonare) -> list[Problem]:
    """Enabled accounts that failed to register or ended up unregistered."""
    found = []
    for status, title, tab in (
        ('failed', t('Accounts with failure'), 'failed'),
        ('off', t('Accounts without registration'), 'all'),
    ):
        names = ', '.join(
            v.account.label for v in s.accounts if v.account.enabled and v.status == status
        )
        if names:
            found.append(
                Problem(
                    f'accounts-{status}',
                    'server-off',
                    title,
                    names,
                    t('View accounts'),
                    open_accounts,
                    tab,
                )
            )
    return found


def disk_problems() -> list[Problem]:
    """The recordings folder without write access, or with little space."""
    folder = existing(rt().recordings)
    if not os.access(folder, os.W_OK):
        title, detail, button = (
            t('The recordings folder does not accept files'),
            str(rt().recordings),
            t('Choose another'),
        )
        return [
            Problem(
                'folder', 'folder-lock', title, detail, button, Sonare.open_settings, 'recording'
            )
        ]
    if (free := shutil.disk_usage(folder).free) >= LOW_DISK:
        return []
    detail = t('{mb} MB free for recording', mb=free >> 20)
    return [
        Problem(
            'disk',
            'hard-drive',
            t('Low disk space'),
            detail,
            t('View recording settings'),
            Sonare.open_settings,
            'recording',
        )
    ]


def problem_row(p: Problem):
    button = Button(
        p.button,
        variant='outline',
        size='sm',
        on_click=p.handler,
        value=p.value,
        key=f'alert-go-{p.key}',
    )
    return Item(
        title=p.title,
        description=p.detail,
        icon=p.icon,
        size='sm',
        actions=[button],
        key=f'alert-{p.key}',
    )


def alerts_card(s: Sonare, action: ACTION):
    found = problems(s)
    meta = t('{n} alert', n=len(found)) if len(found) == 1 else t('{n} alerts', n=len(found))
    with Card(title=t('Alerts'), icon='triangle-alert', meta=meta if found else None, key='alerts'):
        yield action('alerts')
        if not found:
            yield Row(
                Icon('check', size=16),
                Text(t('All good'), size='sm', muted=True),
                gap=2,
                align='center',
                key='alerts-ok',
            )
            return
        yield Element('div', *(problem_row(p) for p in found), classes='list inset')


# ---------------------------------------------------------------- Quality


@dataclass(frozen=True)
class Quality:
    mos: float | None
    jitter: float | None
    loss: float | None
    low: int
    best: tuple[str, float] | None
    worst: tuple[str, float] | None


def rtp_of(r: CallRecord) -> tuple[float | None, float | None]:
    """Jitter and loss received at call end, from the stored trace (read once per call)."""
    cache = _RTP.setdefault(rt().store, {})
    if (r.id, r.started_at) not in cache:
        samples = rt().store.trace(r.id)[1]
        last = next((x for x in reversed(samples) if x.rx_packets), None)
        cache[r.id, r.started_at] = (last.rx_jitter_ms, last.rx_loss_pct) if last else (None, None)
    return cache[r.id, r.started_at]


def quality(s: Sonare, now: float) -> Quality:
    start = now - RANGES[s.desk.quality_range]
    calls = [r for r in s.history if r.answered_at is not None and r.started_at >= start]
    limit = s.prefs.saved.mos_alert or LOW_MOS
    rtp = [rtp_of(r) for r in calls]
    by_codec: defaultdict[str, list[float]] = defaultdict(list)
    for r in calls:
        if r.codec is not None and r.mos is not None:
            by_codec[r.codec].append(r.mos)
    ranked = sorted(((c, sum(v) / len(v)) for c, v in by_codec.items()), key=lambda i: i[1])
    return Quality(
        mos=metrics.mean(r.mos for r in calls),
        jitter=metrics.mean(j for j, _ in rtp),
        loss=metrics.mean(p for _, p in rtp),
        low=sum(r.mos is not None and r.mos < limit for r in calls),
        best=ranked[-1] if ranked else None,
        worst=ranked[0] if len(ranked) > 1 else None,
    )


def codec_stat(label: str, found: tuple[str, float] | None, key: str):
    name, mos = found if found else ('—', None)
    return Stat(label, name, size='sm', delta=None if mos is None else f'MOS {num(mos)}', key=key)


def quality_card(s: Sonare, action: ACTION):
    q = quality(s, s.now or time.time())
    with Card(title=t('Quality'), icon='gauge', key='quality'):
        yield action('quality')
        yield Tabs(
            value=DeskState.quality_range,
            tabs=[('24h', t('24 hours')), ('7d', t('7 days'))],
            key='quality-range',
        )
        with Grid(cols=3, gap=2):
            tone = None if q.mos is None else ('success' if q.mos >= 4.0 else 'warning')
            yield Stat(
                t('Average MOS'), measured(q.mos, digits=2), size='sm', dot=tone, key='q-mos'
            )
            yield Stat(t('Jitter'), measured(q.jitter, ' ms'), size='sm', key='q-jitter')
            yield Stat(t('Loss'), measured(q.loss, ' %', 2), size='sm', key='q-loss')
            yield Stat(
                t('Low MOS'),
                q.low,
                size='sm',
                dot='destructive' if q.low else None,
                key='q-low',
            )
            yield codec_stat(t('Best codec'), q.best, 'q-best')
            yield codec_stat(t('Worst codec'), q.worst, 'q-worst')


# ---------------------------------------------------------------- Mode


def mode_card(s: Sonare, action: ACTION):
    account = next((v.account for v in s.accounts if v.account.id == s.outgoing), None)
    direct = account is None
    why = t('Pick an account: this mode belongs to each account, not to a direct call')
    with Card(
        title=t('Mode'), icon='bell-off', meta=account.label if account else None, key='mode'
    ):
        yield action('mode')
        yield Switch(
            account is not None and account.dnd,
            t('Do not disturb'),
            on_change=Sonare.set_outgoing_dnd,
            disabled=direct,
            tooltip=t('Rejects incoming calls on this account'),
            key='home-mode-dnd',
        )
        yield Switch(
            account is not None and account.auto_answer,
            t('Auto answer'),
            on_change=Sonare.set_outgoing_auto,
            disabled=direct,
            key='home-mode-auto',
        )
        yield Switch(
            s.auto_record,
            t('Record all calls'),
            on_change=Sonare.set_auto_record,
            key='home-mode-record',
        )
        on = sum(v.account.dnd for v in s.accounts)
        yield Switch(
            on > 0,
            t('Do not disturb on all accounts'),
            on_change=Sonare.toggle_dnd_all,
            disabled=not s.accounts,
            key='home-mode-all',
        )
        if direct:
            yield Text(why, size='xs', muted=True)
