"""The SIP conversation: bubbles per day, the delivery state, retry and the send field.

Whatever shows the conversation (the contact, or the Messages page) picks the peer in `bridge`.
"""

from __future__ import annotations

import time
from datetime import date
from typing import TYPE_CHECKING

from ardor import Alert, Button, Chat, ChatInput, ChatMessage, Element, Row, Select, Spacer, Text

from sonare.contacts import bridge, store
from sonare.contacts.messages import MessagesState, enabled_accounts
from sonare.fmt import day_label
from sonare.i18n import t
from sonare.state import DIRECT_LABEL
from sonare.telephony.models import DIRECT

if TYPE_CHECKING:
    from sonare.contacts.store import Contact, Message
    from sonare.state import Sonare

REASON_WIDTH = '16rem'


def stamp(m: Message) -> str:
    clock = time.strftime('%H:%M', time.localtime(m.at))
    match m.status:
        case 'sending':
            return t('{when} · Sending…', when=clock)
        case 'delivered':
            return t('{when} · Delivered', when=clock)
        case 'failed':
            return t('{when} · Not delivered', when=clock)
        case _:
            return clock


def failure(m: Message) -> str:
    code = f'{m.code} ' if m.code is not None else ''
    return f'{code}{m.reason or t("no response")}'


def bubble(m: Message) -> ChatMessage:
    """A message; one that failed carries the reason and the retry button."""
    failed = m.outgoing and m.status == 'failed'
    actions = (
        [
            Button(
                t('Try again'),
                icon='rotate-ccw',
                variant='ghost',
                size='sm',
                on_click=MessagesState.retry,
                value=m.id,
                key=f'retry-{m.id}',
            ),
            Text(failure(m), size='xs', muted=True, truncate=True, css={'max-width': REASON_WIDTH}),
        ]
        if failed
        else []
    )
    return ChatMessage(
        m.body,
        *actions,
        role='user' if m.outgoing else 'assistant',
        markdown=False,  # a SIP MESSAGE body is plain text: *, # and ` stay as they came
        time=stamp(m),
        cls='failed' if failed else None,
        key=f'message-{m.id}',
    )


def thread(messages: tuple[Message, ...]):
    """The messages, with a day label (Today, Yesterday, 18/12) before the first of each day."""
    today, last = date.today(), None
    for m in messages:
        day = date.fromtimestamp(m.at)
        if day != last:
            last = day
            yield ChatMessage(day_label(m.at, today), role='system', key=f'day-{day.isoformat()}')
        yield bubble(m)


def toolbar(s: Sonare, c: Contact | None, *, link: bool):
    accounts = [(DIRECT, DIRECT_LABEL)] + [
        (v.account.id, v.account.label) for v in s.accounts if v.account.enabled
    ]
    with Row(gap=2, align='center', wrap=True):
        if c is not None and len(c.numbers) > 1:
            options = [(n, f'{c.label(i)} · {n}') for i, n in enumerate(c.numbers)]
            yield Text(t('To'), size='sm', muted=True)
            yield Select(
                s.contacts.chat_number,
                options,
                size='sm',
                on_change=bridge.message_number,
                key='chat-to',
                width='14rem',
            )
        yield Text(t('Send via'), size='sm', muted=True)
        yield Select(MessagesState.account, accounts, size='sm', key='m-account', width='12rem')
        if link:
            yield Spacer()
            yield Button(
                icon='external-link',
                tooltip=t('Open in Messages'),
                variant='ghost',
                size='sm',
                on_click=bridge.show_chat,
                key='open-messages',
            )


def chat(s: Sonare, c: Contact | None, name: str = '', *, link: bool = False):
    """The conversation body: takes the height the panel gives; the send field stays at the end."""
    m = s.messages
    with Element('div', classes='chat-pane'):
        yield from toolbar(s, c, link=link)
        if not m.viewing:
            yield Alert(
                t('No host for the message'),
                t('Choose an account with a domain, or use number@host in the contact.'),
                tone='warning',
                key='chat-no-host',
            )
            return
        empty = t("No messages yet. Messages go via SIP MESSAGE through the contact's account.")
        with Chat(empty=empty, cls='thread', key='thread'):
            yield from thread(m.thread)
            if m.is_typing(m.current):
                yield ChatMessage('', pending=t('typing…'), key='typing')
        usable = m.account == DIRECT or m.account in enabled_accounts()
        yield ChatInput(
            m.composer,
            on_submit=MessagesState.send,
            on_change=MessagesState.compose,
            placeholder=t('Message to {peer}…', peer=name or m.current)
            if usable
            else t('Choose an active account to send'),
            disabled=not usable,
            key='composer',
        )


def unread_of(s: Sonare, c: Contact) -> int:
    """The unread messages from the contact's peers."""
    return sum(
        x.unread
        for x in s.messages.conversations
        if x.unread and store.contact_of_peer(x.peer, (c,)) is not None
    )
