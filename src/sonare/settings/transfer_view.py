"""The export and import dialogs: the passphrase of the passwords in the .zip."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Alert, Button, Dialog, Input, Row, Switch, Text

from sonare.i18n import t
from sonare.settings.state import SettingsState
from sonare.state import Sonare

if TYPE_CHECKING:
    from collections.abc import Iterator


def pack_dialog(p: SettingsState):
    exporting = p.pack != 'import'
    with Dialog(
        open=bool(p.pack),
        on_change=SettingsState.close_pack,
        title=t('Export the configuration') if exporting else t('Import the configuration?'),
        key='pack-dialog',
    ):
        if p.pack_error:
            yield Alert(p.pack_error, tone='destructive')
        yield from export_form(p) if exporting else import_form(p)
        with Row(justify='end'):
            yield Button(t('Cancel'), variant='ghost', on_click=SettingsState.close_pack)
            yield Button(
                t('Export') if exporting else t('Import'),
                variant='primary',
                on_click=Sonare.confirm_export if exporting else Sonare.apply_locked,
                key='pack-go',
            )


def export_form(p: SettingsState) -> Iterator[object]:
    yield Switch(
        SettingsState.pack_secrets,
        t('Take the passwords along'),
        description=t('Encrypted with a passphrase. Without it, nobody recovers them.'),
        key='pack-secrets',
    )
    if p.pack_secrets:
        yield passphrase(p.pack_pass, t('Passphrase'), 'pack-pass')
        yield passphrase(p.pack_again, t('Repeat the passphrase'), 'pack-again')


def import_form(p: SettingsState) -> Iterator[object]:
    for line in filter(None, p.pack_text.splitlines()):
        yield Text(line)
    yield passphrase(
        p.pack_pass,
        t('Passphrase'),
        'pack-pass',
        t('The file has encrypted passwords. Empty imports the rest without them.'),
    )


def passphrase(target: object, label: str, key: str, description: str | None = None):
    return Input(
        target,
        label=label,
        type='password',
        autocomplete='off',
        description=description,
        key=key,
    )
