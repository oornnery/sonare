"""Writing TOML. Reading is the stdlib `tomllib`; here only what it does not do.

Accepts what the configuration uses: strings, integers, floats, booleans, lists (also of lists),
nested tables and lists of tables. `None` does not exist in TOML: the caller removes it first.
"""

from __future__ import annotations

import math
import re
from typing import Any

_BARE = re.compile(r'[A-Za-z0-9_-]+')
_ESCAPES = {
    '"': '\\"',
    '\\': '\\\\',
    '\n': '\\n',
    '\t': '\\t',
    '\r': '\\r',
    '\b': '\\b',
    '\f': '\\f',
}


def dumps(data: dict[str, Any]) -> str:
    """The TOML document. Raises `TypeError` for a type TOML does not have."""
    lines: list[str] = []
    _table(lines, data, ())
    return '\n'.join(lines) + '\n'


def _text(value: str) -> str:
    out = []
    for char in value:
        if char in _ESCAPES:
            out.append(_ESCAPES[char])
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append(f'\\u{ord(char):04x}')
        else:
            out.append(char)
    return '"' + ''.join(out) + '"'


def _key(key: object) -> str:
    if not isinstance(key, str) or not key:
        raise TypeError(f'invalid key: {key!r}')
    return key if _BARE.fullmatch(key) else _text(key)


def _value(value: Any) -> str:
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return 'nan' if math.isnan(value) else repr(value)  # repr: 'inf', '-inf', '1e-07'
    if isinstance(value, str):
        return _text(value)
    if isinstance(value, (list, tuple)):
        return '[' + ', '.join(_value(v) for v in value) + ']'
    raise TypeError(f'tipo sem TOML: {type(value).__name__}')


def _is_tables(value: Any) -> bool:
    return (
        isinstance(value, (list, tuple)) and bool(value) and all(isinstance(v, dict) for v in value)
    )


def _table(lines: list[str], data: dict[str, Any], path: tuple[str, ...]) -> None:
    """Simple values first; then each table and list of tables, with the full path."""
    subs = {k: v for k, v in data.items() if isinstance(v, dict) or _is_tables(v)}
    for key, value in data.items():
        if key not in subs:
            lines.append(f'{_key(key)} = {_value(value)}')
    for key, value in subs.items():
        where = '.'.join(_key(p) for p in (*path, key))
        for item in value if isinstance(value, (list, tuple)) else (value,):
            if lines:
                lines.append('')
            lines.append(f'[[{where}]]' if isinstance(value, (list, tuple)) else f'[{where}]')
            _table(lines, item, (*path, key))
