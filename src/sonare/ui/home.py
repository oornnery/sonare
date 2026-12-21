"""Home: the day, accounts, pinned scripts, recent calls and contacts."""

from __future__ import annotations

import time
from functools import partial

from ardor import (
    Avatar,
    Button,
    Card,
    CardAction,
    Column,
    DropdownMenu,
    Grid,
    Icon,
    Input,
    MenuItem,
    Row,
    Spacer,
    Stat,
    Text,
    ToggleGroup,
)

from sonare.automation import views as automation
from sonare.desk import layout
from sonare.desk.state import DeskState
from sonare.fmt import clock, measured
from sonare.i18n import t
from sonare.state import Sonare
from sonare.tools import metrics
from sonare.tools.state import PERIODS, ToolsState
from sonare.ui.home_cards import alerts_card, mode_card, quality_card
from sonare.ui.home_lists import RECENT, accounts_card, outcome, recent_card
from sonare.ui.home_stats import STATS

__all__ = ('home', 'outcome')  # history.py reads outcome from here

WEEKDAYS = (
    t('Monday'),
    t('Tuesday'),
    t('Wednesday'),
    t('Thursday'),
    t('Friday'),
    t('Saturday'),
    t('Sunday'),
)
MONTHS = (
    t('January'),
    t('February'),
    t('March'),
    t('April'),
    t('May'),
    t('June'),
    t('July'),
    t('August'),
    t('September'),
    t('October'),
    t('November'),
    t('December'),
)
GOOD_MOS = 4.0


def today(now: float) -> str:
    day = time.localtime(now)
    return t(
        '{weekday}, {month} {day}',
        weekday=WEEKDAYS[day.tm_wday],
        day=day.tm_mday,
        month=MONTHS[day.tm_mon - 1],
    )


def titles() -> dict[str, str]:
    return {
        'today': t('Today'),
        'pinned': t('Pinned scripts'),
        'recent': t('Recent'),
        'accounts': t('Accounts'),
        'contacts': t('Contacts'),
        'alerts': t('Alerts'),
        'quality': t('Quality'),
        'mode': t('Mode'),
        'rates': t('Success and quality'),
        'codes': t('Final SIP codes'),
        'mos_day': t('MOS by day'),
        'mos_account': t('MOS by account'),
        'mos_target': t('MOS by destination'),
    }


def home(s: Sonare):
    d = s.desk
    with Row(gap=2, align='center', wrap=True):
        yield Text(today(s.now or time.time()), muted=True)
        yield Spacer()
        if not d.home_editing:
            yield ToggleGroup(
                ToolsState.period, list(PERIODS.items()), required=True, size='sm',
                on_change=ToolsState.set_period, tooltip=t('Period of the statistics cards'),
                key='period',
            )  # fmt: skip
        yield from edit_bar(s) if d.home_editing else personalize_button()
    if d.home_editing:
        yield Text(t('Drag the cards to change their order or column.'), size='sm', muted=True)
    cards = {
        'today': day_card,
        'pinned': scripts_card,
        'recent': recent_card,
        'accounts': accounts_card,
        'contacts': contacts_card,
        'alerts': alerts_card,
        'quality': quality_card,
        'mode': mode_card,
    }
    summary = metrics.summarize(metrics.in_period(s.history, s.tools.period, time.time()))
    for name, card in STATS.items():
        cards[name] = partial(card, summary=summary)
    editing = 'home-editing' if d.home_editing else ''
    grid = Grid(cols='2fr 1fr', gap=4, align='start', cls=editing, key='home-grid')
    with grid.on('arrange', DeskState.arrange):
        for index, column in enumerate(d.home_cols):
            with Column(gap=4, key=f'home-col-{index}', cls='home-col'):
                for card in column:
                    with Column(key=f'home-card-{card}'):
                        yield from cards[card](s, corner(s))


def personalize_button():
    yield Button(
        t('Customize'),
        icon='layout-grid',
        variant='outline',
        size='sm',
        on_click=DeskState.edit_home,
    )


def edit_bar(s: Sonare):
    d = s.desk
    names = titles()
    left = layout.hidden(d.home_cols)
    if left:
        yield DropdownMenu(
            t('Add'),
            trigger_icon='plus',
            items=[MenuItem(names[c], DeskState.add_card, value=c) for c in left],
            align='end',
            key='home-add',
        )
    yield Button(
        t('Restore default'),
        icon='rotate-ccw',
        variant='ghost',
        size='sm',
        on_click=DeskState.reset_home,
        key='home-reset',
    )
    yield Button(
        t('Discard'),
        variant='outline',
        size='sm',
        on_click=DeskState.discard_home,
        key='home-discard',
    )
    yield Button(
        t('Done'),
        icon='check',
        variant='primary',
        size='sm',
        on_click=DeskState.finish_home,
        key='home-done',
    )


def corner(s: Sonare):
    """A card's header corner: the usual link, or the handle and X of Customize."""

    def action(card: str, *normal):
        if not s.desk.home_editing:
            return CardAction(*normal)
        return CardAction(
            Icon('grip-vertical', cls='home-grip'),
            Button(
                icon='x',
                variant='ghost',
                size='sm',
                tooltip=t('Hide'),
                on_click=DeskState.hide_card,
                value=card,
                key=f'home-hide-{card}',
            ),
        )

    return action


def day_card(s: Sonare, action):
    calls = metrics.in_period(s.history, 'today', s.now or time.time())
    answered = sum(r.answered_at is not None for r in calls)
    missed = sum(r.incoming and r.answered_at is None for r in calls)
    failed = sum(not r.incoming and r.answered_at is None for r in calls)
    mos = metrics.mean(r.mos for r in calls)
    with Card(title=t('Today'), icon='activity', key='today'):
        yield action('today')
        with Grid(cols=6, gap=2):
            yield Stat(t('Calls'), len(calls), size='sm')
            yield Stat(t('Answered'), answered, size='sm')
            yield Stat(
                t('Missed', ctx='plural'), missed, size='sm', dot='destructive' if missed else None
            )
            yield Stat(t('Failed'), failed, size='sm', dot='destructive' if failed else None)
            yield Stat(t('On line'), clock(sum(r.duration for r in calls)), size='sm')
            tone = None if mos is None else ('success' if mos >= GOOD_MOS else 'warning')
            yield Stat(t('Average MOS'), measured(mos, digits=2), size='sm', dot=tone)


def scripts_card(s: Sonare, action):
    meta = t('{n} pinned', n=sum(sc.pinned for sc in s.automation.scripts))
    with Card(title=t('Pinned scripts'), icon='scroll-text', meta=meta, key='pinned'):
        yield action(
            'pinned',
            Button(t('Scripts'), icon='chevron-right', variant='ghost', size='sm', to='automation'),
        )
        yield from automation.pinned(s)


def contacts_card(s: Sonare, action):
    d = s.desk
    with Card(title=t('Contacts'), icon='user', key='home-contacts'):
        yield action(
            'contacts',
            Button(t('Contacts'), icon='chevron-right', variant='ghost', size='sm', to='contacts'),
        )
        yield Input(
            d.contact_search,
            placeholder=t('Search contact'),
            type='search',
            icon='search',
            key='contact-search',
        )
        needle = d.contact_search.value.strip().lower()
        people = [
            c for c in s.contacts.items if needle in f'{c.name} {" ".join(c.numbers)}'.lower()
        ]
        if not people:
            yield Text(
                t('No contacts.') if not s.contacts.items else t('Nothing with this name.'),
                size='sm',
                muted=True,
            )
        for person in people[:RECENT]:
            number = person.numbers[0] if person.numbers else ''
            yield Row(
                Avatar(name=person.name, size=8),
                Column(
                    Text(person.name, weight='medium', truncate=True),
                    Text(number or t('no number'), size='xs', muted=True, mono=True),
                    gap=0,
                    grow=True,
                ),
                Button(
                    icon='phone',
                    variant='ghost',
                    size='sm',
                    tooltip=t('Call {name}', name=person.name),
                    on_click=Sonare.redial,
                    value=number,
                    disabled=not number,
                    key=f'home-call-{person.id}',
                ),
                gap=3,
                align='center',
                key=f'home-contact-{person.id}',
            )
