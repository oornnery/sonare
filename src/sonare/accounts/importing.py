"""Accounts import from the Accounts page, forgiving so many accounts come in at once.

A Register account comes in with its password as a `${NAME}` reference: the one in the file, or
`${<LABEL>_PASSWORD}`. The reference (not a secret) goes where passwords live, in the vault; the
variable is created empty as a secret when missing, for the user to fill in Settings > Variables.
The engine expands the reference when it opens the account.
"""

from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING, Any

from sonare.accounts.handlers import imported_accounts
from sonare.runtime import rt
from sonare.settings import variables

if TYPE_CHECKING:
    from sonare.telephony.models import Account

REFERENCE = re.compile(rf'\$\{{({variables.NAME.pattern})\}}')


def variable_for(label: str) -> str:
    """'Alfa Support' -> 'ALFA_SUPPORT_PASSWORD': upper case, anything else becomes `_`."""
    plain = unicodedata.normalize('NFKD', label).encode('ascii', 'ignore').decode()
    base = re.sub(r'[^A-Z0-9]+', '_', plain.upper()).strip('_')
    name = f'{base}_PASSWORD' if base else 'PASSWORD'
    return f'_{name}' if name[0].isdigit() else name


def reference_of(text: Any) -> str | None:
    """The variable name when the text is exactly one `${NAME}`."""
    found = REFERENCE.fullmatch(text) if isinstance(text, str) else None
    return None if found is None else str(found[1])


def ensure_secret(name: str) -> None:
    """Creates `name` as an empty secret variable; an existing one stays as it is."""
    store = rt().store
    if all(v.name != name for v in variables.load(store)):
        variables.save(store, variables.Variable(name, 'secret'))


def publish_variables() -> None:
    services = rt()
    services.engine.set_variables(variables.resolve(services.store, services.vault))


def import_rows(data: list[Any]) -> tuple[list[Account], int]:
    """Saves the valid accounts (disabled) with their password references. Returns them and how
    many wait for a value in their password variable."""
    services = rt()
    added: list[Account] = []
    names: list[str] = []
    for item in data:
        found = imported_accounts([item])
        if not found:
            continue
        account = found[0]
        services.store.save_account(account)
        added.append(account)
        if account.register:
            name = reference_of(item.get('password')) or variable_for(account.label)
            ensure_secret(name)
            services.vault.set(account.id, f'${{{name}}}', remember=account.remember_password)
            names.append(name)
    values = variables.resolve(services.store, services.vault)
    publish_variables()
    return added, sum(1 for name in names if not values.get(name, ''))
