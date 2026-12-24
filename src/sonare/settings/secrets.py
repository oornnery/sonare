"""The passwords and secret values of an export, encrypted with a passphrase.

`secrets.enc` = magic, salt, Fernet token (AES-CBC with HMAC-SHA256), with a key from scrypt. Inside
goes the hash of every other file of the .zip: passwords exported for one server must not open next
to a `config.toml` that somebody pointed at another.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from sonare.i18n import t
from sonare.settings import variables as vars_mod

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from sonare.telephony.models import Account
    from sonare.vault import Vault

MAGIC = b'sonare-secrets-1\n'
SALT_BYTES = 16
SCRYPT_N = 2**17  # 128 MB and some tenths of a second per try; fixed here, never read from the file
MIN_PASSPHRASE = 12


@dataclass(frozen=True)
class Secrets:
    accounts: tuple[tuple[str, str], ...] = ()  # (account id, password)
    variables: tuple[tuple[str, str, str], ...] = ()  # (environment, name, value)

    def __len__(self) -> int:
        return len(self.accounts) + len(self.variables)


def collect(
    vault: Vault,
    accounts: Iterable[Account],
    variables: Iterable[vars_mod.Variable],
    envs: Iterable[str],
    *,
    strict: bool = False,
) -> Secrets:
    """What the vault keeps. A password meant to last only this session stays out. `strict` raises
    `KeyringError` when the vault does not answer, instead of finding nothing."""

    def saved(key: str) -> str | None:
        return None if strict and vault.lacks(key) else vault.get(key)

    envs = tuple(envs)
    names = [v.name for v in variables if v.kind == 'secret']
    found = ((a.id, saved(a.id)) for a in accounts if a.register and a.remember_password)
    values = ((e, n, saved(vars_mod.secret_key(e, n))) for n in names for e in envs)
    return Secrets(
        tuple((i, p) for i, p in found if p is not None),
        tuple((e, n, v) for e, n, v in values if v is not None),
    )


def digest(files: Mapping[str, bytes]) -> str:
    """One hash for the names and contents of `files`."""
    each = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    return hashlib.sha256(json.dumps(each, sort_keys=True).encode()).hexdigest()


def seal(secrets: Secrets, passphrase: str, files: Mapping[str, bytes]) -> bytes:
    salt = os.urandom(SALT_BYTES)
    body = {
        'files': digest(files),
        'accounts': secrets.accounts,
        'variables': secrets.variables,
    }
    return MAGIC + salt + _cipher(passphrase, salt).encrypt(json.dumps(body).encode())


def unseal(data: bytes, passphrase: str, files: Mapping[str, bytes]) -> Secrets:
    """Raises `ValueError` with the reason: wrong passphrase, or files changed after the export."""
    if not data.startswith(MAGIC):
        raise ValueError(t('The passwords in the file are in an unknown format'))
    rest = data[len(MAGIC) :]
    salt, token = rest[:SALT_BYTES], rest[SALT_BYTES:]
    try:
        body = json.loads(_cipher(passphrase, salt).decrypt(token))
    except InvalidToken:
        raise ValueError(t('Wrong passphrase, or a damaged file')) from None
    try:
        same = body['files'] == digest(files)
        found = Secrets(
            tuple((str(i), str(p)) for i, p in body['accounts']),
            tuple((str(e), str(n), str(v)) for e, n, v in body['variables']),
        )
    except KeyError, TypeError, ValueError:
        raise ValueError(t('The passwords in the file are in an unknown format')) from None
    if not same:
        raise ValueError(t('The settings changed after the export: the passwords stay locked'))
    return found


def _cipher(passphrase: str, salt: bytes) -> Fernet:
    key = Scrypt(salt=salt, length=32, n=SCRYPT_N, r=8, p=1).derive(passphrase.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def restore(
    secrets: Secrets,
    vault: Vault,
    accounts: Iterable[Account],
    variables: Iterable[vars_mod.Variable],
) -> dict[str, bool]:
    """Fills in what this machine lacks: the vault keys, each with False when it lasts only this
    session for lack of a vault. A password already here stays: the copy made before an import
    cannot bring it back. Raises `KeyringError` when the vault does not answer."""
    remember = {a.id: a.remember_password for a in accounts if a.register}
    names = {v.name for v in variables if v.kind == 'secret'}
    wanted = [(i, p, remember[i]) for i, p in secrets.accounts if i in remember]
    wanted += [
        (vars_mod.secret_key(env, name), value, True)
        for env, name, value in secrets.variables
        if name in names
    ]
    # all the questions first: a vault that does not answer raises before anything is written
    lacking = [each for each in wanted if vault.lacks(each[0])]
    return {key: vault.set(key, value, remember=keep) or not keep for key, value, keep in lacking}
