"""The contacts screen: the address book on the left, the open contact on the right. Only reads
the state."""

from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Avatar,
    Badge,
    Button,
    Card,
    Column,
    Empty,
    Grid,
    Html,
    Icon,
    Input,
    Item,
    Row,
    Scroll,
    Select,
    Sheet,
    Switch,
    Text,
    TextArea,
    Toggle,
)
from ardor.components.groups import ItemActions, ItemContent, ItemMedia

from sonare.contacts import bridge, store
from sonare.contacts.detail import account_label, detail, line_state
from sonare.contacts.form import ContactForm
from sonare.contacts.state import ContactsState
from sonare.desk.panes import list_head, page_top, panes
from sonare.i18n import t

if TYPE_CHECKING:
    from ardor import Node

    from sonare.contacts.state import Presence
    from sonare.contacts.store import Contact
    from sonare.state import Sonare

MAX_STRANGERS = 30  # conversations outside the address book listed
PREVIEW = 400  # characters of the last message; Ardor cuts with an ellipsis and shows all on hover
_COLUMN = {'height': '100%', 'min-height': '0'}
_CARD = {'min-height': '0', 'overflow': 'hidden'}
_PUNCTUATION = re.compile(r'[\s().\-]')
_MONITOR = [
    ('', t("Don't monitor")),
    ('blf', t('BLF: free, ringing or on a call')),
    ('presence', t('Presence')),
]


def matches(c: Contact, needle: str) -> bool:
    """Search by name, number, note, company or tag; `4002-8922` finds `1140028922`."""
    hay = ' '.join((c.name, c.company, c.notes, *c.numbers, *c.labels, *c.tags))
    digits = _PUNCTUATION.sub('', needle)
    return needle in hay.lower() or (digits.isdigit() and any(digits in n for n in c.numbers))


def letter(name: str) -> str:
    first = unicodedata.normalize('NFD', name[:1])[:1].upper()
    return first if first.isalpha() else '#'


def owners(s: Sonare) -> dict[str, int]:
    """The contact of each peer with messages; a number without a host matches any host."""
    found = {}
    for conv in s.messages.conversations:
        owner = store.contact_of_peer(conv.peer, s.contacts.items)
        if owner is not None:
            found[conv.peer] = owner.id
    return found


# ---------------------------------------------------------------- page


def contacts(s: Sonare):
    c = s.contacts
    yield from page_top(
        t('Contacts'),
        Button(
            t('Import'),
            icon='upload',
            variant='outline',
            size='sm',
            tooltip=t('CSV (Google, Outlook) or vCard (.vcf)'),
            on_click=ContactsState.ask_import,
            key='import',
        ),
        Button(
            t('Export'),
            icon='download',
            variant='outline',
            size='sm',
            tooltip=t('Export vCard'),
            on_click=ContactsState.ask_export,
            key='export',
        ),
        Button(
            t('New contact'),
            icon='plus',
            variant='default',
            size='sm',
            on_click=ContactsState.new,
            key='new-contact',
        ),
        description=t('Contacts, BLF of monitored extensions and SIP messages.'),
    )
    for box in c.mailboxes:
        if box.waiting:
            yield Alert(
                t('Voicemail on {label}', label=box.label),
                box.summary or t('There are new messages'),
                tone='info',
                icon='voicemail',
                key=f'mwi-{box.account_id}',
            )
    yield from watched(s)
    # the list and the detail reach the footer; in a narrow window one or the other shows
    # (people.css)
    shown = 'people'
    if c.selected or c.stranger:
        shown += ' open'
    if c.presence:
        shown += ' watched'
    with panes(s, 'contacts', shown):
        with Card(pad=0, css=_CARD), Column(gap=0, css=_COLUMN):
            yield from contact_list(s)
        if c.stranger or c.contact(c.selected):
            with Card(pad=4, css={'min-height': '0', 'overflow': 'auto'}, key='contact-detail'):
                yield from detail(s)
        else:
            yield Empty(
                icon='user',
                title=t('Choose a contact'),
                description=t('Numbers, messages and calls with them appear here.'),
            )
    yield contact_sheet(s)


def watched(s: Sonare):
    """The Monitored card: line state (or presence) of those with a subscription. Click toggles."""
    c = s.contacts
    shown = [(p, contact) for p in c.presence if (contact := c.contact(p.contact_id))]
    if not shown:
        return
    with (
        Card(
            title=t('Monitored'),
            description=t('Extension state with BLF. Click to call.'),
            key='watched',
        ),
        Grid(min_cell='14rem', gap=2, cls='watched'),
    ):
        for p, contact in shown:
            label, tone = line_state(p)
            number = contact.numbers[0]
            yield Item(
                title=contact.name,
                description=label if number == contact.name else f'{number} · {label}',
                media=Html(t'<span class="blf-dot tone-{tone}"></span>'),
                variant='outline',
                size='sm',
                on_click=ContactsState.call,
                value=contact.numbers[0],
                key=f'watched-{contact.id}',
                tooltip=t('Call {number}', number=contact.numbers[0]),
            )


# ---------------------------------------------------------------- list


def contact_list(s: Sonare):
    c = s.contacts
    needle = c.search.value.strip().lower()
    rows = [x for x in c.items if (x.favorite or not c.only_favorites) and matches(x, needle)]
    total = len(c.items)
    word = t('contact') if total == 1 else t('contacts')
    yield from list_head(
        c.search,
        t('Name, number or note'),
        t('{shown} of {total} {word}', shown=len(rows), total=total, word=word),
        Toggle(
            ContactsState.only_favorites,
            t('Favorites'),
            icon='star',
            size='sm',
            key='only-favorites',
        ),
        key='contact-search',
    )
    with Scroll(grow=True, css={'min-height': '0'}), Column(gap=0, pad='0.25rem 0.5rem 3.5rem'):
        if not rows:
            yield from empty_list(c.items, needle or c.only_favorites)
        yield from letters(s, rows)
        yield from strangers(s)


def empty_list(items: tuple[Contact, ...], filtered: object):
    if items and filtered:
        yield Text(t('No contact matches this text'), size='sm', muted=True, pad=3)
        return
    yield Empty(
        Button(
            t('New contact'),
            icon='plus',
            size='sm',
            on_click=ContactsState.new,
            key='empty-new',
        ),
        icon='user',
        title=t('No contacts'),
        description=t('Create one or import from a CSV or vCard file.'),
    )


def letters(s: Sonare, rows: list[Contact]):
    presence = {p.contact_id: p for p in s.contacts.presence}
    unread: dict[int, int] = {}
    by_peer = owners(s)
    for conv in s.messages.conversations:
        if conv.peer in by_peer:
            unread[by_peer[conv.peer]] = unread.get(by_peer[conv.peer], 0) + conv.unread
    current = ''
    for contact in rows:
        if letter(contact.name) != current:
            current = letter(contact.name)
            yield Text(
                current,
                size='xs',
                muted=True,
                pad='0.5rem 0.75rem 0.25rem',
                key=f'letter-{current}',
            )
        yield contact_row(s, contact, presence.get(contact.id), unread.get(contact.id, 0))


def contact_row(s: Sonare, c: Contact, presence: Presence | None, unread: int):
    more = f'  +{len(c.numbers) - 1}' if len(c.numbers) > 1 else ''
    title = [Text(c.name, weight='medium', truncate=True)]
    if presence is not None:
        label, tone = line_state(presence)
        title.append(Badge('', tone='outline', dot=tone, tooltip=label, key=f'presence-{c.id}'))
    marks: list[Node] = [Badge(str(unread), key=f'unread-{c.id}')] if unread else []
    if c.favorite:
        marks.append(Icon('star', size=14, tooltip=t('Favorite', ctx='adj')))
    return Item(
        ItemMedia(Avatar(name=c.name)),
        ItemContent(
            Row(*title, gap=2, align='center'),
            Text(c.numbers[0] + more, size='xs', muted=True, mono=True, truncate=True),
        ),
        *([ItemActions(*marks)] if marks else []),
        size='sm',
        variant='muted' if c.id == s.contacts.selected else 'default',
        on_click=bridge.open_contact,
        value=c.id,
        key=f'contact-{c.id}',
    )


def strangers(s: Sonare):
    """Conversations with people not in the address book: they sit below the contacts."""
    known = owners(s)
    convs = [x for x in s.messages.conversations if x.peer not in known][:MAX_STRANGERS]
    if not convs:
        return
    yield Text(t('Not in contacts'), size='xs', muted=True, pad='0.75rem 0.75rem 0.25rem')
    for conv in convs:
        yield Item(
            ItemMedia(Avatar(name=conv.peer)),
            ItemContent(
                Text(conv.peer, weight='medium', truncate=True, mono=True),
                Text(' '.join(conv.last.split())[:PREVIEW], size='xs', muted=True, truncate=True),
            ),
            *(
                [ItemActions(Badge(str(conv.unread), key=f'unread-{conv.peer}'))]
                if conv.unread
                else []
            ),
            size='sm',
            variant='muted' if conv.peer == s.contacts.stranger else 'default',
            on_click=bridge.open_stranger,
            value=conv.peer,
            key=f'stranger-{conv.peer}',
        )


# ---------------------------------------------------------------- form


def contact_sheet(s: Sonare):
    f = s.contacts.form
    default = t('Default ({account})', account=account_label(s, s.outgoing))
    accounts = [('', default)]
    accounts += [(v.account.id, v.account.label) for v in s.accounts if v.account.enabled]
    if f.id:
        title, description = t('Edit contact'), f.name.value
    else:
        title, description = t('New contact'), t('Name, numbers and what to monitor.')
    with Sheet(
        open=f.open,
        on_change=ContactsState.cancel,
        title=title,
        description=description,
        key='contact-form',
    ):
        if f.error:
            yield Alert(f.error, tone='destructive', key='c-error')
        yield Input(f.name, label=t('Name'), placeholder=t('e.g.: Ana Ribeiro'), key='c-name')
        yield numbers_field(f)
        yield Select(
            ContactForm.account,
            accounts,
            label=t('Account'),
            key='c-account',
            description=t('Where to call, send messages and subscribe to BLF.'),
        )
        yield Select(
            ContactForm.monitor,
            _MONITOR,
            label=t('Monitor'),
            key='c-monitor',
            description=t(
                'BLF subscribes to the line state (SUBSCRIBE dialog) of the main number.'
            ),
        )
        yield TextArea(f.notes, label=t('Notes'), rows=3, key='c-notes')
        with Grid(cols=2, gap=3):
            yield Input(f.company, label=t('Company'), key='c-company')
            yield Input(f.email, label='E-mail', type='email', key='c-email')
        yield Input(f.tags, label='Tags', placeholder=t('client, support'), key='c-tags')
        yield Switch(ContactForm.favorite, t('Favorite', ctx='adj'), key='c-favorite')
        with Row(justify='end'):
            yield Button(t('Cancel'), variant='outline', on_click=ContactsState.cancel)
            yield Button(t('Save'), icon='save', on_click=ContactsState.save, key='c-save')


def numbers_field(f: ContactForm):
    with Column(gap=2):
        yield Text(t('Numbers'), size='sm', weight='medium')
        for i, row in enumerate(f.rows):
            yield number_row(i, row.label, row.number)
        with Row():
            yield Button(
                t('Number'),
                icon='plus',
                variant='outline',
                size='sm',
                on_click=ContactForm.add_row,
                key='c-add',
            )
        yield Text(
            t('The first one is the main one: it is the one BLF monitors.'), size='xs', muted=True
        )


def number_row(i: int, label: str, number: str):
    return Row(
        Input(
            label,
            placeholder=t('label'),
            on_change=ContactForm.set_label,
            value=i,
            width='7.5rem',
            key=f'c-label-{i}',
        ),
        Input(
            number,
            placeholder=t('Type the number'),
            on_change=ContactForm.set_number,
            value=i,
            grow=True,
            key=f'c-number-{i}',
        ),
        Button(
            icon='x',
            variant='ghost',
            size='sm',
            tooltip=t('Remove this number'),
            on_click=ContactForm.drop_row,
            value=i,
            key=f'c-drop-{i}',
        ),
        gap=2,
        align='center',
        key=f'c-row-{i}',
    )
