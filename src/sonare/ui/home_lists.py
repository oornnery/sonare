"""The list-style cards of Home: recent calls and accounts."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING

from ardor import Badge, Button, Card, CardAction, Element, Icon, Input, Item, Tabs, Text

from sonare.contacts.store import number_key, owner_of
from sonare.desk.state import DeskState
from sonare.diagnostics.state import DiagState
from sonare.fmt import clock, party
from sonare.i18n import t
from sonare.state import Sonare
from sonare.ui.keepalive import keepalive_footer, keepalive_row
from sonare.ui.manage import STATUS

if TYPE_CHECKING:
    from sonare.accounts.handlers import AccountView
    from sonare.telephony.models import CallRecord

RECENT = 6
ACTION = Callable[..., CardAction]  # the header corner: the link, or the Customize controls


def outcome(r: CallRecord) -> tuple[str, str, bool]:
    """Icon, result and whether it was bad: the same summary on Home and History."""
    if r.answered_at is not None:
        return ('phone-incoming' if r.incoming else 'phone-outgoing'), clock(r.duration), False
    if r.incoming:
        return 'phone-missed', t('Missed'), True
    if r.code is None:
        return 'phone-off', t('Not completed'), True
    return 'phone-off', f'{r.code} {r.reason}', True


def recent_card(s: Sonare, action: ACTION):
    with Card(title=t('Recent'), icon='history', key='recent'):
        yield action(
            'recent',
            Button(t('History'), icon='chevron-right', variant='ghost', size='sm', to='history'),
        )
        if not s.history:
            yield Text(t('No calls yet.'), size='sm', muted=True)
            return
        rows = [recent_row(s, record) for record in s.history[:RECENT]]
        yield Element('div', *rows, classes='list inset recent')


def name_of(s: Sonare, remote: str) -> str:
    """The contact that owns the number; contacts store the bare extension, so the user matches."""
    number = party(remote)
    user = number_key(remote).partition('@')[0]
    owner = owner_of((remote, user), s.contacts.items)
    return owner.name if owner is not None else number


def recent_row(s: Sonare, r: CallRecord):
    """The contact name (if the number belongs to one) and, below, the number and account."""
    icon, result, bad = outcome(r)
    number = party(r.remote)
    name = name_of(s, r.remote)
    when = time.strftime('%H:%M', time.localtime(r.started_at))
    where = ' · '.join(x for x in (number if name != number else '', r.account_label) if x.strip())
    return Item(
        title=name,
        description=where,
        icon=icon,
        size='sm',
        actions=[
            Text(result, size='xs', mono=True, muted=not bad, cls='col-result'),
            Text(when, size='xs', mono=True, muted=True, cls='col-when'),
        ],
        on_click=DiagState.open_record,
        value=r.id,
        key=f'recent-{r.id}',
    )


def status_label(view: AccountView) -> str:
    return t('ready') if view.status == 'registered' else STATUS[view.status][0].lower()


def account_row(s: Sonare, view: AccountView):
    a = view.account
    chosen = a.id == s.outgoing
    return Item(
        title=a.label,
        description=f'{a.user}@{a.server}',
        size='sm',
        actions=[
            Badge(status_label(view), tone='outline', dot=STATUS[view.status][1]),
            Icon('check', size=14, cls='' if chosen else 'home-off', tooltip=t('Outgoing account')),
        ],
        on_click=Sonare.choose_outgoing,
        value=a.id,
        key=f'home-account-{a.id}',
        variant='muted' if chosen else 'default',
    )


def accounts_card(s: Sonare, action: ACTION):
    d = s.desk
    ready = sum(v.status in ('registered', 'ready') for v in s.accounts)
    with Card(
        title=t('Accounts'),
        icon='server',
        meta=t('{ready} of {total} ready', ready=ready, total=len(s.accounts)),
        key='home-accounts',
    ):
        yield action(
            'accounts',
            Button(
                icon='sliders-horizontal',
                variant='ghost',
                size='sm',
                tooltip=t('Accounts'),
                to='accounts',
            ),
        )
        yield Tabs(
            value=DeskState.accounts_tab,
            tabs=[('accounts', t('Accounts')), ('keepalive', t('Keep alive'))],
            key='accounts-tab',
        )
        yield Input(
            d.account_search,
            placeholder=t('Search account'),
            type='search',
            icon='search',
            key='account-search',
        )
        needle = d.account_search.value.strip().lower()
        shown = [v for v in s.accounts if needle in f'{v.account.label} {v.account.user}'.lower()]
        if not shown:
            yield Text(
                t('No accounts.') if not s.accounts else t('Nothing with this name.'),
                size='sm',
                muted=True,
            )
        if d.accounts_tab == 'keepalive':
            yield Element('div', *(keepalive_row(s, v) for v in shown), classes='list inset')
            yield keepalive_footer(s)
            return
        yield Element('div', *(account_row(s, v) for v in shown), classes='list inset')
