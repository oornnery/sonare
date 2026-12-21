"""Handlers that touch the open contact and the conversation at the same time.

They take the root state (Ardor runs at the root a handler that is not a method of a sub-state),
because the
conversation (`s.messages`) follows the chosen contact and tab (`s.contacts`). Other screens use
`chat_with` to open the conversation with a number.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Field, confirm, navigate, toast

from sonare.contacts import store
from sonare.contacts.state import domain_of, sending_account
from sonare.contacts.store import number_key, peer_key
from sonare.i18n import t

if TYPE_CHECKING:
    from sonare.state import Sonare


def chat_peer(s: Sonare) -> tuple[str, str]:
    """(peer, account) of the conversation the contacts screen shows; ('', account) without a
    host."""
    c = s.contacts
    if c.stranger:
        talk = next((x for x in s.messages.conversations if x.peer == c.stranger), None)
        return c.stranger, talk.account_id if talk else s.messages.account
    contact = c.contact(c.selected)
    account = sending_account(contact)
    peer = peer_key(c.chat_number, domain_of(account)) if contact else ''
    return (peer if '@' in peer else ''), account


def sync(s: Sonare) -> None:
    """Makes the `s.messages` conversation match what the screen shows."""
    peer, account = chat_peer(s)
    showing = s.contacts.tab == 'chat' and (s.contacts.selected or s.contacts.stranger)
    if showing and peer:
        s.messages.show(peer, account)
    else:
        s.messages.hide()


def open_contact(s: Sonare, contact_id: int) -> None:
    s.contacts.choose(contact_id)
    sync(s)


def open_stranger(s: Sonare, peer: str) -> None:
    s.contacts.choose_stranger(peer)
    sync(s)


def close(s: Sonare) -> None:
    s.contacts.back()
    sync(s)


def set_tab(s: Sonare, tab: str) -> None:
    s.contacts.tab = tab
    sync(s)


def message_number(s: Sonare, number: str) -> None:
    """A number's Message button: opens the Messages tab with it."""
    s.contacts.chat_number, s.contacts.tab = number, 'chat'
    sync(s)


def open_chat(s: Sonare, number: str) -> None:
    """Opens the conversation with `number`: on the contact that owns the number, or outside the
    address book."""
    owner = store.contact_of_peer(number_key(number), s.contacts.items)
    if owner is not None:
        key = number_key(number)
        s.contacts.choose(owner.id)
        message_number(
            s, next((n for n in owner.numbers if number_key(n) == key), owner.numbers[0])
        )
        return
    peer = peer_key(number, domain_of(sending_account(None)))
    if '@' not in peer:
        toast(
            t('No account to send from; the destination needs a host: 1002@10.0.0.5'),
            tone='warning',
        )
        return
    open_stranger(s, peer)


def chat_with(s: Sonare, number: str) -> None:
    """Opens the conversation with `number` on the Contacts page."""
    navigate('contacts')
    open_chat(s, number)


def show_chat(s: Sonare, _: object = None) -> None:
    """The open conversation, seen on the Messages page."""
    navigate('messages')


def show_contact(s: Sonare, contact_id: int) -> None:
    """The contact that owns the conversation, on the Contacts page (Details tab)."""
    s.contacts.tab = 'info'
    navigate('contacts')
    open_contact(s, contact_id)


def show_calls(s: Sonare, contact_id: int) -> None:
    """The History filtered by the contact's main number."""
    contact = s.contacts.contact(contact_id)
    if contact is not None:
        s.desk.history_search = Field(number_key(contact.numbers[0]).split('@', 1)[0])
        navigate('history')


def ask_delete_chat(s: Sonare, peer: str) -> None:
    name = store.name_of(peer, s.contacts.items) or peer
    confirm(
        t('The messages in this conversation leave this computer.'),
        drop_chat,
        value=peer,
        title=t('Delete the conversation with {peer}?', peer=name),
        yes=t('Delete'),
        no=t('Cancel'),
        destructive=True,
    )


def drop_chat(s: Sonare, peer: str) -> None:
    s.messages.delete(peer)
    if s.messages.current == peer:
        close(s)


def save_stranger(s: Sonare, peer: str) -> None:
    """The Save contact button of a conversation outside the address book, from any page."""
    navigate('contacts')
    s.contacts.new_with(peer)
