"""Variables `${name}` for numbers, headers, webhooks and scripts, with one value per environment.

Text, number and list live in SQLite; a secret lives only in the vault (`var:<environment>:<name>`).
"""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from sonare.storage import Store
    from sonare.vault import Vault

DEFAULT_ENV = 'default'
# type labels, not passwords
KINDS = {
    'text': t('text'),
    'secret': t('secret'),
    'list': t('list'),
    'number': t('number'),
}
NAME = re.compile(r'[A-Za-z_]\w*')
ENV_NAME = re.compile(r'[\w.-]{1,32}')
_REF = re.compile(r'\$\{([A-Za-z_][\w.-]*)\}')
SYSTEM = {
    'now': t('date and time, like 2026-01-31 16:11:47'),
    'today': t('date, like 2026-01-31'),
    'time': t('time, like 16:11:47'),
    'timestamp': t('seconds since 1970'),
    'uuid': t('random identifier'),
}
_SCHEMA = 'CREATE TABLE IF NOT EXISTS variables (name TEXT PRIMARY KEY, kind TEXT, data TEXT)'


@dataclass(frozen=True)
class Variable:
    name: str
    kind: str = 'text'
    values: tuple[tuple[str, str], ...] = ()  # (environment, value); secret: always empty here

    def value(self, env: str) -> str:
        found = dict(self.values)
        return found.get(env, found.get(DEFAULT_ENV, ''))

    def with_value(self, env: str, value: str) -> Variable:
        """The value of `env`; empty outside Default removes it, and the Default one applies."""
        values = dict(self.values)
        if value or env == DEFAULT_ENV:
            values[env] = value
        else:
            values.pop(env, None)
        return replace(self, values=tuple(sorted(values.items())))


def _system(name: str) -> str | None:
    now = time.localtime()
    match name:
        case 'now':
            return time.strftime('%Y-%m-%d %H:%M:%S', now)
        case 'today':
            return time.strftime('%Y-%m-%d', now)
        case 'time':
            return time.strftime('%H:%M:%S', now)
        case 'timestamp':
            return str(int(time.time()))
        case 'uuid':
            return uuid.uuid4().hex
        case _:
            return None


def expand(text: str, values: Mapping[str, str]) -> str:
    """Replaces each `${name}`. Raises `ValueError` for a variable that does not exist."""

    def one(match: re.Match[str]) -> str:
        name = match[1]
        if name in values:
            return values[name]
        found = _system(name)
        if found is None:
            raise ValueError(t('unknown variable: ${{{name}}}', name=name))
        return found

    return _REF.sub(one, text) if '${' in text else text


def names_in(text: str) -> set[str]:
    return set(_REF.findall(text))


# ---------------------------------------------------------------- store


def secret_key(env: str, name: str) -> str:
    return f'var:{env}:{name}'


def load(store: Store) -> tuple[Variable, ...]:
    store.db.execute(_SCHEMA)
    rows = store.db.execute('SELECT name, kind, data FROM variables ORDER BY name').fetchall()
    return tuple(
        Variable(name, kind, tuple(sorted(json.loads(data).items()))) for name, kind, data in rows
    )


def save(store: Store, variable: Variable) -> None:
    values = {} if variable.kind == 'secret' else dict(variable.values)
    with store.db:
        store.db.execute(_SCHEMA)
        store.db.execute(
            'INSERT INTO variables (name, kind, data) VALUES (?, ?, ?) '
            'ON CONFLICT (name) DO UPDATE SET kind = excluded.kind, data = excluded.data',
            (variable.name, variable.kind, json.dumps(values)),
        )


def delete(store: Store, vault: Vault, variable: Variable, envs: tuple[str, ...]) -> None:
    with store.db:
        store.db.execute('DELETE FROM variables WHERE name = ?', (variable.name,))
    if variable.kind == 'secret':
        for env in envs:
            vault.delete(secret_key(env, variable.name))


def rename(store: Store, vault: Vault, old: Variable, name: str, envs: tuple[str, ...]) -> None:
    """The variable under a new name; a secret takes its values along."""
    save(store, replace(old, name=name))
    with store.db:
        store.db.execute('DELETE FROM variables WHERE name = ?', (old.name,))
    if old.kind == 'secret':
        for env in envs:
            if (value := vault.get(secret_key(env, old.name))) is not None:
                vault.set(secret_key(env, name), value, remember=True)
            vault.delete(secret_key(env, old.name))


def usage(sources: Iterable[tuple[str, str]]) -> dict[str, list[str]]:
    """Where each variable is referenced: `sources` are (place, text) pairs."""
    found: dict[str, list[str]] = {}
    for place, text in sources:
        for name in sorted(names_in(text)):
            found.setdefault(name, []).append(place)
    return found


def environments(store: Store) -> tuple[str, ...]:
    saved = json.loads(store.get('var_envs', '[]'))
    return (DEFAULT_ENV, *(e for e in saved if isinstance(e, str) and e != DEFAULT_ENV))


def resolve(store: Store, vault: Vault) -> dict[str, str]:
    """The values of the environment in use (with no value in it, the Default one applies): what
    `expand` receives."""
    env = store.get('var_env', DEFAULT_ENV)
    found: dict[str, str] = {}
    for variable in load(store):
        if variable.kind == 'secret':
            value = vault.get(secret_key(env, variable.name))
            if value is None:
                value = vault.get(secret_key(DEFAULT_ENV, variable.name)) or ''
            found[variable.name] = value
        else:
            found[variable.name] = variable.value(env)
    return found
