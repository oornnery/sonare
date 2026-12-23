"""What the config.toml editor suggests: tables, the keys each one still lacks, and known values."""

from __future__ import annotations

import re
from dataclasses import MISSING, fields
from typing import Any

from ardor import CodeCompletion, Look
from ardor.theme import ACCENTS, BASES, RADII, SCALES

from sonare import i18n
from sonare.settings import variables, webhooks
from sonare.settings.prefs import MEDIA, SCOPES, Prefs
from sonare.settings.sections import MODES, PREFS_FIELDS
from sonare.settings.tomlfile import dumps
from sonare.telephony.models import DTMF_METHODS, KINDS, RULE_ACTIONS, TRANSPORTS, Account, DialRule
from sonare.voice import STT_LANGUAGES

HEADER = re.compile(r'\s*\[\[?\s*([\w.]+)\s*\]')
KEY = re.compile(r'\s*([\w-]+)\s*=')
LISTS = ('accounts', 'accounts.dial_rules', 'variables', 'webhooks')  # written as [[name]]


def _defaults(cls: Any) -> dict[str, Any]:
    return {f.name: '' if f.default is MISSING else f.default for f in fields(cls)}


TABLES: dict[str, dict[str, Any]] = {  # each key with its default
    'app': {'language': '', 'dialer_docked': False, 'home_layout': (), 'environments': ()},
    'settings': {k: v for k, v in _defaults(Prefs).items() if k in PREFS_FIELDS},
    'appearance': _defaults(Look),
    'accounts': {k: v for k, v in _defaults(Account).items() if k != 'dial_rules'},
    'accounts.dial_rules': _defaults(DialRule),
    'variables': {'name': '', 'kind': 'text'},
    'variables.values': {},
    'webhooks': _defaults(webhooks.Webhook),
}
OPTIONS: dict[tuple[str, str], tuple[Any, ...]] = {
    ('app', 'language'): tuple(i18n.available()),
    ('settings', 'transport'): TRANSPORTS,
    ('settings', 'media'): MEDIA,
    ('settings', 'record_scope'): SCOPES,
    ('settings', 'stt_language'): STT_LANGUAGES,
    ('appearance', 'mode'): MODES,
    ('appearance', 'base'): tuple(BASES),
    ('appearance', 'accent'): ('default', *ACCENTS),
    ('appearance', 'radius'): tuple(RADII),
    ('appearance', 'scale'): tuple(SCALES),
    ('accounts', 'kind'): KINDS,
    ('accounts', 'transport'): TRANSPORTS,
    ('accounts', 'srtp'): ('disabled', 'optional', 'mandatory'),
    ('accounts', 'prack'): ('off', 'optional', 'mandatory'),
    ('accounts', 'session_timer'): ('off', 'optional', 'required', 'always'),
    ('accounts', 'dtmf'): DTMF_METHODS,
    ('accounts.dial_rules', 'action'): RULE_ACTIONS,
    ('variables', 'kind'): tuple(variables.KINDS),
    ('webhooks', 'events'): tuple(webhooks.EVENTS),
}


def complete(text: str, line: int, column: int, prefix: str) -> list[CodeCompletion]:
    """`line` and `column` count from 1; the editor replaces only `prefix`, the word being typed."""
    lines = text.split('\n')
    if line > len(lines):
        return []
    before, after = lines[line - 1][: column - 1], lines[line - 1][column - 1 :]
    start = before.lstrip()
    if start.startswith('#'):
        return []
    if start.startswith('['):
        return _headers(lines, start, prefix)
    table, used = _around(lines, line - 1)
    if key := KEY.match(before):
        return _values(table, key[1], before[key.end() :].lstrip(), prefix)
    return [
        CodeCompletion(k, _detail(table, k, v), k if '=' in after else f'{k} = ', 'property')
        for k, v in TABLES.get(table, {}).items()
        if k not in used
    ]


def _around(lines: list[str], at: int) -> tuple[str, set[str]]:
    """The table line `at` is in, and the keys its other lines already have."""
    table = ''
    used: set[str] = set()
    for n, row in enumerate(lines):
        if header := HEADER.match(row):
            if n > at:
                break
            table = str(header[1])
            used.clear()
        elif n != at and (key := KEY.match(row)):
            used.add(key[1])
    return table, used


def _headers(lines: list[str], start: str, prefix: str) -> list[CodeCompletion]:
    many = start.startswith('[[')
    typed = start.lstrip('[')
    present = {m[1] for row in lines if (m := HEADER.match(row))}
    return [
        CodeCompletion(name, None, _rest(name, typed, prefix), 'namespace')
        for name in TABLES
        if (name in LISTS) == many
        and name.startswith(typed)
        and (many or name not in present or name == 'variables.values')
    ]


def _values(table: str, key: str, typed: str, prefix: str) -> list[CodeCompletion]:
    default = TABLES.get(table, {}).get(key)
    quoted = typed.replace('\\"', '').count('"') % 2 == 1
    if isinstance(default, bool):
        return [] if quoted else [CodeCompletion(v, kind='keyword') for v in ('true', 'false')]
    found = []
    for option in OPTIONS.get((table, key), ()):
        label = str(option)
        if quoted:
            inside = typed.rpartition('"')[2]
            if not label.startswith(inside):
                continue
            insert = _rest(label, inside, prefix)
        elif isinstance(option, str):
            insert = f'"{label}"'
            if isinstance(default, tuple) and '[' not in typed:
                insert = f'[{insert}]'
        else:
            insert = label
        found.append(CodeCompletion(label, None, insert, 'constant'))
    return found


def _rest(name: str, typed: str, prefix: str) -> str:
    """What replaces the word at the caret when `typed`, longer than it, is already there."""
    return name[len(typed) - len(prefix) :]


def _detail(table: str, key: str, default: Any) -> str:
    options = OPTIONS.get((table, key), ())
    if 0 < len(options) <= 5:
        return ', '.join(map(str, options))
    return dumps({key: default}).partition('=')[2].strip()
