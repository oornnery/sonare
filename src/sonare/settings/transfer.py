"""Handlers to export and import the configuration. `Sonare` inherits from here (they touch the
accounts)."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import confirm, open_file, open_path, save_file, toast
from keyring.errors import KeyringError

from sonare import i18n
from sonare.accounts.handlers import AccountView, initial_status
from sonare.automation import store as scripts_store
from sonare.contacts import store as contacts_store
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import bundle, restore, suggest
from sonare.settings import secrets as secrets_mod
from sonare.settings import variables as vars_mod

if TYPE_CHECKING:
    from ardor import CodeCompletion, CodePosition

    from sonare.automation.state import AutomationState
    from sonare.contacts.state import ContactsState
    from sonare.desk.state import DeskState
    from sonare.settings.state import SettingsState
    from sonare.telephony.models import Account

TYPES = (t('Settings (*.zip)'),)


class ConfigMixin:
    if TYPE_CHECKING:
        accounts: tuple[AccountView, ...]
        passwords: tuple[str, ...]
        prefs: SettingsState
        contacts: ContactsState
        automation: AutomationState
        desk: DeskState

        def _reopen(self, account: Account) -> None: ...

    def export_config(self) -> None:
        """Asks about the passwords when there is one to take along."""
        services = rt()
        try:
            secrets = bundle.count_secrets(services.store, services.vault)
        except KeyringError:
            toast(
                t('The system vault did not answer'),
                description=t('Unlock it and export again to take the passwords along.'),
                tone='warning',
            )
            secrets = 0
        if secrets:
            self.prefs.close_pack()
            self.prefs.pack = 'export'
        else:
            self._pick_target()

    def confirm_export(self) -> None:
        p = self.prefs
        if p.pack_secrets and len(p.pack_pass.value) < secrets_mod.MIN_PASSPHRASE:
            p.pack_error = t(
                'Use a passphrase of at least {n} characters', n=secrets_mod.MIN_PASSPHRASE
            )
        elif p.pack_secrets and p.pack_pass.value != p.pack_again.value:
            p.pack_error = t('The two passphrases differ')
        else:
            p.pack_error = ''
            self._pick_target()

    def _pick_target(self) -> None:
        name = f'sonare-config-{time.strftime("%Y-%m-%d")}.zip'
        save_file(ConfigMixin.write_config, name=name, types=TYPES)

    def write_config(self, path: str | tuple[str, ...]) -> None:
        target = Path(path[0] if isinstance(path, tuple) else path)
        services, p = rt(), self.prefs
        passphrase = p.pack_pass.value if p.pack_secrets else None
        try:
            done = bundle.write(services.store, services.vault, target, passphrase)
        except (OSError, ValueError) as exc:
            toast(t('Could not export'), description=str(exc), tone='destructive')
            return
        p.close_pack()
        if bool(passphrase):
            left = t(' · {n} encrypted password(s) and secret(s)', n=done.secrets)
        else:
            left = t(
                " · {n} password(s) and secret(s) stayed in this machine's vault", n=done.secrets
            )
        toast(
            t('Settings exported'),
            description=t(
                (
                    '{target} · {accounts} account(s), {contacts} contact(s), '
                    '{scripts} script(s){left}'
                ),
                target=target,
                accounts=done.accounts,
                contacts=done.contacts,
                scripts=done.scripts,
                left=left if done.secrets else '',
            ),
            tone='success',
        )

    def edit_config_text(self, text: str) -> None:
        p, current = self.prefs, bundle.config_text(rt().store)
        if p.config_draft is None:
            p.config_base = current
        p.config_draft = None if text == current else text

    def complete_config_text(self, at: CodePosition, prefix: str) -> list[CodeCompletion]:
        draft = self.prefs.config_draft
        text = bundle.config_text(rt().store) if draft is None else draft
        return suggest.complete(text, at.line, at.column, prefix)

    def discard_config_text(self) -> None:
        self.prefs.config_draft = None

    def save_config_text(self) -> None:
        """Writes the edited text to `config.toml` and reads it as an import, with its question."""
        p = self.prefs
        if p.config_draft is None or p.config_base != bundle.config_text(rt().store):
            return  # Ctrl+S with nothing to save, or over settings changed meanwhile
        if self._write_config_toml(p.config_draft):
            self.reload_config_toml()

    def _write_config_toml(self, text: str) -> bool:
        target = bundle.config_path()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding='utf-8')
        except OSError as exc:
            toast(t('Could not save'), description=str(exc), tone='destructive')
            return False
        return True

    def open_config_toml(self) -> None:
        """Writes the settings, as in an export, to `config.toml` in the data folder and opens it
        in the system editor. What is being edited here goes along."""
        draft = self.prefs.config_draft
        if not self._write_config_toml(bundle.config_text(rt().store) if draft is None else draft):
            return
        try:
            open_path(bundle.config_path())
            self.prefs.config_opened = True
        except (OSError, ValueError) as exc:
            toast(t('Could not open config.toml'), description=str(exc), tone='destructive')

    def reload_config_toml(self) -> None:
        """Reads `config.toml` back: the same checks and the same question as an import."""
        self.check_config(str(bundle.config_path()))

    def import_config(self) -> None:
        open_file(ConfigMixin.check_config, types=TYPES)

    def check_config(self, paths: str | tuple[str, ...]) -> None:
        source = Path(paths[0] if isinstance(paths, tuple) else paths)
        try:
            found = bundle.read(source)
            merged = restore.merge(found, rt().store)
        except (OSError, ValueError, sqlite3.Error) as exc:
            toast(t('Import refused'), description=str(exc), tone='destructive')
            return
        if found.locked:
            p = self.prefs
            p.close_pack()
            p.pack, p.pack_path, p.pack_text = 'import', str(source), restore.summary(merged, found)
            return
        own = source == bundle.config_path()
        confirm(
            restore.summary(merged, found),
            ConfigMixin.apply_config,
            value=str(source),
            title=t('Save config.toml?') if own else t('Import the configuration?'),
            yes=t('Save') if own else t('Import'),
            no=t('Cancel'),
        )

    def apply_locked(self) -> None:
        """Imports a file with passwords; without the passphrase, all but them."""
        p, opened = self.prefs, None
        if p.pack_pass.value:
            try:
                opened = bundle.read_locked(Path(p.pack_path), p.pack_pass.value)
            except (OSError, ValueError) as exc:
                p.pack_error = str(exc)
                return
        path = p.pack_path
        p.close_pack()
        self._apply(path, opened)

    def apply_config(self, path: str) -> None:
        self._apply(path)

    def _apply(
        self, path: str, opened: tuple[bundle.Bundle, secrets_mod.Secrets] | None = None
    ) -> None:
        services = rt()
        folder = Path(self.prefs.default_folder_path).parent / 'backups'
        try:  # the file is read again: it may have changed since the question
            found, secrets = opened or (bundle.read(Path(path)), None)
            merged, saved = restore.commit(found, services.store, services.vault, folder)
        except (OSError, ValueError, sqlite3.Error) as exc:
            toast(t('Import refused'), description=str(exc), tone='destructive')
            return
        self._fill_passwords(merged, secrets)
        self._refresh(merged)
        if Path(path) == bundle.config_path():
            self.prefs.config_draft = None
        if found.language and found.language != i18n.chosen():
            i18n.choose(found.language)
            self.prefs.language = found.language
        total = [sum(getattr(c, f) for c in merged.counts.values()) for f in ('new', 'updated')]
        toast(
            t('Settings imported'),
            description=t(
                '{new} new, {updated} updated · copy of the previous one in {saved}',
                new=total[0],
                updated=total[1],
                saved=saved,
            ),
            tone='success',
        )

    def _fill_passwords(self, merged: restore.Merge, secrets: secrets_mod.Secrets | None) -> None:
        if secrets is None:
            return
        store, vault = rt().store, rt().vault
        accounts = store.accounts()
        try:
            filled = secrets_mod.restore(secrets, vault, accounts, vars_mod.load(store))
        except KeyringError:
            toast(
                t('The system vault did not answer'),
                description=t('Unlock it and import again to bring the passwords.'),
                tone='warning',
            )
            return
        self.passwords = (*self.passwords, *(a.id for a in accounts if a.id in filled))
        changed = {a.id for a in merged.accounts}
        for account in accounts:
            if account.id in filled and account.id not in changed:
                self._reopen(account)  # was waiting for its password
        if not all(filled.values()):
            toast(t('No system vault: the password is valid only in this session'), tone='warning')

    def _refresh(self, merged: restore.Merge) -> None:
        """The screen and the engine now see what just went into the database."""
        db = rt().store.db
        shown = {v.account.id for v in self.accounts}
        for account in merged.accounts:
            if account.id in shown:
                self._reopen(account)  # updated: reopens (or closes, if it was turned off)
            else:
                self.accounts = (*self.accounts, AccountView(account, initial_status(account)))
        self.contacts.items = contacts_store.contacts(db)
        self.automation.scripts = scripts_store.scripts(db)
        self.automation.arm()
        if merged.docked is not None:
            self.desk.docked = merged.docked
            self.desk.dialer = self.desk.dialer or merged.docked
        if merged.home is not None:
            self.desk.home_cols = merged.home
        self.prefs.reload()
