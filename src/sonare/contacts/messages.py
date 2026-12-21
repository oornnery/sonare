"""SIP messages (MESSAGE outside a call): what arrives, what goes out and the delivery state.

The conversation appears inside the contact (Messages tab); `bridge` picks the peer.
"""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING
from uuid import uuid4

from ardor import Field, State, current_page, toast

from sonare.contacts import store
from sonare.contacts.store import Message, number_key
from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.models import DIRECT, CommandFailed, MessageReceived, RequestResult

if TYPE_CHECKING:
    from sonare.contacts.store import Conversation
    from sonare.telephony.models import Event

MAX_MESSAGE = 1000  # characters per SIP MESSAGE: fits in a UDP datagram with room to spare
MAX_RECEIVED = 10_000
READING_PAGES = ('contacts', 'messages')  # where the open conversation is in view
TOAST_WINDOW = 10.0  # seconds
TOASTS_PER_WINDOW = 3  # after that, a single notice for the burst
_CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')


def enabled_accounts() -> set[str]:
    return {a.id for a in rt().store.accounts() if a.enabled}


class MessagesState(State):
    conversations: tuple[Conversation, ...] = ()
    current: str = ''  # the open peer (normalized URI)
    thread: tuple[Message, ...] = ()
    composer: Field = Field()
    search: Field = Field()  # the search in the conversation list
    only_unread: bool = False
    account: str = DIRECT  # the sending account
    viewing: bool = False  # the `current` conversation is on screen
    burst_at: float = 0.0  # when the notice window started
    burst: int = 0  # messages received in this window

    def boot(self) -> None:
        """Runs once, when the app opens (inside a handler)."""
        db = rt().store.db
        store.create(db)
        store.fail_pending(db, t('No response before Sonare closed'))
        self.conversations = store.conversations(db)

    def on_event(self, event: Event) -> None:
        """Receives each engine event (inside a handler)."""
        match event:
            case MessageReceived():
                self._received(event)
            case RequestResult(method='MESSAGE'):
                self._settled(event)
            case CommandFailed(action='send message'):
                # shortcut: CommandFailed carries no key; the failure is immediate: it is the last
                # one sent
                peer = store.fail_latest(rt().store.db, event.error)
                if peer:
                    self._refresh(peer)
            case _:
                return  # calls, registration, presence: from other parts

    def _refresh(self, peer: str) -> None:
        db = rt().store.db
        self.conversations = store.conversations(db)
        if peer == self.current:
            self.thread = store.thread(db, peer)

    def _received(self, event: MessageReceived) -> None:
        peer = number_key(event.sender)[: store.MAX_PEER]
        body = _CONTROL.sub('', event.body)[:MAX_RECEIVED]
        reading = self.viewing and self.current == peer and current_page() in READING_PAGES
        message = Message(0, peer, event.account_id, False, body, event.at, 'received')
        db = rt().store.db
        store.add_message(db, message, unread=not reading)
        self._refresh(peer)
        if not reading:
            self._notify(peer, body)

    def _notify(self, peer: str, body: str) -> None:
        """One notice per message; in a burst (a host flooding the SIP port), a single notice."""
        now = time.monotonic()
        if now - self.burst_at > TOAST_WINDOW:
            self.burst_at, self.burst = now, 0
        self.burst += 1
        if self.burst <= TOASTS_PER_WINDOW:
            sender = store.name_of(peer, store.contacts(rt().store.db)) or peer
            toast(t('Message from {sender}', sender=sender), description=body[:80], tone='info')
        elif self.burst == TOASTS_PER_WINDOW + 1:
            toast(
                t('Many messages arriving'),
                description=t('Alerts stop for a few seconds; messages stay in contacts.'),
                tone='warning',
            )

    def _settled(self, event: RequestResult) -> None:
        delivered = event.code is not None and 200 <= event.code < 300
        reason = event.reason or (t('No response') if event.code is None else '')
        status = 'delivered' if delivered else 'failed'
        peer = store.settle(rt().store.db, event.key, status, event.code, reason)
        if not peer:
            return  # the key is from another part (an OPTIONS from tools)
        self._refresh(peer)
        if not delivered:
            toast(t('Message not delivered'), description=reason, tone='destructive')

    def show(self, peer: str, account: str) -> None:
        """Opens the conversation with `peer` on screen, sending via `account` (or the
        conversation one)."""
        db = rt().store.db
        store.mark_read(db, peer)
        if peer != self.current:
            self.composer = Field()
        self.current, self.viewing = peer, True
        self.thread = store.thread(db, peer)
        self.conversations = store.conversations(db)
        last = self.thread[-1].account_id if self.thread else ''
        accounts = {DIRECT, *enabled_accounts()}
        self.account = account if account in accounts else last if last in accounts else DIRECT

    def hide(self) -> None:
        self.viewing = False

    def send(self, text: str) -> None:
        if self._send(text.strip(), self.account):
            self.composer = Field()

    def retry(self, message_id: int) -> None:
        """Sends again the message that failed, via the same account; the failure leaves the
        history."""
        failed = next((m for m in self.thread if m.id == message_id and m.status == 'failed'), None)
        if failed is not None and self._send(failed.body, failed.account_id):
            store.delete_message(rt().store.db, message_id)
            self._refresh(self.current)

    def _send(self, text: str, account: str) -> bool:
        if not self.current or not text:
            return False
        if account != DIRECT and account not in enabled_accounts():
            toast(t('Choose an active account to send'), tone='warning')
            return False
        if len(text) > MAX_MESSAGE:
            toast(
                t('Message too long (maximum {max} characters)', max=MAX_MESSAGE),
                tone='warning',
            )
            return False
        key = f'msg-{uuid4().hex}'
        message = Message(0, self.current, account, True, text, time.time(), 'sending', key=key)
        store.add_message(rt().store.db, message)
        rt().engine.send_message(account, self.current, text, key)
        self._refresh(self.current)
        return True

    def delete(self, peer: str) -> None:
        db = rt().store.db
        store.delete_conversation(db, peer)
        self.conversations = store.conversations(db)
        if self.current == peer:
            self.thread = ()
