"""What a configuration file has, already validated: what it brings is never trusted.

Each account, contact, script and preference goes through the same validator the screen uses. An
invalid item is left out and listed; an invalid preference refuses the whole file.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, fields, replace
from typing import TYPE_CHECKING, Any

from ardor import Look
from ardor.theme import ACCENTS, BASES, RADII, SCALES

from sonare import i18n
from sonare.accounts.handlers import imported_accounts
from sonare.automation import check
from sonare.contacts import formats
from sonare.desk import layout
from sonare.i18n import t
from sonare.settings import prefs as prefs_mod
from sonare.settings import variables as vars_mod
from sonare.settings import webhooks as hooks_mod

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sonare.automation.model import Script
    from sonare.contacts.store import Contact
    from sonare.telephony.models import Account

ID = re.compile(r'[A-Za-z0-9_-]{1,64}')
MODES = ('light', 'dark', 'system')
ROWS_LIMIT = 5000  # accounts, variables or webhooks in a single file
SCRIPTS_LIMIT = 500
LOCAL_PREFS = frozenset({'record_folder', 'tts_voice', 'stt_model'})  # paths of this machine
PREFS_FIELDS = frozenset(f.name for f in fields(prefs_mod.Prefs)) - LOCAL_PREFS


@dataclass(frozen=True)
class Bundle:
    created: str = ''
    app_version: str = ''
    legacy: bool = False  # the JSON .zip of versions 0.0.x
    prefs: dict[str, Any] | None = None  # only the fields the file brings, already validated
    look: Look | None = None
    language: str = ''
    docked: bool | None = None
    home: layout.Columns | None = None
    environments: tuple[str, ...] = ()
    accounts: tuple[Account, ...] = ()
    variables: tuple[vars_mod.Variable, ...] = ()
    webhooks: tuple[hooks_mod.Webhook, ...] = ()
    contacts: tuple[Contact, ...] = ()
    scripts: tuple[Script, ...] = ()
    skipped: tuple[str, ...] = ()  # what did not pass validation
    locked: bool = False  # brings passwords, encrypted with a passphrase


def parse(config: dict[str, Any], people: dict[str, Any], scripts: Mapping[str, bytes]) -> Bundle:
    """Validates the parts of the file. Raises `ValueError` with the reason when a part is
    refused."""
    skipped: list[str] = []
    app = _table(config, 'app')
    language = app.get('language', '')
    if not isinstance(language, str):
        raise ValueError(t('Invalid language'))
    docked = app.get('dialer_docked')
    if docked is not None and not isinstance(docked, bool):
        raise ValueError(t('Invalid docked phone'))
    prefs = {k: v for k, v in _table(config, 'settings').items() if k in PREFS_FIELDS}
    if prefs:
        prefs_mod.from_data(prefs)
    return Bundle(
        prefs=prefs or None,
        look=_look(_table(config, 'appearance')),
        language=language if language in i18n.available() else '',
        docked=docked,
        home=_columns(app['home_layout']) if 'home_layout' in app else None,
        environments=_environments(app.get('environments', []), skipped),
        accounts=tuple(_each(_rows(config, 'accounts'), _account, skipped)),
        variables=tuple(_each(_rows(config, 'variables'), _variable, skipped)),
        webhooks=tuple(_each(_rows(config, 'webhooks'), _hook, skipped)),
        contacts=tuple(_each(_rows(people, 'contacts', formats.MAX_CONTACTS), _contact, skipped)),
        scripts=tuple(_scripts(scripts, skipped)),
        skipped=tuple(skipped),
    )


def _table(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ValueError(t('"{key}" invalid', key=key))
    return value


def _rows(data: dict[str, Any], key: str, limit: int = ROWS_LIMIT) -> list[Any]:
    value = data.get(key, [])
    if not isinstance(value, list):
        raise ValueError(t('"{key}" invalid', key=key))
    if len(value) > limit:
        raise ValueError(t('Too many items in "{key}" (at most {n})', key=key, n=limit))
    return value


def _each[T](rows: list[Any], one: Callable[[Any], T], skipped: list[str]) -> list[T]:
    """The items `one` accepts (it raises `ValueError`); the others go to `skipped`."""
    found = []
    for n, row in enumerate(rows, 1):
        try:
            found.append(one(row))
        except ValueError, TypeError, AttributeError:
            name = (
                row.get('name') or row.get('label') or row.get('id')
                if isinstance(row, dict)
                else ''
            )
            skipped.append(f'{str(name)[:40] or n}')
    return found


def _look(table: dict[str, Any]) -> Look | None:
    if not table:
        return None
    look = replace(Look(), **{f.name: table[f.name] for f in fields(Look) if f.name in table})
    valid = (
        isinstance(look.mode, str)
        and look.mode in MODES
        and isinstance(look.base, str)
        and look.base in BASES
        and isinstance(look.accent, str)
        and (look.accent == 'default' or look.accent in ACCENTS)
        and type(look.radius) in (int, float)
        and look.radius in RADII
        and type(look.scale) is int
        and look.scale in SCALES
        and type(look.motion) is bool
    )
    if not valid:
        raise ValueError(t('Appearance outside the available options'))
    return look


def _columns(value: Any) -> layout.Columns:
    """The two Home columns; what `layout.load` does not accept refuses the file."""
    columns = layout.load(json.dumps(value))
    if columns == layout.DEFAULT and value != [list(c) for c in layout.DEFAULT]:
        raise ValueError(t('Invalid Home layout'))
    return columns


def _environments(value: Any, skipped: list[str]) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ValueError(t('Invalid environments'))
    good = [e for e in value if isinstance(e, str) and vars_mod.ENV_NAME.fullmatch(e)]
    skipped.extend(str(e)[:40] for e in value if e not in good)
    return tuple(dict.fromkeys(e for e in good if e != vars_mod.DEFAULT_ENV))


def _id(row: Any) -> str:
    ident = row.get('id') if isinstance(row, dict) else None
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        raise ValueError(t('Invalid identifier'))
    return ident


def _account(row: Any) -> Account:
    """Comes in disabled and without auto-answer (`imported_accounts`), with the id from the
    file."""
    ident = _id(row)
    valid = imported_accounts([row])
    if not valid:
        raise ValueError(t('Invalid account'))
    return replace(valid[0], id=ident)


def _variable(row: Any) -> vars_mod.Variable:
    name, kind, values = row.get('name'), row.get('kind', 'text'), row.get('values', {})
    if not (isinstance(name, str) and vars_mod.NAME.fullmatch(name) and kind in vars_mod.KINDS):
        raise ValueError(t('Invalid variable'))
    if kind == 'secret' or not isinstance(values, dict):
        values = {}  # a secret never travels
    clean = {
        k: v for k, v in values.items() if isinstance(v, str) and vars_mod.ENV_NAME.fullmatch(k)
    }
    return vars_mod.Variable(name, kind, tuple(sorted(clean.items())))


def _hook(row: Any) -> hooks_mod.Webhook:
    """Comes in disabled: the user enables what they recognize."""
    url, secret, events = row.get('url'), row.get('secret', ''), row.get('events', [])
    if not (isinstance(url, str) and isinstance(secret, str) and isinstance(events, list)):
        raise ValueError(t('Invalid webhook'))
    chosen = tuple(e for e in events if e in hooks_mod.EVENTS)
    return hooks_mod.Webhook(
        _id(row),
        hooks_mod.check_url(url),
        chosen,
        enabled=False,
        secret=hooks_mod.check_secret(secret),
    )


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(t('Invalid list of texts'))
    return list(value)


def _text(row: dict[str, Any], key: str) -> str:
    value = row.get(key, '')
    if not isinstance(value, str):
        raise ValueError(t('Invalid field: {key}', key=key))
    return value


def _contact(row: Any) -> Contact:
    """No presence or BLF monitoring: subscribing to numbers is the user's decision."""
    numbers, labels = _strings(row.get('numbers')), _strings(row.get('labels', []))
    pairs = [(labels[i] if i < len(labels) else '', n) for i, n in enumerate(numbers)]
    account = _text(row, 'account')
    if len(account) > 64:
        raise ValueError(t('Invalid field: {key}', key='account'))
    return formats.clean(
        _text(row, 'name'),
        pairs,
        company=_text(row, 'company'),
        email=_text(row, 'email'),
        notes=_text(row, 'notes'),
        tags=_strings(row.get('tags', [])),
        favorite=row.get('favorite') is True,
        account=account,
    )


def _scripts(files: Mapping[str, bytes], skipped: list[str]) -> list[Script]:
    if len(files) > SCRIPTS_LIMIT:
        raise ValueError(t('Too many scripts in the file (at most {n})', n=SCRIPTS_LIMIT))
    found = []
    for script_id, data in files.items():
        try:
            if not ID.fullmatch(script_id):
                raise ValueError(script_id)
            script, _ = check.load(data.decode('utf-8'))
        except ValueError, RecursionError:
            skipped.append(script_id)
        else:
            found.append(replace(script, id=script_id))
    return found
