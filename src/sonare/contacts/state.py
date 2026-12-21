"""Contacts: the address book, the open contact, presence and BLF, voicemail, import and export.

SIP messages live in `messages.MessagesState` (re-exported here).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import Field, State, confirm, copy, open_file, save_file, toast

from sonare import actions
from sonare.contacts import csvfile, formats, store, vcard
from sonare.contacts.form import ContactForm, contact_of, form_for
from sonare.contacts.messages import MessagesState
from sonare.contacts.store import Contact, number_key, peer_key
from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.models import EngineStarted, MwiChanged, PresenceChanged

if TYPE_CHECKING:
    from sonare.telephony.models import Account, Event

__all__ = ['ContactForm', 'ContactsState', 'Mailbox', 'MessagesState', 'Presence']

PRESENCE = ('available', 'busy', 'offline', 'unknown')
FILE_TYPES = (t('Contacts (*.csv;*.vcf;*.vcard)'),)


@dataclass(frozen=True)
class Presence:
    contact_id: int
    account_id: str
    key: str  # the contact's first number, normalized as the engine returns the URI
    status: str = 'unknown'
    note: str = ''
    blf: bool = False  # SUBSCRIBE dialog (line state) instead of presence


@dataclass(frozen=True)
class Mailbox:
    account_id: str
    label: str
    waiting: bool
    summary: str


def enabled() -> dict[str, Account]:
    return {a.id: a for a in rt().store.accounts() if a.enabled}


def sending_account(c: Contact | None) -> str:
    """The contact's preferred account, if active; otherwise the one chosen on the phone."""
    return c.account if c is not None and c.account in enabled() else actions.outgoing_account()


def domain_of(account_id: str) -> str:
    account = enabled().get(account_id)
    return '' if account is None else (account.domain or account.server)


def _pick(paths: str | tuple[str, ...] | list[str]) -> str:
    """The file dialog returns a path or a tuple of them, depending on the system."""
    return paths if isinstance(paths, str) else paths[0]


def as_text(c: Contact) -> str:
    numbers = [f'{c.label(i)}: {n}' for i, n in enumerate(c.numbers)]
    return '\n'.join(x for x in (c.name, *numbers, c.company, c.email, c.notes) if x)


class ContactsState(State):
    items: tuple[Contact, ...] = ()
    search: Field = Field()
    only_favorites: bool = False
    form: ContactForm = ContactForm()
    presence: tuple[Presence, ...] = ()
    mailboxes: tuple[Mailbox, ...] = ()
    engine_up: bool = False
    selected: int = 0  # the open contact (0: none)
    stranger: str = ''  # or the open conversation with someone not in the address book
    tab: str = 'info'  # info, chat, calls
    chat_number: str = ''  # the contact number the conversation is open with

    def boot(self) -> None:
        """Runs once, when the app opens (inside a handler)."""
        db = rt().store.db
        store.create(db)
        self.items = store.contacts(db)
        accounts = enabled()
        self.presence = tuple(p for c in self.items if (p := self._target(c, accounts)))

    def on_event(self, event: Event) -> None:
        """Receives each engine event (inside a handler)."""
        match event:
            case EngineStarted():
                self.engine_up = True
                for p in self.presence:
                    rt().engine.subscribe(p.account_id, p.key, blf=p.blf)
            case PresenceChanged():
                key = number_key(event.uri)
                status = event.status if event.status in PRESENCE else 'unknown'
                self.presence = tuple(
                    replace(p, status=status, note=event.note[:120])
                    if p.key == key and p.account_id == event.account_id
                    else p
                    for p in self.presence
                )
            case MwiChanged():
                account = enabled().get(event.account_id)
                box = Mailbox(
                    event.account_id, account.label if account else event.account_id,
                    event.waiting, event.summary,
                )  # fmt: skip
                others = tuple(m for m in self.mailboxes if m.account_id != event.account_id)
                self.mailboxes = (*others, box)
            case _:
                return  # calls, registration, messages: from other parts

    def contact(self, contact_id: int) -> Contact | None:
        return next((c for c in self.items if c.id == contact_id), None)

    # ------------------------------------------------------------ presence and BLF

    def _target(self, c: Contact, accounts: dict[str, Account]) -> Presence | None:
        """What to subscribe to in order to follow the contact (nothing, with no host to send
        to)."""
        if not (c.watch or c.blf):
            return None
        account_id = c.account if c.account in accounts else actions.outgoing_account()
        account = accounts.get(account_id)
        key = peer_key(c.numbers[0], (account.domain or account.server) if account else '')
        return Presence(c.id, account_id, key, blf=c.blf) if '@' in key else None

    def _rewatch(self, contact_id: int, c: Contact | None, *, again: bool = False) -> None:
        old = next((p for p in self.presence if p.contact_id == contact_id), None)
        new = self._target(c, enabled()) if c is not None else None
        same = (
            old is not None
            and new is not None
            and (old.account_id, old.key, old.blf) == (new.account_id, new.key, new.blf)
        )
        if same and not again:
            return
        engine = rt().engine
        if old and self.engine_up:
            engine.unsubscribe(old.account_id, old.key)
        if new and self.engine_up:
            engine.subscribe(new.account_id, new.key, blf=new.blf)
        kept = tuple(p for p in self.presence if p.contact_id != contact_id)
        self.presence = (*kept, new) if new else kept

    def resubscribe(self, contact_id: int) -> None:
        if not self.engine_up:
            toast(t('The SIP engine is not running yet'), tone='warning')
            return
        self._rewatch(contact_id, self.contact(contact_id), again=True)
        toast(t('Subscription requested again'))

    # ------------------------------------------------------------ the open contact

    def choose(self, contact_id: int) -> None:
        c = self.contact(contact_id)
        if c is None:
            return
        if contact_id != self.selected or self.chat_number not in c.numbers:
            self.chat_number = c.numbers[0]
        self.selected, self.stranger = contact_id, ''

    def choose_stranger(self, peer: str) -> None:
        self.selected, self.stranger, self.tab = 0, peer, 'chat'

    def back(self) -> None:
        self.selected, self.stranger, self.tab = 0, '', 'info'

    def call(self, number: str) -> None:
        owner = store.owner_of((number,), self.items)
        try:
            actions.dial(number, (owner.account if owner else '') or None)
        except ValueError as exc:
            toast(str(exc), tone='warning')

    def copy_number(self, number: str) -> None:
        copy(number)
        toast(t('Number copied'))

    def copy_contact(self, contact_id: int) -> None:
        c = self.contact(contact_id)
        if c is not None:
            copy(as_text(c))
            toast(t('Contact copied as text'))

    # ------------------------------------------------------------ editing

    def new(self) -> None:
        self.form = form_for(None)

    def new_with(self, number: str) -> None:
        """New contact already with the number (from a conversation outside the address book)."""
        self.form = form_for(None, number)

    def edit(self, contact_id: int) -> None:
        c = self.contact(contact_id)
        if c is not None:
            self.form = form_for(c)

    def cancel(self) -> None:
        self.form = ContactForm()

    def save(self) -> None:
        f = self.form
        try:
            contact = contact_of(f)
        except ValueError as exc:
            f.error = str(exc)
            return
        other = store.owner_of(contact.numbers, self.items, skip=contact.id)
        if other is not None:
            f.error = t('Number already registered to {name}', name=other.name)
            return
        db = rt().store.db
        contact = replace(contact, id=store.save_contact(db, contact))
        self.items = store.contacts(db)
        self.form = ContactForm()
        self._rewatch(contact.id, contact)
        if not f.id:
            self.tab = 'info'
        self.choose(contact.id)
        toast(t('Contact saved') if f.id else t('Contact created'), tone='success')

    def duplicate(self, contact_id: int) -> None:
        """A copy to edit; the form opens without the numbers (each number has only one owner)."""
        c = self.contact(contact_id)
        if c is not None:
            form = form_for(
                replace(c, id=0, name=t('{name} (copy)', name=c.name), blf=False, watch=False)
            )
            self.form = replace(form, rows=tuple(replace(r, number='') for r in form.rows))

    def toggle_favorite(self, contact_id: int) -> None:
        c = self.contact(contact_id)
        if c is None:
            return
        db = rt().store.db
        store.save_contact(db, replace(c, favorite=not c.favorite))
        self.items = store.contacts(db)

    def ask_delete(self, contact_id: int) -> None:
        c = self.contact(contact_id)
        if c is None:
            return
        confirm(
            t('{name} leaves the list. The messages exchanged stay saved.', name=c.name),
            ContactsState.delete,
            value=contact_id,
            title=t('Delete contact?'),
            yes=t('Delete'),
            no=t('Cancel'),
            destructive=True,
        )

    def delete(self, contact_id: int) -> None:
        self._rewatch(contact_id, None)
        db = rt().store.db
        store.delete_contact(db, contact_id)
        self.items = store.contacts(db)
        if self.selected == contact_id:
            self.back()
        toast(t('Contact deleted'))

    # ------------------------------------------------------------ files

    def ask_import(self) -> None:
        open_file(ContactsState.imported, types=FILE_TYPES)

    def imported(self, paths: tuple[str, ...]) -> None:
        path = _pick(paths)
        try:
            text = formats.read_text(path)
            is_vcard = path.lower().endswith(('.vcf', '.vcard'))
            is_vcard = is_vcard or text.lstrip().upper().startswith('BEGIN:VCARD')
            found, invalid = (vcard.parse if is_vcard else csvfile.parse)(text)
        except (OSError, ValueError) as exc:
            toast(t('Could not import'), description=str(exc), tone='destructive')
            return
        taken = {number_key(n) for c in self.items for n in c.numbers}
        fresh: list[Contact] = []
        for c in found:
            keys = {number_key(n) for n in c.numbers}
            if not keys & taken:
                fresh.append(c)
                taken |= keys
        db = rt().store.db
        store.add_contacts(db, fresh)
        self.items = store.contacts(db)
        duplicates = len(found) - len(fresh)
        toast(
            t('{n} contacts imported', n=len(fresh)),
            description=t(
                '{ignored} ignored: {duplicates} duplicates, {invalid} invalid',
                ignored=invalid + duplicates,
                duplicates=duplicates,
                invalid=invalid,
            ),
            tone='success' if fresh else 'warning',
        )

    def ask_export(self) -> None:
        if not self.items:
            toast(t('No contacts to export'))
            return
        save_file(ContactsState.exported, name='contatos.vcf', types=('vCard (*.vcf)',))

    def exported(self, path: str | tuple[str, ...]) -> None:
        try:
            Path(_pick(path)).write_text(vcard.dump(self.items), 'utf-8', newline='')
        except OSError as exc:
            toast(t('Could not export'), description=str(exc), tone='destructive')
            return
        toast(t('{n} contacts exported', n=len(self.items)), tone='success')
