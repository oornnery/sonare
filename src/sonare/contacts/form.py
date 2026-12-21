"""The contact form: name, labeled numbers, account, what to monitor and the notes."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from ardor import Field, State

from sonare.contacts import formats

if TYPE_CHECKING:
    from sonare.contacts.store import Contact

MONITOR = (
    '',
    'presence',
    'blf',
)  # nothing, presence (SUBSCRIBE presence) or BLF (SUBSCRIBE dialog)


@dataclass(frozen=True)
class NumberRow:
    label: str = ''
    number: str = ''


class ContactForm(State):
    open: bool = False
    id: int = 0  # 0: new contact
    name: Field = Field()
    rows: tuple[NumberRow, ...] = (NumberRow('ramal'),)
    company: Field = Field()
    email: Field = Field()
    notes: Field = Field()
    tags: Field = Field()  # comma-separated
    favorite: bool = False
    account: str = ''
    monitor: str = ''
    error: str = ''

    def set_label(self, index: int, text: str) -> None:
        if 0 <= index < len(self.rows):
            self.rows = tuple(
                replace(r, label=text) if i == index else r for i, r in enumerate(self.rows)
            )

    def set_number(self, index: int, text: str) -> None:
        if 0 <= index < len(self.rows):
            self.rows = tuple(
                replace(r, number=text) if i == index else r for i, r in enumerate(self.rows)
            )

    def add_row(self) -> None:
        if len(self.rows) < formats.MAX_NUMBERS:
            self.rows = (*self.rows, NumberRow())

    def drop_row(self, index: int) -> None:
        self.rows = tuple(r for i, r in enumerate(self.rows) if i != index) or (NumberRow(),)


def form_for(c: Contact | None, number: str = '') -> ContactForm:
    """The open form: empty (with `number` in the first field) or with contact `c`."""
    if c is None:
        return ContactForm(open=True, rows=(NumberRow('ramal', number),))
    rows = tuple(
        NumberRow(c.labels[i] if i < len(c.labels) else '', n) for i, n in enumerate(c.numbers)
    )
    monitor = 'blf' if c.blf else 'presence' if c.watch else ''
    return ContactForm(
        open=True, id=c.id, name=Field(c.name), rows=rows, company=Field(c.company),
        email=Field(c.email), notes=Field(c.notes), tags=Field(', '.join(c.tags)),
        favorite=c.favorite, account=c.account, monitor=monitor,
    )  # fmt: skip


def contact_of(f: ContactForm) -> Contact:
    """The form contact, validated. `ValueError` carries the message."""
    return formats.clean(
        f.name.value, [(r.label, r.number) for r in f.rows], company=f.company.value,
        email=f.email.value, notes=f.notes.value, tags=f.tags.value.split(','),
        favorite=f.favorite, account=f.account, watch=f.monitor == 'presence',
        blf=f.monitor == 'blf', contact_id=f.id,
    )  # fmt: skip
