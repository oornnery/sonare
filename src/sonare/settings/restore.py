"""Merge a `Bundle` into what already exists here: updates what has the same id or number, adds
what is new and never deletes.

What a file brings gains no power: what enters new (account, webhook, script) comes disabled,
and what already existed and changed destination (account server, webhook URL, script steps) is
disabled too, so the password or the data do not go elsewhere without the user seeing.
Before writing, Sonare keeps a copy of the current configuration and rehearses everything on a
copy of the database.
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import asdict, dataclass, field, replace
from typing import TYPE_CHECKING

from sonare.automation import store as scripts_store
from sonare.automation.check import dump
from sonare.contacts import store as contacts_store
from sonare.desk import layout
from sonare.i18n import t
from sonare.settings import bundle as bundle_mod
from sonare.settings import prefs as prefs_mod
from sonare.settings import variables as vars_mod
from sonare.settings import webhooks as hooks_mod
from sonare.settings.state import look_of
from sonare.storage import Store

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Iterable
    from pathlib import Path

    from ardor import Look

    from sonare.automation.model import Script
    from sonare.contacts.store import Contact
    from sonare.settings.sections import Bundle
    from sonare.telephony.models import Account
    from sonare.vault import Vault

ROUTE = ('server', 'proxy', 'domain', 'user', 'auth_user')  # where the password and the voice go


@dataclass(frozen=True)
class Count:
    new: int = 0
    updated: int = 0
    off: int = 0  # of the updated ones: those that were turned off


@dataclass(frozen=True)
class Merge:
    accounts: tuple[Account, ...] = ()  # the ones that change
    variables: tuple[vars_mod.Variable, ...] = ()
    hooks: tuple[hooks_mod.Webhook, ...] = ()  # the whole list
    contacts: tuple[Contact, ...] = ()
    scripts: tuple[Script, ...] = ()
    prefs: prefs_mod.Prefs | None = None
    environments: tuple[str, ...] = ()
    look: Look | None = None
    docked: bool | None = None
    home: layout.Columns | None = None
    counts: dict[str, Count] = field(default_factory=dict)


def _upsert[T](
    incoming: Iterable[T],
    current: Iterable[T],
    key: Callable[[T], Hashable],
    combine: Callable[[T | None, T], T],
    flag: str = '',
) -> tuple[dict[Hashable, T], Count]:
    """The final state of each key that changes, and how many are new, changed and disabled."""
    known = {key(x): x for x in current}
    changed: dict[Hashable, T] = {}
    new = updated = off = 0
    for item in incoming:
        before = known.get(key(item))
        merged = combine(before, item)
        if merged == before:
            continue
        known[key(item)] = changed[key(item)] = merged
        if before is None:
            new += 1
            continue
        updated += 1
        off += bool(flag and getattr(before, flag) and not getattr(merged, flag))
    return changed, Count(new, updated, off)


def _account(old: Account | None, new: Account) -> Account:
    if old is None:
        return new
    kept = replace(new, enabled=old.enabled, auto_answer=old.auto_answer)
    moved = any(getattr(old, f) != getattr(new, f) for f in ROUTE)
    return replace(kept, enabled=False) if moved else kept


def _variable(old: vars_mod.Variable | None, new: vars_mod.Variable) -> vars_mod.Variable:
    if old is None or new.kind == 'secret':
        return new
    values = {**dict(old.values), **dict(new.values)}
    return replace(new, values=tuple(sorted(values.items())))


def _hook(old: hooks_mod.Webhook | None, new: hooks_mod.Webhook) -> hooks_mod.Webhook:
    if old is None:
        return new
    return replace(new, enabled=old.enabled and new.url == old.url)


def _script(old: Script | None, new: Script) -> Script:
    if old is None:
        return new
    if dump(old) == dump(new):
        return old
    return replace(new, pinned=old.pinned, active=False)


def _contacts(
    incoming: Iterable[Contact], current: Iterable[Contact]
) -> tuple[list[Contact], Count]:
    """By number: a contact that already has one of the numbers is updated; the others come in."""
    known = list(current)
    found: list[Contact] = []
    new = updated = 0
    for contact in incoming:
        owner = contacts_store.owner_of(contact.numbers, known)
        if owner is None:
            found.append(contact)
            known.append(replace(contact, id=-len(found)))  # fake id: two equal ones in the file
            new += 1
            continue
        merged = replace(contact, id=owner.id, watch=owner.watch, blf=owner.blf)
        if owner.id > 0 and merged != owner:
            found.append(merged)
            updated += 1
    return found, Count(new, updated)


def merge(bundle: Bundle, store: Store) -> Merge:
    """What the file changes on this machine. Writes nothing."""
    db = store.db
    contacts_store.create(db)
    scripts_store.create(db)
    hooks_now = hooks_mod.load(store)
    accounts, a_count = _upsert(
        bundle.accounts, store.accounts(), lambda a: a.id, _account, 'enabled'
    )
    variables, v_count = _upsert(
        bundle.variables, vars_mod.load(store), lambda v: v.name, _variable
    )
    hooks, h_count = _upsert(bundle.webhooks, hooks_now, lambda h: h.id, _hook, 'enabled')
    scripts, s_count = _upsert(
        bundle.scripts, scripts_store.scripts(db), lambda s: s.id, _script, 'active'
    )
    contacts, c_count = _contacts(bundle.contacts, contacts_store.contacts(db))
    all_hooks = {h.id: h for h in hooks_now} | hooks
    return Merge(
        accounts=tuple(accounts.values()),
        variables=tuple(variables.values()),
        hooks=tuple(all_hooks.values()),
        contacts=tuple(contacts),
        scripts=tuple(scripts.values()),
        prefs=_prefs(bundle, store),
        environments=_environments(bundle, store),
        look=bundle.look if bundle.look != look_of(store) else None,
        docked=bundle.docked if bundle.docked != (store.get('dialer_docked') == '1') else None,
        home=bundle.home if bundle.home != layout.load(store.get('home_layout')) else None,
        counts={
            'accounts': a_count,
            'variables': v_count,
            'webhooks': h_count,
            'contacts': c_count,
            'scripts': s_count,
        },
    )


def _prefs(bundle: Bundle, store: Store) -> prefs_mod.Prefs | None:
    if bundle.prefs is None:
        return None
    current = prefs_mod.load(store)
    data = {k: list(v) if isinstance(v, tuple) else v for k, v in asdict(current).items()}
    new = prefs_mod.from_data(data | bundle.prefs)  # the recording folder stays the one from here
    return None if new == current else new


def _environments(bundle: Bundle, store: Store) -> tuple[str, ...]:
    used = (env for v in bundle.variables for env, _ in v.values if env != vars_mod.DEFAULT_ENV)
    now = vars_mod.environments(store)[1:]
    return tuple(dict.fromkeys((*now, *bundle.environments, *used)))


# ---------------------------------------------------------------- write


def apply(merged: Merge, store: Store) -> None:
    """Writes to the database. Raises `sqlite3.Error`; order does not matter, nothing depends on
    anything."""
    db = store.db
    for account in merged.accounts:
        store.save_account(account)
    for variable in merged.variables:
        vars_mod.save(store, variable)
    if merged.counts['webhooks'] != Count():
        hooks_mod.save_all(store, merged.hooks)
    for contact in merged.contacts:
        contacts_store.save_contact(db, contact)
    for script in merged.scripts:
        scripts_store.save(db, script)
    if merged.prefs is not None:
        prefs_mod.save(store, merged.prefs)
    store.set('var_envs', json.dumps(list(merged.environments)))
    if merged.look is not None:
        store.set('look', json.dumps(asdict(merged.look)))
        store.set('theme', merged.look.mode)
    if merged.docked is not None:
        store.set('dialer_docked', '1' if merged.docked else '0')
    if merged.home is not None:
        store.set('home_layout', layout.dump(merged.home))


def backup(store: Store, vault: Vault, folder: Path) -> Path:
    """The current configuration, in the same format as the export, before any change."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'sonare-backup-{time.strftime("%Y%m%d-%H%M%S")}.zip'
    bundle_mod.write(store, vault, path)
    return path


def commit(bundle: Bundle, store: Store, vault: Vault, folder: Path) -> tuple[Merge, Path]:
    """Backup, rehearsal on a copy of the database and only then the real write.

    Raises `OSError` if the copy fails, `BundleError` if the rehearsal fails: nothing changed in
    either case. Returns what changed and where the copy is.
    """
    merged = merge(bundle, store)
    saved = backup(store, vault, folder)
    trial = Store()
    try:
        store.db.backup(trial.db)
        apply(merged, trial)
    except sqlite3.Error as exc:
        raise bundle_mod.BundleError(
            t('The database refused the configuration: {exc}', exc=exc)
        ) from exc
    finally:
        trial.close()
    apply(merged, store)
    return merged, saved


# ---------------------------------------------------------------- summary


def summary(merged: Merge, bundle: Bundle) -> str:
    """What the person reads before confirming."""
    names = {
        'accounts': t('Accounts'),
        'contacts': t('Contacts'),
        'scripts': t('Scripts'),
        'variables': t('Variables'),
        'webhooks': t('Webhooks'),
    }
    lines = [
        t(
            '{what}: {new} new, {updated} updated',
            what=names[k],
            new=c.new,
            updated=c.updated,
        )
        for k, c in merged.counts.items()
        if c.new or c.updated
    ]
    if any((merged.prefs, merged.look, merged.docked is not None, merged.home)):
        lines.append(t('Preferences, appearance and Home layout from the file'))
    if not lines:
        lines.append(t('Nothing changes: the file repeats what is already here'))
    off = sum(c.off for c in merged.counts.values())
    if off:
        lines.append(
            t('{n} existing one(s) are turned off because their destination changed', n=off)
        )
    if bundle.skipped:
        shown = ', '.join(bundle.skipped[:3])
        lines.append(t('{n} invalid left out: {shown}', n=len(bundle.skipped), shown=shown))
    lines.append(
        t(
            'What is new comes in turned off. Nothing is deleted; a copy of the current '
            'one is saved first.'
        )
    )
    return '\n'.join(lines)
