"""Import contacts from CSV: Sonare's (pt-BR or English), Google Contacts' and Outlook's.

Each header column gets a role. Phones keep the label: the Outlook `Mobile Phone` column
becomes a "celular" number; Google's `Phone 1 - Label` / `Phone 1 - Value` pair, likewise.
"""

from __future__ import annotations

import csv
import io
import re
from typing import TYPE_CHECKING

from sonare.contacts.formats import LABELS, Numbers, Record, collect, label_of
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sonare.contacts.store import Contact

_MANY = re.compile(r'\s*(?:\|\||\||:::)\s*')  # several values in a cell: "a | b" or "a ::: b"
_GOOGLE_PHONE = re.compile(r'phone (\d+) - (type|label|value)')
_OTHER_PART = re.compile(r' - (?!value$|name$)|fax')  # `Address 1 - Street`, `Phone 1 - Type`...
_EMAIL_N = re.compile(r'e-mail \d+ - value')
_ROLES = {
    'name': ('nome completo', 'nome', 'name', 'full name', 'fn'),
    'given': ('given name', 'first name', 'primeiro nome'),
    'middle': ('additional name', 'middle name', 'nome do meio'),
    'family': ('family name', 'last name', 'sobrenome'),
    'company': ('organization 1 - name', 'organization name', 'empresa', 'company', 'organização',
                'organization', 'org'),
    'email': ('e-mail address', 'endereço de email', 'endereço de e-mail',
              'e-mail', 'email'),
    'notes': ('notas', 'notes', 'anotações', 'observações', 'obs'),
    'tags': ('group membership', 'labels', 'tags', 'etiquetas', 'grupos', 'categorias',
             'categories'),
    'favorite': ('favorito', 'favorite'),
}  # fmt: skip
# phone columns: the generic name gives no label; the rest becomes the number label
_GENERIC_PHONES = ('número', 'numero', 'telefone', 'phone', 'uri', 'sip', 'número sip')
_PHONE_WORDS = ('phone', 'telefone', 'celular', 'mobile', 'ramal', 'número', 'numero', 'sip')


def _phone_label(title: str) -> str:
    """`Business Phone 2` -> trabalho; `Telefone celular` -> celular; `Telefone` -> ''."""
    if title in _GENERIC_PHONES:
        return ''
    words = re.sub(r'\b(phone|telefone|\d+)\b', ' ', title).split()
    for word in words:
        if word in LABELS:
            return LABELS[word]
    return label_of(' '.join(words)) if words else ''


def _role(title: str) -> tuple[str, str] | None:
    """The role of the column and, for phones, the label; None to ignore the column."""
    if _OTHER_PART.search(title):
        return None
    if _EMAIL_N.fullmatch(title):
        return 'email', ''
    for role, aliases in _ROLES.items():
        if title in aliases:
            return role, ''
    if any(word in title for word in _PHONE_WORDS):
        return 'number', _phone_label(title)
    return None


def _columns(header: list[str]) -> tuple[dict[int, tuple[str, str]], dict[str, dict[str, int]]]:
    """(role and label of each column, Google's pairs per number: {'1': {'value': 7, ...}})."""
    roles: dict[int, tuple[str, str]] = {}
    google: dict[str, dict[str, int]] = {}
    for index, raw in enumerate(header):
        title = ' '.join(raw.strip().lower().split())
        pair = _GOOGLE_PHONE.fullmatch(title)
        if pair:
            google.setdefault(pair[1], {})[pair[2]] = index
        elif (role := _role(title)) is not None:
            roles[index] = role
    return roles, google


def _tags(cell: str) -> list[str]:
    parts = re.split(r'\s*(?::::|[,;])\s*', cell)
    return [p.lstrip('* ').strip() for p in parts if p.strip() and p.strip() != '* myContacts']


def _record(row: list[str], roles: dict[int, tuple[str, str]], google) -> tuple[Record, Numbers]:
    def cell(index: int | None) -> str:
        return row[index] if index is not None and index < len(row) else ''

    record: Record = {}
    numbers: Numbers = []
    for index, (role, label) in roles.items():
        value = cell(index)
        if role == 'number':
            numbers.extend((label, part) for part in _MANY.split(value) if part.strip())
        elif role == 'tags':
            record.setdefault('tags', []).extend(_tags(value))
        elif value.strip():
            record.setdefault(role, []).append(value)
    for pair in google.values():
        label = label_of(cell(pair.get('label', pair.get('type'))))
        numbers.extend((label, part) for part in _MANY.split(cell(pair.get('value'))) if part)
    return record, numbers


def _rows(text: str) -> Iterator[list[str]]:
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=',;\t')
    except csv.Error:
        dialect = csv.excel
    return csv.reader(io.StringIO(text), dialect)


def parse(text: str) -> tuple[list[Contact], int]:
    """Contacts from a CSV with a header (comma, semicolon or tab): (valid, ignored)."""
    rows = _rows(text)
    try:
        header = next(rows, None)
        if header is None:
            raise ValueError(t('Empty file'))
        roles, google = _columns(header)
        if not google and all(role != 'number' for role, _ in roles.values()):
            raise ValueError(t('The header has no number column (number, phone, uri...)'))
        records = (_record(r, roles, google) for r in rows if any(c.strip() for c in r))
        return collect(records)
    except csv.Error as exc:
        raise ValueError(t('Malformed CSV: {exc}', exc=exc)) from None
