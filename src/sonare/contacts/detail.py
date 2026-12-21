"""The open contact: header and the Details, Messages and Calls tabs; or the standalone
conversation."""

from __future__ import annotations

import textwrap
import time
from typing import TYPE_CHECKING

from ardor import (
    Avatar,
    Badge,
    Button,
    Column,
    DropdownMenu,
    Element,
    Empty,
    Grid,
    Item,
    MenuItem,
    MenuSeparator,
    Row,
    Tabs,
    Text,
)
from ardor.components.groups import ItemActions, ItemContent

from sonare.contacts import bridge, store
from sonare.contacts.chat import chat, unread_of
from sonare.contacts.state import ContactsState
from sonare.contacts.store import number_key
from sonare.diagnostics.state import DiagState
from sonare.fmt import party, short_when
from sonare.i18n import t
from sonare.state import DIRECT_LABEL
from sonare.telephony.models import DIRECT

if TYPE_CHECKING:
    from ardor.components.content import Tone

    from sonare.contacts.state import Presence
    from sonare.contacts.store import Contact
    from sonare.state import Sonare
    from sonare.telephony.models import CallRecord

# the dialog state the BLF reports (RFC 4235), when the engine passes it in the note
BLF: dict[str, tuple[str, Tone]] = {
    'terminated': (t('free'), 'success'),
    'trying': (t('calling'), 'warning'),
    'proceeding': (t('calling'), 'warning'),
    'early': (t('ringing'), 'warning'),
    'confirmed': (t('on a call'), 'destructive'),
}
LINE: dict[str, tuple[str, Tone]] = {
    'available': (t('free'), 'success'),
    'busy': (t('busy'), 'destructive'),
}
PRESENCE: dict[str, tuple[str, Tone]] = {
    'available': (t('Available'), 'success'),
    'busy': (t('Busy'), 'destructive'),
    'offline': (t('Unavailable'), 'secondary'),
    'unknown': (t('Unknown'), 'outline'),
}
LAST_PREVIEW = 80  # characters of the last message on the Details tab
MAX_CALLS = 30


def line_state(p: Presence) -> tuple[str, Tone]:
    """What to show for a subscription: the line state (BLF) or the presence."""
    if p.blf:
        return BLF.get(p.note) or LINE.get(p.status, (t('no state'), 'secondary'))
    label, tone = PRESENCE[p.status]
    return (t('{label} · {note}', label=label, note=p.note) if p.note else label), tone


def account_label(s: Sonare, account_id: str) -> str:
    if account_id == DIRECT:
        return DIRECT_LABEL
    return next((v.account.label for v in s.accounts if v.account.id == account_id), account_id)


def detail(s: Sonare):
    c = s.contacts
    contact = c.contact(c.selected)
    if c.stranger:
        yield from stranger(s)
    elif contact is None:
        yield Empty(
            icon='user',
            title=t('Choose a contact'),
            description=t('Numbers, messages and calls with them appear here.'),
            css={'height': '100%'},
        )
    else:
        yield head(contact)
        with Tabs(
            value=c.tab,
            tabs=tabs(s, contact),
            on_change=bridge.set_tab,
            key='contact-tabs',
            cls='fill',
        ):
            if c.tab == 'chat':
                yield from chat(s, contact, contact.name, link=True)
            elif c.tab == 'calls':
                yield from calls(s, contact)
            else:
                yield from info(s, contact)


def tabs(s: Sonare, c: Contact) -> list[tuple[str, str]]:
    unread = unread_of(s, c)
    messages = t('Messages ({n})', n=unread) if unread else t('Messages')
    return [('info', t('Details')), ('chat', messages), ('calls', t('Calls'))]


def head_menu(c: Contact) -> list[MenuItem | MenuSeparator]:
    return [
        MenuItem(t('Duplicate'), ContactsState.duplicate, value=c.id, icon='files'),
        MenuItem(t('Copy as text'), ContactsState.copy_contact, value=c.id, icon='copy'),
        MenuItem(
            t('Remove from favorites') if c.favorite else t('Favorite'),
            ContactsState.toggle_favorite,
            value=c.id,
            icon='star',
        ),
        *(
            [
                MenuItem(
                    t('Subscribe again'),
                    ContactsState.resubscribe,
                    value=c.id,
                    icon='refresh-cw',
                )
            ]
            if c.blf or c.watch
            else []
        ),
        MenuSeparator(),
        MenuItem(
            t('Delete'),
            ContactsState.ask_delete,
            value=c.id,
            icon='trash-2',
            destructive=True,
        ),
    ]


def head(c: Contact):
    count = t(' · {n} numbers', n=len(c.numbers)) if len(c.numbers) > 1 else ''
    menu = head_menu(c)
    return Row(
        Element(
            'span',
            Button(
                icon='arrow-left',
                variant='ghost',
                size='sm',
                tooltip=t('Back to list'),
                on_click=bridge.close,
                key='detail-back',
            ),
            classes='back-only',
        ),
        Avatar(name=c.name, size=10),
        Column(
            Text(c.name, weight='semibold', size='lg', truncate=True),
            Text(c.numbers[0] + count, size='sm', muted=True, truncate=True),
            gap=0,
            grow=True,
        ),
        Button(
            t('Call', ctx='verb'),
            icon='phone',
            size='sm',
            on_click=ContactsState.call,
            value=c.numbers[0],
            key='detail-call',
        ),
        Button(
            t('Message'),
            icon='message-square',
            variant='outline',
            size='sm',
            on_click=bridge.message_number,
            value=c.numbers[0],
            key='detail-message',
        ),
        Button(
            t('Edit'),
            icon='pencil',
            variant='outline',
            size='sm',
            on_click=ContactsState.edit,
            value=c.id,
            key='detail-edit',
        ),
        DropdownMenu(
            trigger_icon='ellipsis', items=menu, align='end', tooltip=t('More'), key='detail-more'
        ),
        gap=3,
        align='center',
        key='detail-head',
    )


# ---------------------------------------------------------------- Details


def info(s: Sonare, c: Contact):
    with Column(gap=2):
        for i, number in enumerate(c.numbers):
            yield Item(
                ItemContent(
                    Text(c.label(i), size='xs', muted=True),
                    Text(number, mono=True, weight='semibold'),
                ),
                ItemActions(
                    Button(
                        icon='copy',
                        variant='ghost',
                        size='sm',
                        tooltip=t('Copy'),
                        on_click=ContactsState.copy_number,
                        value=number,
                        key=f'copy-{i}',
                    ),
                    Button(
                        icon='message-square',
                        variant='ghost',
                        size='sm',
                        tooltip=t('Message'),
                        on_click=bridge.message_number,
                        value=number,
                        key=f'message-{i}',
                    ),
                    Button(
                        t('Call', ctx='verb'),
                        icon='phone',
                        size='sm',
                        on_click=ContactsState.call,
                        value=number,
                        key=f'call-{c.id}-{i}',
                    ),
                ),
                variant='outline',
                size='sm',
                key=f'number-{i}',
            )
    with Grid(cols='9rem 1fr', gap=2, pad='0.5rem 0'):
        yield from props(s, c)


def props(s: Sonare, c: Contact):
    usable = c.account and any(v.account.id == c.account and v.account.enabled for v in s.accounts)
    yield Text(t('Account'), muted=True)
    if usable:
        yield Text(account_label(s, c.account))
    else:
        default = t('Default ({account})', account=account_label(s, s.outgoing))
        yield Text(default)
    watch = next((p for p in s.contacts.presence if p.contact_id == c.id), None)
    yield Text('BLF', muted=True)
    yield subscription(s, c, watch) if c.blf else Text(t('off', ctx='fem'))
    if c.watch:
        yield Text(t('Presence'), muted=True)
        yield subscription(s, c, watch)
    for title, value in (
        (t('Last call'), last_call(s, c)),
        (t('Last message'), last_message(s, c)),
        (t('Notes'), c.notes),
        (t('Company'), c.company),
        ('E-mail', c.email),
        (t('Tags'), ', '.join(c.tags)),
    ):
        if value:
            yield Text(title, muted=True)
            yield Text(value, key=f'prop-{title}')


def outcome_of(r: CallRecord) -> str:
    """The duration of the answered call, or the code it ended with."""
    if r.answered_at is None:
        return str(r.code or '—')
    return f'{int(r.duration // 60)}:{int(r.duration % 60):02d}'


def last_call(s: Sonare, c: Contact) -> str:
    found = calls_with(c, s.history)
    if not found:
        return ''
    r = found[0]
    return f'{short_when(r.started_at)} · {outcome_of(r)}'


def last_message(s: Sonare, c: Contact) -> str:
    talk = next((x for x in s.messages.conversations if store.contact_of_peer(x.peer, (c,))), None)
    if talk is None:
        return ''
    preview = textwrap.shorten(talk.last, LAST_PREVIEW, placeholder='…')
    return f'{short_when(talk.at)} · {preview}'


def subscription(s: Sonare, c: Contact, watch: Presence | None):
    if watch is None:
        return Text(
            t('no host to subscribe to: give the account a domain or use number@host'),
            muted=True,
        )
    label, tone = line_state(watch)
    where = t(' (through account {account})', account=account_label(s, watch.account_id))
    return Row(
        Badge(label, tone='outline', dot=tone, key=f'state-{c.id}'), Text(where, muted=True), gap=1
    )


def stranger(s: Sonare):
    peer = s.contacts.stranger
    menu = [
        MenuItem(
            t('Delete conversation'),
            bridge.ask_delete_chat,
            value=peer,
            icon='trash-2',
            destructive=True,
        )
    ]
    yield Row(
        Avatar(name=peer, size='lg'),
        Column(
            Text(peer, weight='semibold', size='lg', mono=True, truncate=True),
            Text(t('Not in contacts'), size='sm', muted=True),
            gap=0,
            grow=True,
        ),
        Button(
            t('Call', ctx='verb'),
            icon='phone',
            size='sm',
            on_click=ContactsState.call,
            value=peer,
            key='detail-call',
        ),
        Button(
            t('Save contact'),
            icon='user-plus',
            variant='outline',
            size='sm',
            on_click=bridge.save_stranger,
            value=peer,
            key='save-stranger',
        ),
        DropdownMenu(
            trigger_icon='ellipsis', items=menu, align='end', tooltip=t('More'), key='detail-more'
        ),
        gap=3,
        align='center',
        key='detail-head',
    )
    yield from chat(s, None, link=True)


# ---------------------------------------------------------------- Calls


def calls_with(c: Contact, history: tuple[CallRecord, ...]) -> list[CallRecord]:
    """The history calls with any of the contact's numbers (the host need not match)."""
    keys = {number_key(n) for n in c.numbers}
    keys |= {k.split('@', 1)[0] for k in keys}
    found = []
    for r in history:
        key = number_key(r.remote)
        if key in keys or key.split('@', 1)[0] in keys:
            found.append(r)
    return found[:MAX_CALLS]


def calls(s: Sonare, c: Contact):
    rows = calls_with(c, s.history)
    if not rows:
        yield Empty(
            icon='phone',
            title=t('No calls'),
            description=t('Calls with this contact appear here.'),
            css={'height': '100%'},
        )
        return
    with Row(align='center', justify='between'):
        yield Text(t('Recent calls'), size='sm', muted=True)
        yield Button(
            t('View in History'),
            icon='history',
            variant='ghost',
            size='sm',
            on_click=bridge.show_calls,
            value=c.id,
            key='open-history',
        )
    with Column(gap=1):
        for r in rows:
            answered = r.answered_at is not None
            icon = 'phone-incoming' if r.incoming else 'phone-outgoing'
            icon = 'phone-missed' if r.incoming and not answered else icon
            outcome = outcome_of(r)
            yield Item(
                title=party(r.remote),
                description=r.account_label or account_label(s, r.account_id),
                icon=icon,
                actions=[
                    Text(outcome, size='xs', muted=True, mono=True),
                    Text(
                        time.strftime('%d/%m %H:%M', time.localtime(r.started_at)),
                        size='xs',
                        muted=True,
                    ),
                ],
                size='sm',
                on_click=DiagState.open_record,
                value=r.id,
                key=f'contact-call-{r.id}',
            )
