"""Handlers to export and import the configuration. `Sonare` inherits from here (they touch the
accounts)."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import confirm, open_file, open_path, save_file, toast

from sonare import i18n
from sonare.accounts.handlers import AccountView, initial_status
from sonare.automation import store as scripts_store
from sonare.contacts import store as contacts_store
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import bundle, restore, suggest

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
        prefs: SettingsState
        contacts: ContactsState
        automation: AutomationState
        desk: DeskState

        def _reopen(self, account: Account) -> None: ...

    def export_config(self) -> None:
        name = f'sonare-config-{time.strftime("%Y-%m-%d")}.zip'
        save_file(ConfigMixin.write_config, name=name, types=TYPES)

    def write_config(self, path: str | tuple[str, ...]) -> None:
        target = Path(path[0] if isinstance(path, tuple) else path)
        services = rt()
        try:
            done = bundle.write(services.store, services.vault, target)
        except (OSError, ValueError) as exc:
            toast(t('Could not export'), description=str(exc), tone='destructive')
            return
        left = t(" · {n} password(s) and secret(s) stayed in this machine's vault", n=done.secrets)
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
        own = source == bundle.config_path()
        confirm(
            restore.summary(merged, found),
            ConfigMixin.apply_config,
            value=str(source),
            title=t('Save config.toml?') if own else t('Import the configuration?'),
            yes=t('Save') if own else t('Import'),
            no=t('Cancel'),
        )

    def apply_config(self, path: str) -> None:
        services = rt()
        folder = Path(self.prefs.default_folder_path).parent / 'backups'
        try:  # the file is read again: it may have changed since the question
            found = bundle.read(Path(path))
            merged, saved = restore.commit(found, services.store, services.vault, folder)
        except (OSError, ValueError, sqlite3.Error) as exc:
            toast(t('Import refused'), description=str(exc), tone='destructive')
            return
        self._refresh(merged)
        if Path(path) == bundle.config_path():
            self.prefs.config_draft = None
        if found.language and found.language != i18n.chosen():
            i18n.choose(found.language)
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
