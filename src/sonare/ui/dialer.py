"""The phone: floating over the page, or docked in a column right of the content."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Button,
    ButtonGroup,
    Column,
    Element,
    Fab,
    Grid,
    Input,
    Item,
    Row,
    Select,
    SidePanel,
    Tabs,
    Text,
    Toggle,
    navigate,
)

from sonare.desk.layout import DOCK_MAX, DOCK_MIN
from sonare.desk.state import DeskState
from sonare.fmt import party
from sonare.i18n import t
from sonare.state import DIRECT_LABEL, Sonare
from sonare.telephony.models import DIRECT
from sonare.ui.manage import STATUS
from sonare.ui.messages import open_chat

if TYPE_CHECKING:
    from sonare.telephony.models import CallInfo

KEYPAD = '123456789*0#'
CALL_STATE = {
    'CALLING': t('Calling'),
    'INCOMING': t('Ringing'),
    'EARLY': t('Ringing'),
    'CONNECTING': t('Connecting'),
    'CONFIRMED': t('On call'),
}


def go_history(state: Sonare) -> None:
    state.desk.leave_phone()
    navigate('history')


def call_state(s: Sonare, call: CallInfo) -> str:
    if call.held:
        return t('On hold')
    return CALL_STATE.get(call.state, call.state)


def message_number(s: Sonare) -> None:
    """Opens the conversation with the dialed number."""
    open_chat(s, s.number.value)
    s.desk.leave_phone()
    navigate('messages')


def floating(s: Sonare):
    """The round button and, loose, the dialer."""
    yield Fab(
        'x' if s.desk.dialer else 'phone',
        t('Close the phone') if s.desk.dialer else t('Phone'),
        on_click=DeskState.toggle_dialer,
        key='fab',
    )
    if s.desk.dialer and not s.desk.docked:
        yield Element('div', *dialer(s), classes=phone_class(s, 'dialer'), key='dialer')


def phone_class(s: Sonare, name: str) -> str:
    """`aside`: in a narrow window the page shows instead of the phone."""
    return name if s.desk.phone_here() else f'{name} aside'


def dock(s: Sonare):
    """The docked column, widened by the handle: the content shrinks beside it (under ~1000px
    the CSS floats it)."""
    if s.desk.dialer and s.desk.docked:
        with SidePanel(
            size=DeskState.dock_width,
            minimum=DOCK_MIN,
            maximum=DOCK_MAX,
            side='right',
            on_change=DeskState.set_dock_width,
            cls=phone_class(s, 'dialer dock'),
            key='dialer',
        ):
            yield Element('div', *dialer(s), classes='dock-body')


def dialer(s: Sonare):
    options = [(DIRECT, DIRECT_LABEL, 'dot:info')]
    options += [
        (v.account.id, v.account.label, f'dot:{STATUS[v.status][1]}')
        for v in s.accounts
        if v.account.enabled
    ]
    docked = s.desk.docked
    yield Row(
        Select(
            Sonare.outgoing, options, on_change=Sonare.choose_outgoing, key='outgoing', grow=True
        ),
        Button(
            icon='minimize-2' if docked else 'maximize-2',
            variant='ghost',
            size='sm',
            tooltip=t('Undock') if docked else t('Dock to the side'),
            on_click=DeskState.toggle_dock,
            key='dialer-dock',
        ),
        Button(
            icon='x',
            variant='ghost',
            size='sm',
            tooltip=t('Close'),
            on_click=DeskState.close_dialer,
            key='dialer-close',
        ),
        gap=2,
        align='center',
    )
    for call in s.calls:
        if not call.ringing:
            yield Item(
                title=party(call.remote),
                description=call_state(s, call),
                icon='phone-call',
                on_click=go_history,
                key=f'dialer-call-{call.ref}',
                size='sm',
            )
    yield Tabs(
        value=DeskState.dialer_tab,
        tabs=[('keys', t('Keypad')), ('contacts', t('Contacts'))],
        key='dialer-tab',
    )
    if s.desk.dialer_tab == 'contacts':
        yield Column(*dialer_contacts(s), gap=1)
        return
    yield Row(
        Input(
            s.number,
            placeholder=t('Type the number'),
            type='tel',
            key='number',
            on_submit=Sonare.dial,
            grow=True,
        ),
        Button(icon='delete', variant='ghost', tooltip=t('Delete'), on_click=Sonare.backspace),
        gap=2,
        align='center',
    )
    yield keypad(s)
    yield actions(s)
    yield modes(s)


def keypad(s: Sonare):
    return Grid(
        *(
            Button(
                digit,
                variant='secondary',
                size='lg',
                width='100%',
                on_click=Sonare.press,
                value=digit,
                key=f'key-{digit}',
            )
            for digit in KEYPAD
        ),
        cols=3,
        gap=2,
        cls='keypad',
        key='key-tones-on' if s.prefs.saved.key_tones else 'keypad',  # keytones.js plays
    )


def dial_button(s: Sonare):
    return Button(
        t('Call', ctx='verb'),
        icon='phone',
        variant='primary',
        size='lg',
        key='dial',
        width='100%',
        on_click=Sonare.dial,
        disabled=s.engine != 'running',
    )


def hangup_button():
    return Button(
        t('Hang up'),
        icon='phone-off',
        variant='destructive',
        size='lg',
        key='dial',
        width='100%',
        on_click=Sonare.hangup_live,
    )


def actions(s: Sonare):
    last = next((r.remote for r in s.history if not r.incoming), '')
    redial_tip = t('Redial {number}', number=last) if last else t('No number dialed yet')
    return Grid(
        hangup_button() if s.calls else dial_button(s),
        Button(
            icon='rotate-ccw',
            variant='secondary',
            size='lg',
            tooltip=redial_tip,
            on_click=Sonare.redial,
            disabled=not last,
            key='redial',
        ),
        Button(
            icon='message-square',
            variant='secondary',
            size='lg',
            tooltip=t('Message'),
            on_click=message_number,
            disabled=not s.number.value.strip(),
            key='message',
        ),
        cols='1fr auto auto',
        gap=2,
    )


def modes(s: Sonare):
    """Do not disturb and auto answer belong to the chosen account; recording applies to all."""
    account = next((v.account for v in s.accounts if v.account.id == s.outgoing), None)
    direct = account is None
    why = t('Pick an account: this mode belongs to each account, not to a direct call')
    return ButtonGroup(
        Toggle(
            account is not None and account.dnd,
            t('DND'),
            on_change=Sonare.set_outgoing_dnd,
            disabled=direct,
            tooltip=why if direct else t('Do not disturb: rejects incoming calls'),
            key='mode-dnd',
        ),
        Toggle(
            account is not None and account.auto_answer,
            t('Auto'),
            on_change=Sonare.set_outgoing_auto,
            disabled=direct,
            tooltip=why if direct else t('Auto answer'),
            key='mode-auto',
        ),
        Toggle(
            s.auto_record,
            t('Record'),
            on_change=Sonare.set_auto_record,
            tooltip=t('Record all calls'),
            key='mode-record',
        ),
        key='modes',
    )


def dialer_contacts(s: Sonare):
    people = [c for c in s.contacts.items if c.numbers][:8]
    if not people:
        yield Text(t('No contact with a number.'), size='sm', muted=True)
    for person in people:
        yield Item(
            title=person.name,
            description=person.numbers[0],
            icon='phone',
            on_click=Sonare.dial_typed,
            value=person.numbers[0],
            key=f'dial-contact-{person.id}',
            size='sm',
        )
