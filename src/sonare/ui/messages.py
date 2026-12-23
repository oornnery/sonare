"""Messages: SIP conversations on the left and the open conversation on the right."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Avatar,
    Badge,
    Button,
    Card,
    Column,
    DropdownMenu,
    Element,
    Empty,
    Item,
    MenuItem,
    Row,
    Scroll,
    Text,
    Toggle,
    prompt,
)
from ardor.components.groups import ItemActions, ItemContent, ItemMedia

from sonare.contacts import bridge, store
from sonare.contacts.chat import chat
from sonare.contacts.messages import MessagesState
from sonare.contacts.state import ContactsState
from sonare.desk.panes import list_head, page_top, panes
from sonare.fmt import party, short_when
from sonare.i18n import t
from sonare.state import Sonare  # noqa: TC001 (Ardor reads the handler annotation)

if TYPE_CHECKING:
    from sonare.contacts.store import Contact, Conversation

PREVIEW = (
    400  # characters of the last message in the list; the rest is the ellipsis and Ardor's hover
)


def open_chat(s: Sonare, peer: str) -> None:
    if peer.strip():
        bridge.open_chat(s, peer.strip())


def ask_peer(s: Sonare) -> None:
    prompt(
        t('To whom?'),
        on_submit=open_chat,
        title=t('New message'),
        placeholder='1002@pbx.local',
        cancel=t('Cancel'),
    )


def shown(s: Sonare, talks: tuple[Conversation, ...]) -> list[Conversation]:
    """The conversations that the search and filter let through."""
    needle = s.messages.search.value.strip().lower()
    found = []
    for talk in talks:
        if s.messages.only_unread and not talk.unread:
            continue
        name = store.name_of(talk.peer, s.contacts.items)
        if needle in f'{name} {talk.peer} {talk.last}'.lower():
            found.append(talk)
    return found


def messages(s: Sonare):
    m = s.messages
    talks = shown(s, m.conversations)
    yield from page_top(
        t('Messages'),
        Button(
            t('New conversation'),
            icon='plus',
            variant='default',
            size='sm',
            on_click=ask_peer,
            key='new-talk',
        ),
        description=t('SIP conversations with extensions and contacts.'),
    )
    open_now = m.viewing and bool(m.current)
    with panes(s, 'messages', 'people open' if open_now else 'people'):
        with (
            Card(pad=0, key='talks', css={'min-height': '0', 'overflow': 'hidden'}),
            Column(gap=0, css={'height': '100%', 'min-height': '0'}),
        ):
            yield from talk_list(s, talks)
        with Card(pad=4, key='talk', css={'min-height': '0', 'overflow': 'auto'}):
            if open_now:
                yield from conversation(s, m.current)
            else:
                yield Empty(
                    icon='message-square',
                    title=t('Pick a conversation'),
                    description=t('Messages with an extension or contact appear here.'),
                    css={'height': '100%'},
                )


# ---------------------------------------------------------------- list


def talk_list(s: Sonare, talks: list[Conversation]):
    m = s.messages
    total = len(m.conversations)
    word = t('conversation') if total == 1 else t('conversations')
    yield from list_head(
        m.search,
        t('Name, number or message'),
        t('{shown} of {total} {word}', shown=len(talks), total=total, word=word),
        Toggle(MessagesState.only_unread, t('Unread'), icon='mail', size='sm', key='only-unread'),
        key='talk-search',
    )
    with Scroll(grow=True, css={'min-height': '0'}), Column(gap=0, pad='0.5rem 0.5rem 3.5rem'):
        if talks:
            for talk in talks:
                yield talk_row(s, talk)
        elif total:
            yield Text(t('No conversation matches'), size='sm', muted=True, pad=3)
        else:
            yield Empty(
                Button(
                    t('New conversation'),
                    icon='plus',
                    size='sm',
                    on_click=ask_peer,
                    key='empty-new-talk',
                ),
                icon='message-square',
                title=t('No conversations'),
                description=t('Start one to exchange SIP messages.'),
            )


def talk_row(s: Sonare, talk: Conversation):
    name = store.name_of(talk.peer, s.contacts.items)
    preview = (t('You: ') if talk.outgoing else '') + ' '.join(talk.last.split())[:PREVIEW]
    marks = [Text(short_when(talk.at), size='xs', muted=True)]
    if talk.unread:
        marks.insert(0, Badge(str(talk.unread), key=f'unread-{talk.peer}'))
    return Item(
        ItemMedia(Avatar(name=name or talk.peer)),
        ItemContent(
            Text(
                name or party(talk.peer),
                weight='semibold' if talk.unread else 'medium',
                truncate=True,
                mono=not name,
            ),
            Text(preview, size='xs', muted=True, truncate=True),
        ),
        ItemActions(*marks),
        size='sm',
        variant='muted' if s.messages.viewing and talk.peer == s.messages.current else 'default',
        on_click=open_chat,
        value=talk.peer,
        key=f'talk-{talk.peer}',
    )


# ---------------------------------------------------------------- conversation


def conversation(s: Sonare, peer: str):
    owner = store.contact_of_peer(peer, s.contacts.items)
    yield head(peer, owner)
    yield from chat(s, owner, owner.name if owner else '')


def head(peer: str, owner: Contact | None):
    name = owner.name if owner else party(peer)
    sub = peer if owner else t('Not in contacts')
    if owner is not None:
        other = Button(
            t('View contact'),
            icon='user',
            variant='outline',
            size='sm',
            on_click=bridge.show_contact,
            value=owner.id,
            key='open-contact',
        )
    else:
        other = Button(
            t('Save contact'),
            icon='user-plus',
            variant='outline',
            size='sm',
            on_click=bridge.save_stranger,
            value=peer,
            key='save-stranger',
        )
    menu = [
        MenuItem(
            t('Delete conversation'),
            bridge.ask_delete_chat,
            value=peer,
            icon='trash-2',
            destructive=True,
        )
    ]
    return Row(
        Element(
            'span',
            Button(
                icon='arrow-left',
                variant='ghost',
                size='sm',
                tooltip=t('Back to list'),
                on_click=bridge.close,
                key='talk-back',
            ),
            classes='back-only',
        ),
        Avatar(name=name, size=10),
        Column(
            Text(name, weight='semibold', size='lg', truncate=True, mono=not owner),
            Text(sub, size='sm', muted=True, truncate=True),
            gap=0,
            grow=True,
        ),
        Button(
            t('Call', ctx='verb'),
            icon='phone',
            size='sm',
            on_click=ContactsState.call,
            value=peer,
            key='talk-call',
        ),
        other,
        DropdownMenu(
            trigger_icon='ellipsis', items=menu, align='end', tooltip=t('More'), key='talk-more'
        ),
        gap=3,
        align='center',
        key='talk-head',
        cls='talk-head',
    )
