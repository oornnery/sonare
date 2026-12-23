"""The shell: menus, sidebar, header, floating phone and status bar.

Screens only read the state and point at handlers; no SIP happens during rendering.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Appearance,
    Badge,
    Breadcrumb,
    Button,
    Card,
    Column,
    DropdownMenu,
    Element,
    Header,
    Html,
    Icon,
    MenuItem,
    NavItem,
    Outlet,
    Page,
    Popover,
    Row,
    SearchButton,
    Separator,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    Spacer,
    StatusBar,
    Text,
    current_page,
    navigate,
)

from sonare import __version__
from sonare.desk.state import DeskState
from sonare.fmt import clock, party
from sonare.i18n import t
from sonare.paths import DEFAULT_PROFILE, active_profile
from sonare.settings.state import SettingsState
from sonare.settings.views import LOOK_LABELS
from sonare.state import Sonare
from sonare.ui.commands import ALL_PAGES, PAGES, brand_menu, dialogs, menubar, palette
from sonare.ui.dialer import KEYPAD, dock, floating
from sonare.ui.manage import ENGINE, account_dialog

if TYPE_CHECKING:
    from sonare.telephony.models import CallInfo

__all__ = ('KEYPAD', 'SHELL_CSS', 'call_state', 'shell')  # history.py reads KEYPAD from here
MAX_BADGE = 100  # from here on the unread badge shows '99+'
SHELL_CSS = Path(__file__).with_name('shell.css').read_text(encoding='utf-8')
CALL_STATE = {
    'CALLING': t('Calling'),
    'INCOMING': t('Ringing'),
    'EARLY': t('Ringing'),
    'CONNECTING': t('Connecting'),
    'CONFIRMED': t('On call'),
}


def go_history(state: Sonare) -> None:
    navigate('history')


def go_back(state: Sonare) -> None:
    navigate(-1)


def go_forward(state: Sonare) -> None:
    navigate(1)


def call_state(s: Sonare, call: CallInfo) -> str:
    if call.held:
        return t('On hold')
    return CALL_STATE.get(call.state, call.state)


def call_timer(s: Sonare):
    """The answered call's timer sits in the header: there it covers nothing on the page."""
    active = next((c for c in s.calls if c.answered_at is not None), None)
    if active is not None and active.answered_at is not None:
        elapsed = clock(s.now - active.answered_at)
        yield Html(
            t'<button class="fab-timer" onclick={go_history}>{elapsed}</button>', key='fab-timer'
        )


def loss_warning(s: Sonare):
    """While the loss is simulated every call sounds bad: the header says why, on any page."""
    p = s.prefs.saved
    if p.rx_drop_pct or p.tx_drop_pct:
        yield Button(
            icon='triangle-alert',
            variant='ghost',
            size='sm',
            tooltip=t(
                'Simulating packet loss: received {rx}%, sent {tx}%',
                rx=p.rx_drop_pct,
                tx=p.tx_drop_pct,
            ),
            on_click=Sonare.open_settings,
            value='audio',
            key='loss-warning',
        )


def dnd_bell(s: Sonare):
    """The bell toggles do not disturb on all accounts; the number says how many are on."""
    on = sum(v.account.dnd for v in s.accounts)
    total = sum(v.account.enabled for v in s.accounts)
    tip = (
        t('Do not disturb on in {n} of {total} accounts — click to turn off', n=on, total=total)
        if on
        else t('Do not disturb on all accounts')
    )
    with Element('span', classes='bell', key='bell'):
        yield Button(
            icon='bell-off' if on else 'bell',
            variant='ghost',
            size='sm',
            tooltip=tip,
            on_click=Sonare.toggle_dnd_all,
            disabled=not s.accounts,
            key='dnd-all',
        )
        if on:
            yield Element('span', str(on), classes='bell-count')


def header_tools(s: Sonare):
    """Bell, light/dark and appearance: three buttons of the same size, in this order."""
    yield from dnd_bell(s)
    dark = s.prefs.look.mode == 'dark'
    yield Button(
        icon='sun' if dark else 'moon',
        variant='ghost',
        size='sm',
        tooltip=t('Light theme') if dark else t('Dark theme'),
        on_click=Sonare.choose_theme,
        value='light' if dark else 'dark',
        key='mode',
    )
    yield Popover(
        Text(t('Appearance'), weight='semibold'),
        Text(t('Applies at once and is saved.'), size='xs', muted=True),
        Appearance(
            s.prefs.look,
            heading=False,
            labels=LOOK_LABELS,
            on_change=SettingsState.restyle,
            key='look-panel',
        ),
        trigger_icon='palette',
        variant='ghost',
        size='sm',
        open=Sonare.look_open,
        align='end',
        key='theme',
    )


def shell(s: Sonare):
    page = current_page() or 'home'
    with Column(gap=0, grow=True):
        yield menubar(s)
        with Row(gap=0, grow=True, align='stretch'):
            yield sidebar(s)
            with Page(gap=4):
                with Header():
                    yield SidebarTrigger(Sonare.collapsed)
                    yield Separator(orientation='vertical', height=4)
                    yield Button(
                        icon='arrow-left',
                        variant='ghost',
                        size='sm',
                        tooltip=t('Back'),
                        on_click=go_back,
                        key='back',
                    )
                    yield Button(
                        icon='arrow-right',
                        variant='ghost',
                        size='sm',
                        tooltip=t('Forward'),
                        on_click=go_forward,
                        key='forward',
                    )
                    yield Breadcrumb([(ALL_PAGES.get(page, (page, ''))[0], page)], to=True)
                    yield Spacer()
                    yield SearchButton(t('Search or call...'))
                    yield from call_timer(s)
                    yield from loss_warning(s)
                    yield Badge(ENGINE[s.engine][0], tone='outline', dot=ENGINE[s.engine][1])
                    yield from header_tools(s)
                if s.engine == 'failed':
                    yield Alert(
                        t('The SIP engine did not start'), s.engine_detail, tone='destructive'
                    )
                for call in s.calls:
                    if call.ringing:
                        yield ringing(s, call)
                yield Outlet()
            yield from dock(s)
        with StatusBar():
            ready = sum(v.status in ('registered', 'ready') for v in s.accounts)
            yield Text(
                t('{ready}/{total} accounts', ready=ready, total=len(s.accounts)),
                size='xs',
                muted=True,
            )
            yield Spacer()
            yield Text(s.engine_detail or ENGINE[s.engine][0], size='xs', muted=True)
    yield from floating(s)
    yield palette(s)
    yield account_dialog(s.form)
    yield from dialogs(s)


def unread(s: Sonare) -> str | int:
    """Unread messages, for the menu badge; from 100 up, '99+'."""
    total = sum(talk.unread for talk in s.messages.conversations)
    return total if total < MAX_BADGE else f'{MAX_BADGE - 1}+'


def sidebar(s: Sonare):
    with Sidebar(collapsed=s.collapsed):
        with Element('div', classes='brand'):
            yield DropdownMenu(
                '' if s.collapsed else 'Sonare',
                trigger_icon='audio-waveform',
                items=brand_menu(s),
                variant='ghost',
                tooltip=t('Sonare menu'),
                key='brand',
            )
            if not s.collapsed:
                profile = active_profile()
                named = '' if profile == DEFAULT_PROFILE else f' · {profile}'
                yield Text(f'v{__version__}{named}', size='xs', muted=True, cls='brand-version')
                yield Icon('chevrons-up-down', size=14, cls='brand-more')
        with SidebarGroup(t('Platform')):
            for page, (title, icon) in PAGES.items():
                yield NavItem(
                    title, icon=icon, to=page, badge=unread(s) if page == 'messages' else 0
                )
        with SidebarFooter():
            yield NavItem(t('Settings'), icon='sliders-horizontal', to='settings')
            yield NavItem(t('Shortcuts'), icon='keyboard', on_click=DeskState.show_shortcuts)
            if not s.collapsed:
                ready = sum(v.status in ('registered', 'ready') for v in s.accounts)
                failed = any(v.status == 'failed' for v in s.accounts)
                with Card(pad=3, key='accounts-summary'):
                    yield Badge(
                        t('{ready} of {total} accounts ready', ready=ready, total=len(s.accounts)),
                        tone='outline',
                        dot='destructive' if failed else 'success',
                    )
                    yield Text(
                        s.engine_detail or ENGINE[s.engine][0], size='xs', muted=True, truncate=True
                    )


def ringing(s: Sonare, call: CallInfo):
    """The call that is ringing shows on any screen, with Answer and Decline."""
    with Card(pad=3, key=f'ringing-{call.ref}'), Row(gap=3, align='center'):
        yield Icon('phone-incoming', size=18)
        with Column(gap=0, grow=True):
            yield Text(party(call.remote), weight='medium', truncate=True)
            yield Text(
                t('Incoming call · {account}', account=s.label_of(call.account_id)),
                size='xs',
                muted=True,
            )
        yield Button(
            t('Answer'),
            icon='phone',
            variant='primary',
            size='sm',
            on_click=Sonare.answer,
            value=call.ref,
            key=f'answer-{call.ref}',
        )
        yield Button(
            t('Decline'),
            icon='phone-off',
            variant='destructive',
            size='sm',
            on_click=Sonare.reject,
            value=call.ref,
            key=f'reject-{call.ref}',
        )
        yield DropdownMenu(
            trigger_icon='chevron-down',
            items=[
                MenuItem(t('Busy (486)'), Sonare.reject, value=call.ref, icon='phone-off'),
                MenuItem(
                    t('Unavailable (480)'),
                    Sonare.reject_unavailable,
                    value=call.ref,
                    icon='phone-missed',
                ),
            ],
            align='end',
            key=f'reject-more-{call.ref}',
        )
