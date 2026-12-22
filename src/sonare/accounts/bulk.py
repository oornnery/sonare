"""Bulk edit on the Accounts page: pick accounts in the list, change them all from one dialog.

Only the filled fields change; each account then goes through the same save as a single edit.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any

from ardor import Alert, Button, Checkbox, Dialog, Field, Input, Row, Select, State, toast

from sonare.accounts.form import _number
from sonare.accounts.importing import ensure_secret, publish_variables, reference_of
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import variables

if TYPE_CHECKING:
    from sonare.accounts.handlers import AccountView
    from sonare.state import Sonare
    from sonare.telephony.models import Account

ENABLED = (('keep', t('Keep')), ('on', t('Turn on')), ('off', t('Turn off')))


class BulkForm(State):
    selected: tuple[str, ...] = ()  # account ids
    open: bool = False
    server: Field = Field()
    domain: Field = Field()
    port: Field = Field()
    password: Field = Field()  # a password or one `${NAME}`
    enabled: str = 'keep'  # keep, on, off
    error: str = ''

    def start(self) -> None:
        self.open, self.error = True, ''

    def close(self) -> None:
        self.open = False


def targets(s: Sonare) -> list[Account]:
    return [v.account for v in s.accounts if v.account.id in s.bulk.selected]


def toggle_selected(s: Sonare, account_id: str, on: bool) -> None:
    others = tuple(i for i in s.bulk.selected if i != account_id)
    s.bulk.selected = (*others, account_id) if on else others


def select_shown(s: Sonare, ids: tuple[str, ...], on: bool) -> None:
    """Select all: adds or removes the accounts the filter shows."""
    others = tuple(i for i in s.bulk.selected if i not in ids)
    s.bulk.selected = (*others, *ids) if on else others


def changes(b: BulkForm) -> dict[str, Any]:
    """The account fields the dialog fills; empty keeps."""
    found: dict[str, Any] = {
        name: text for name in ('server', 'domain') if (text := getattr(b, name).value.strip())
    }
    if b.port.value.strip():
        found['port'] = int(_number(b.port, t('Port')))
    if b.enabled != 'keep':
        found['enabled'] = b.enabled == 'on'
    return found


def apply_bulk(s: Sonare) -> None:
    b, password = s.bulk, s.bulk.password.value
    try:
        fields = changes(b)
        changed = [replace(a, **fields) for a in targets(s)]  # Account checks port and server
    except ValueError as exc:
        b.error = str(exc)
        return
    if not (fields or password):
        b.error = t('Fill in at least one field.')
        return
    if (name := reference_of(password)) is not None:
        ensure_secret(name)
        s.prefs.variables = variables.load(rt().store)
        publish_variables()
    lost = False
    for account in changed:
        if password and account.register:
            kept = rt().vault.set(account.id, password, remember=account.remember_password)
            lost = lost or (account.remember_password and not kept)
            s._has_password(account.id, True)
        s._reopen(account)
    s.bulk = BulkForm()
    toast(t('{n} accounts changed · reconnecting', n=len(changed)), tone='success')
    if lost:
        toast(t('No system vault: the password is valid only in this session'), tone='warning')


# ---------------------------------------------------------------- view


def toolbar(s: Sonare, shown: list[AccountView]):
    ids = tuple(v.account.id for v in shown)
    chosen = sum(1 for i in ids if i in s.bulk.selected)
    count = len(targets(s))
    with Row(gap=2, align='center'):
        yield Checkbox(
            bool(ids) and chosen == len(ids),
            t('{n} selected', n=count) if count else t('Select all'),
            indeterminate=0 < chosen < len(ids),
            on_change=select_shown,
            value=ids,
            key='account-select-all',
        )
        if count:
            yield Button(
                t('Edit selected'),
                icon='pencil',
                variant='outline',
                size='sm',
                on_click=BulkForm.start,
                key='bulk-edit',
            )


def checkbox(s: Sonare, account: Account) -> Checkbox:
    return Checkbox(
        account.id in s.bulk.selected,
        t('Select {label}', label=account.label),  # read by screen readers, hidden in people.css
        on_change=toggle_selected,
        value=account.id,
        key=f'select-{account.id}',
    )


def dialog(s: Sonare):
    b, n = s.bulk, len(targets(s))
    with Dialog(
        open=BulkForm.open,
        title=t('Edit {n} accounts', n=n),
        description=t('Only the filled fields change. Empty keeps the value of each account.'),
        key='bulk-dialog',
    ):
        if b.error:
            yield Alert(t('Not saved'), b.error, tone='destructive')
        yield Input(b.server, label=t('Server'), key='bulk-server')
        yield Input(b.domain, label=t('Domain'), key='bulk-domain')
        yield Input(b.port, label=t('Port'), type='number', key='bulk-port', width='140px')
        yield Input(
            b.password,
            label=t('Password'),
            type='password',
            autocomplete='off',
            key='bulk-password',
            description=t('A password, or ${NAME} for a secret variable in Settings > Variables.'),
        )
        yield Select(BulkForm.enabled, ENABLED, label=t('Account on'), key='bulk-enabled')
        with Row(gap=2, justify='end'):
            yield Button(t('Cancel'), variant='ghost', on_click=BulkForm.close)
            yield Button(
                t('Apply to {n} accounts', n=n),
                variant='primary',
                on_click=apply_bulk,
                key='bulk-apply',
            )
