"""vCard: import 2.1, 3.0 and 4.0; export 3.0.

The versions differ in what matters here: 2.1 writes loose types (`TEL;CELL:`) and may encode the
value as quoted-printable; 3.0 uses `TYPE=cell`; 4.0 puts the phone as a URI
(`TEL;VALUE=uri:tel:+55...`).
The free label (`item1.X-ABLabel:ramal`, as Apple and Google export it) is also read.
"""

from __future__ import annotations

import quopri
import re
from typing import TYPE_CHECKING

from sonare.contacts.formats import LABELS, Numbers, Record, collect, label_of
from sonare.i18n import t
from sonare.telephony import dialplan

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from sonare.contacts.store import Contact

VCARD_LINE = 75  # octets per line before folding (RFC 2426)
_IGNORED_TYPES = frozenset({'voice', 'pref', 'internet', 'x400', 'msg', 'text', 'uri'})
_ROLES = {
    'FN': 'name', 'N': 'n', 'ORG': 'company', 'EMAIL': 'email', 'NOTE': 'notes',
    'CATEGORIES': 'tags', 'X-SONARE-FAVORITE': 'favorite',
}  # fmt: skip
_NUMBERS = ('TEL', 'IMPP', 'X-SIP')
_EXPORT_TYPES = {v: k.upper() for k, v in LABELS.items() if k in ('cell', 'work', 'home', 'pager')}


def _unescape(value: str) -> str:
    return re.sub(r'\\(.)', lambda m: '\n' if m[1] in 'nN' else m[1], value)


def _split(value: str, sep: str) -> list[str]:
    return [_unescape(p) for p in re.split(rf'(?<!\\){sep}', value)]


def _params(raw: str) -> tuple[dict[str, str], list[str]]:
    """(`ENCODING`, `CHARSET`..., the types): `TYPE=cell,voice`, `TYPE="work"` or `CELL` (2.1)."""
    params: dict[str, str] = {}
    types: list[str] = []
    for part in raw.split(';'):
        key, sep, value = part.partition('=')
        key, value = key.strip().upper(), value.strip().strip('"')
        if not key:
            continue
        if not sep:
            types.append(key.lower())
        elif key == 'TYPE':
            types.extend(t.strip().lower() for t in value.split(','))
        else:
            params[key] = value
    return params, types


def _decode(value: str, params: dict[str, str]) -> str:
    if params.get('ENCODING', '').upper() not in ('QUOTED-PRINTABLE', 'Q'):
        return value
    charset = params.get('CHARSET', 'utf-8')
    try:
        return quopri.decodestring(value.encode('latin-1', 'replace')).decode(charset, 'replace')
    except LookupError:  # a CHARSET Python does not know
        return quopri.decodestring(value.encode('latin-1', 'replace')).decode('utf-8', 'replace')


def _unfold(text: str) -> list[str]:
    """Joins the folded lines (leading space) and the quoted-printable ones (`=` at the end)."""
    lines: list[str] = []
    for line in text.splitlines():
        if lines and lines[-1].endswith('=') and 'QUOTED-PRINTABLE' in lines[-1].upper():
            lines[-1] = lines[-1][:-1] + line
        elif lines and line[:1] in (' ', '\t'):
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def _number(name: str, value: str, types: list[str]) -> tuple[str, str]:
    """(label, number) of a TEL, IMPP or X-SIP."""
    if name != 'TEL':
        return 'SIP', value
    number = value.removeprefix('tel:').split(';', 1)[0]  # 4.0: tel:+55...;ext=12
    kinds = [t for t in types if t not in _IGNORED_TYPES]
    return (label_of(kinds[0]) if kinds else ''), number


def _value(name: str, value: str) -> list[str]:
    if name == 'N':  # surname;name;middle;prefix;suffix
        parts = _split(value, ';')
        return [' '.join(p for p in [*parts[1:2], *parts[2:3], *parts[:1]] if p.strip())]
    if name == 'ORG':
        return _split(value, ';')[:1]
    if name == 'CATEGORIES':
        return _split(value, ',')
    return [_unescape(value)]


class _Card:
    def __init__(self) -> None:
        self.record: Record = {}
        self.numbers: Numbers = []
        self.groups: dict[str, int] = {}  # `item1` -> number index, for the X-ABLabel

    def add(self, group: str, name: str, params: dict[str, str], types: list[str], value: str):
        value = _decode(value, params)
        if name in _NUMBERS:
            self.groups[group] = len(self.numbers)
            self.numbers.append(_number(name, _unescape(value), types))
        elif name == 'X-ABLABEL' and group in self.groups:
            index = self.groups[group]
            self.numbers[index] = (
                label_of(_unescape(value).strip('_$!<>')),
                self.numbers[index][1],
            )
        elif name in _ROLES:
            self.record.setdefault(_ROLES[name], []).extend(_value(name, value))

    def done(self) -> tuple[Record, Numbers]:
        if not self.record.get('name', []):
            self.record['name'] = self.record.get('n', [])
        return self.record, self.numbers


def _cards(text: str) -> Iterator[tuple[Record, Numbers]]:
    card: _Card | None = None
    for line in _unfold(text):
        key, sep, value = line.partition(':')
        if not sep:
            continue
        head, _, raw_params = key.partition(';')
        group, _, name = head.strip().upper().rpartition('.')
        if name == 'BEGIN' and value.strip().upper() == 'VCARD':
            card = _Card()
        elif name == 'END' and card is not None:
            yield card.done()
            card = None
        elif card is not None:
            card.add(group.lower(), name, *_params(raw_params), value)


def parse(text: str) -> tuple[list[Contact], int]:
    """Contacts from a vCard file (one or several cards): (valid, ignored)."""
    if 'BEGIN:VCARD' not in text.upper():
        raise ValueError(t('No vCard in the file'))
    return collect(_cards(text))


# ---------------------------------------------------------------- export


def _escape(value: str) -> str:
    return value.replace('\\', '\\\\').replace('\n', '\\n').replace(',', '\\,').replace(';', '\\;')


def _fold(line: str) -> str:
    out: list[str] = []
    chunk, size = '', 0
    for char in line:
        width = len(char.encode())
        if size + width > VCARD_LINE:
            out.append(chunk)
            chunk, size = ' ', 1
        chunk += char
        size += width
    out.append(chunk)
    return '\r\n'.join(out)


def _number_lines(c: Contact) -> list[str]:
    lines: list[str] = []
    for index, number in enumerate(c.numbers):
        label = c.labels[index] if index < len(c.labels) else ''
        group = f'item{index + 1}.'
        if dialplan.has_host(number):
            uri = number if number.lower().startswith(('sip:', 'sips:')) else f'sip:{number}'
            lines.append(f'{group}IMPP:{_escape(uri)}')
        else:
            kind = _EXPORT_TYPES.get(label, 'VOICE')
            lines.append(f'{group}TEL;TYPE={kind}:{_escape(number)}')
        if label and label not in _EXPORT_TYPES:
            lines.append(f'{group}X-ABLabel:{_escape(label)}')
    return lines


def dump(contacts: Iterable[Contact]) -> str:
    """The contacts as vCard 3.0, one card per contact."""
    lines: list[str] = []
    for c in contacts:
        card = ['BEGIN:VCARD', 'VERSION:3.0', f'FN:{_escape(c.name)}', f'N:;{_escape(c.name)};;;']
        if c.company:
            card.append(f'ORG:{_escape(c.company)}')
        if c.email:
            card.append(f'EMAIL;TYPE=INTERNET:{_escape(c.email)}')
        card.extend(_number_lines(c))
        if c.notes:
            card.append(f'NOTE:{_escape(c.notes)}')
        if c.tags:
            card.append('CATEGORIES:' + ','.join(_escape(t) for t in c.tags))
        if c.favorite:
            card.append('X-SONARE-FAVORITE:1')
        card.append('END:VCARD')
        lines.extend(_fold(line) for line in card)
    return '\r\n'.join(lines) + '\r\n'
