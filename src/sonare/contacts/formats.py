"""Contact validation and what the exchange formats have in common.

An imported file is never trusted: size, encoding and each field go through here. The
formats live alongside: `csvfile` (Sonare, Google, Outlook) and `vcard` (2.1, 3.0 and 4.0).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from sonare.contacts.store import Contact, number_key
from sonare.i18n import t
from sonare.telephony import dialplan

if TYPE_CHECKING:
    from collections.abc import Iterable

MAX_BYTES = 2 * 1024 * 1024
MAX_CONTACTS = 5000
MAX_NUMBERS = 10
MAX_NUMBER = 128
MAX_LABEL = 40
MAX_TAGS = 20
MAX_TAG = 40
MAX_NAME = 200
MAX_EMAIL = 254
MAX_NOTES = 2000
_CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')
_EMAIL = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
TRUE = frozenset({'1', 'sim', 's', 'true', 'yes', 'x', 'verdadeiro'})
# the label of a number in Portuguese, coming from a vCard TYPE or a CSV header
LABELS = {
    'cell': 'celular', 'mobile': 'celular', 'celular': 'celular', 'work': 'trabalho',
    'business': 'trabalho', 'comercial': 'trabalho', 'trabalho': 'trabalho', 'home': 'casa',
    'residencial': 'casa', 'casa': 'casa', 'main': 'principal', 'primary': 'principal',
    'principal': 'principal', 'other': 'outro', 'outro': 'outro', 'pager': 'pager', 'car': 'carro',
    'ramal': 'ramal', 'extension': 'ramal', 'sip': 'SIP', 'iphone': 'celular',
}  # fmt: skip

type Record = dict[str, list[str]]  # role -> values; numbers go in `numbers`, as pairs
type Numbers = list[tuple[str, str]]  # (label, number)


def label_of(raw: str) -> str:
    """`Mobile`, `CELL` or `* Work` become `celular` and `trabalho`; an unknown one stays as it
    came."""
    text = raw.strip().lstrip('*').strip()
    return LABELS.get(text.lower(), text)


# ---------------------------------------------------------------- validation


def _text(value: str, limit: int, label: str, *, multiline: bool = False) -> str:
    text = _CONTROL.sub('', value).strip()
    if not multiline:
        text = ' '.join(text.split())
    if len(text) > limit:
        raise ValueError(t('{label} exceeds {limit} characters', label=label, limit=limit))
    return text


def _numbers(raw: Iterable[tuple[str, str]]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    numbers: list[str] = []
    labels: list[str] = []
    for label, item in raw:
        item = item.strip()
        if not item:
            continue
        if len(item) > MAX_NUMBER:
            raise ValueError(t('Number too long: {number}…', number=item[:24]))
        try:
            target = dialplan.normalize(item)
        except ValueError:
            raise ValueError(t('Invalid number: {number}', number=item[:40])) from None
        if number_key(target) not in {number_key(n) for n in numbers}:
            numbers.append(target)
            labels.append(_text(label, MAX_LABEL, t('A label')))
    if not numbers:
        raise ValueError(t('Enter at least one number or SIP URI'))
    if len(numbers) > MAX_NUMBERS:
        raise ValueError(t('At most {n} numbers per contact', n=MAX_NUMBERS))
    return tuple(numbers), tuple(labels)


def _tags(raw: Iterable[str]) -> tuple[str, ...]:
    tags: list[str] = []
    for item in raw:
        tag = _text(item, MAX_TAG, t('A tag'))
        if tag and tag.lower() not in {x.lower() for x in tags}:
            tags.append(tag)
    if len(tags) > MAX_TAGS:
        raise ValueError(t('At most {n} tags per contact', n=MAX_TAGS))
    return tuple(tags)


def clean(
    name: str, numbers: Iterable[tuple[str, str]], *, company: str = '', email: str = '',
    notes: str = '', tags: Iterable[str] = (), favorite: bool = False, account: str = '',
    watch: bool = False, blf: bool = False, contact_id: int = 0,
) -> Contact:  # fmt: skip
    """The validated contact; `numbers` are (label, number) pairs. `ValueError` carries the
    message."""
    found, labels = _numbers(numbers)
    mail = _text(email, MAX_EMAIL, t('The email'))
    if mail and not _EMAIL.fullmatch(mail):
        raise ValueError(t('Invalid email: {mail}', mail=mail[:40]))
    return Contact(
        id=contact_id,
        name=_text(name, MAX_NAME, t('The name')) or found[0],
        numbers=found,
        company=_text(company, MAX_NAME, t('The company')),
        email=mail,
        notes=_text(notes, MAX_NOTES, t('The notes'), multiline=True),
        tags=_tags(tags),
        favorite=favorite,
        account=account,
        watch=watch and not blf,  # one subscription type per contact
        labels=labels,
        blf=blf,
    )


def read_text(path: str | Path) -> str:
    """The text of an imported file: up to `MAX_BYTES`, no null bytes, UTF-8 or Windows-1252."""
    with Path(path).open('rb') as file:
        data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(t('File too large (maximum {mb} MB)', mb=MAX_BYTES // 1024 // 1024))
    if b'\x00' in data:
        raise ValueError(t('Not a text file'))
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        pass
    try:
        return data.decode('cp1252')
    except UnicodeDecodeError:
        raise ValueError(t('Unrecognized encoding: save the file as UTF-8')) from None


def full_name(r: Record) -> str:
    """The record name, or the parts (name, middle, surname) when the file splits them."""
    name = ' '.join(r.get('name', [])[:1]).strip()
    parts = (r.get(part, [''])[0] for part in ('given', 'middle', 'family'))
    return name or ' '.join(p.strip() for p in parts if p.strip())


def collect(records: Iterable[tuple[Record, Numbers]]) -> tuple[list[Contact], int]:
    """Validates each raw record: (the usable ones, how many were ignored)."""
    good: list[Contact] = []
    bad = 0
    for i, (r, numbers) in enumerate(records):
        if i >= MAX_CONTACTS:
            raise ValueError(t('More than {n} contacts in one file', n=MAX_CONTACTS))
        try:
            good.append(
                clean(
                    full_name(r),
                    numbers,
                    company=' '.join(r.get('company', [])[:1]),
                    email=' '.join(r.get('email', [])[:1]),
                    notes='\n'.join(r.get('notes', [])),
                    tags=r.get('tags', []),
                    favorite=any(v.strip().lower() in TRUE for v in r.get('favorite', [])),
                )
            )
        except ValueError:
            bad += 1
    return good, bad
