"""Account passwords: in the system vault when there is one; otherwise, only in memory for this
session."""

from __future__ import annotations

import logging

import keyring
from keyring.errors import KeyringError, NoKeyringError

log = logging.getLogger(__name__)
SERVICE = 'sonare'


class Vault:
    def __init__(self, *, persistent: bool = True, prefix: str = '') -> None:
        self._prefix = prefix  # keeps the secrets of one profile apart from another's
        self.persistent = persistent  # False: never touches the vault (tests, or the user's choice)
        self._session: dict[str, str] = {}

    def get(self, account_id: str) -> str | None:
        if account_id in self._session:
            return self._session[account_id]
        if not self.persistent:
            return None
        try:
            return keyring.get_password(SERVICE, self._prefix + account_id)
        except KeyringError:
            log.warning('system keyring unavailable; the password must be typed again')
            return None

    def lacks(self, key: str) -> bool:
        """Whether nothing is stored under `key`. Raises `KeyringError` when the vault does not
        answer (locked), which `get` cannot tell from an empty one."""
        if key in self._session:
            return False
        if not self.persistent:
            return True
        try:
            return keyring.get_password(SERVICE, self._prefix + key) is None
        except NoKeyringError:
            return True

    def set(self, account_id: str, password: str, *, remember: bool) -> bool:
        """Stores the password; False when it stayed only in the session (no vault or no
        `remember`)."""
        self._session[account_id] = password
        if not (remember and self.persistent):
            self._forget(account_id)
            return False
        try:
            keyring.set_password(SERVICE, self._prefix + account_id, password)
        except KeyringError:
            log.warning('system keyring unavailable; the password lasts only for this session')
            return False
        return True

    def delete(self, account_id: str) -> None:
        self._session.pop(account_id, None)
        self._forget(account_id)

    def _forget(self, account_id: str) -> None:
        if not self.persistent:
            return
        try:
            if keyring.get_password(SERVICE, self._prefix + account_id) is not None:
                keyring.delete_password(SERVICE, self._prefix + account_id)
        except KeyringError:
            log.warning('system keyring unavailable; nothing to delete')
