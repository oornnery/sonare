"""Export and import the whole configuration in a .zip.

```
sonare-config.zip
├── manifest.toml     format, format version, Sonare version, date
├── config.toml       [app] [settings] [appearance] [[accounts]] [[variables]] [[webhooks]]
├── contacts.toml     [[contacts]]
├── scripts/<id>.json one script per file (the same JSON as Scripts > Export)
└── secrets.enc       passwords and secret values, only when exported with a passphrase
```

Without a passphrase no password goes in: they stay in this machine's vault, and the export says how
many were left out.
The JSON .zip of versions 0.0.x (`manifest.json`) is still read.
"""

from __future__ import annotations

import json
import time
import tomllib
import zipfile
import zlib
from dataclasses import asdict, dataclass, replace
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

from sonare import __version__, i18n
from sonare.automation import store as scripts_store
from sonare.automation.check import dump
from sonare.contacts import store as contacts_store
from sonare.desk import layout
from sonare.i18n import t
from sonare.paths import data_dir
from sonare.settings import prefs as prefs_mod
from sonare.settings import secrets as secrets_mod
from sonare.settings import variables as vars_mod
from sonare.settings import webhooks as hooks_mod
from sonare.settings.sections import LOCAL_PREFS, Bundle, parse
from sonare.settings.state import look_of
from sonare.settings.tomlfile import dumps

if TYPE_CHECKING:
    from sonare.storage import Store
    from sonare.vault import Vault

FORMAT, VERSION = 'sonare-config', 1
MANIFEST, CONFIG, CONTACTS, SCRIPTS = 'manifest.toml', 'config.toml', 'contacts.toml', 'scripts/'
SECRETS = 'secrets.enc'
LEGACY_JSON = ('manifest.json', 'accounts.json', 'prefs.json', 'variables.json', 'webhooks.json')
ZIP_LIMIT = 16 * 1024 * 1024  # bytes of the .zip
MEMBER_LIMIT = 4 * 1024 * 1024  # bytes of each file inside, already decompressed
TOTAL_LIMIT = 16 * 1024 * 1024  # bytes of everything, decompressed
MAX_MEMBERS = 1000


class BundleError(ValueError):
    """A file that is not a Sonare configuration, or is damaged, or is too large."""


@dataclass(frozen=True)
class Exported:
    accounts: int
    variables: int
    webhooks: int
    contacts: int
    scripts: int
    secrets: int  # passwords and secret values: in the file, or left in this machine's vault


# ---------------------------------------------------------------- export


def write(store: Store, vault: Vault, target: Path, passphrase: str | None = None) -> Exported:
    """Writes the .zip to `target`; the passwords go in only with a `passphrase`.
    Raises `OSError` if it cannot write."""
    db = store.db
    contacts_store.create(db)
    scripts_store.create(db)
    accounts, variables = store.accounts(), vars_mod.load(store)
    hooks, contacts = hooks_mod.load(store), contacts_store.contacts(db)
    scripts = scripts_store.scripts(db)
    envs = vars_mod.environments(store)
    parts = {
        MANIFEST: dumps(
            {
                'format': FORMAT,
                'format_version': VERSION,
                'app_version': __version__,
                'created': time.strftime('%Y-%m-%dT%H:%M:%S'),
            }
        ),
        CONFIG: dumps(_config(store, accounts, variables, hooks, envs)),
        CONTACTS: dumps({'contacts': [_contact(c) for c in contacts]}),
    }
    parts |= {f'{SCRIPTS}{s.id}.json': dump(s) for s in scripts}
    files = {name: text.encode() for name, text in parts.items()}
    secrets = secrets_mod.collect(vault, accounts, variables, envs)
    if bool(passphrase):  # an empty one never encrypts
        files[SECRETS] = secrets_mod.seal(secrets, passphrase, files)
    part = target.with_name(target.name + '.part')
    try:
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)
    return Exported(
        len(accounts), len(variables), len(hooks), len(contacts), len(scripts), len(secrets)
    )


def config_path() -> Path:
    """Where Settings writes the editable copy of the configuration."""
    return data_dir() / CONFIG


def config_text(store: Store) -> str:
    """The `config.toml` of an export, alone: no passwords, no secret values."""
    accounts, variables = store.accounts(), vars_mod.load(store)
    hooks, envs = hooks_mod.load(store), vars_mod.environments(store)
    return dumps(_config(store, accounts, variables, hooks, envs))


def _config(store: Store, accounts, variables, hooks, envs) -> dict[str, Any]:
    prefs = {k: v for k, v in asdict(prefs_mod.load(store)).items() if k not in LOCAL_PREFS}
    return {
        'app': {
            'language': i18n.chosen(),
            'dialer_docked': store.get('dialer_docked') == '1',
            'home_layout': layout.load(store.get('home_layout')),
            'environments': list(envs[1:]),
        },
        'settings': prefs,
        'appearance': asdict(look_of(store)),
        'accounts': [asdict(a) for a in accounts],
        'variables': [
            {'name': v.name, 'kind': v.kind} | ({'values': dict(v.values)} if v.values else {})
            for v in variables
        ],
        'webhooks': [asdict(h) for h in hooks],
    }


def _contact(c: contacts_store.Contact) -> dict[str, Any]:
    """No id (it belongs to this machine), no presence or BLF (this machine's subscriptions)."""
    return {
        'name': c.name,
        'numbers': list(c.numbers),
        'labels': list(c.labels),
        'company': c.company,
        'email': c.email,
        'notes': c.notes,
        'tags': list(c.tags),
        'favorite': c.favorite,
        'account': c.account,
    }


def count_secrets(store: Store, vault: Vault) -> int:
    """How many passwords and secret values an export would leave out. Raises `KeyringError` when
    the vault does not answer."""
    return len(
        secrets_mod.collect(
            vault,
            store.accounts(),
            vars_mod.load(store),
            vars_mod.environments(store),
            strict=True,
        )
    )


# ---------------------------------------------------------------- import


def read(source: Path) -> Bundle:
    """Reads and validates the .zip (or a lone `config.toml`) without touching anything. Raises
    `BundleError` (or `OSError`) with the reason."""
    try:
        if source.suffix == '.toml':
            return _read_config_file(source)
        members = _members(source)
        if MANIFEST in members:
            return _read_toml(members)
        if 'manifest.json' in members:
            return _read_legacy(members)
    except BundleError:
        raise
    except (ValueError, RecursionError) as exc:  # a validator refused a whole part
        raise BundleError(str(exc)) from exc
    raise BundleError(t('Not a settings file exported by Sonare'))


def _read_config_file(source: Path) -> Bundle:
    """A lone `config.toml`: the settings of an export, without contacts and scripts."""
    if source.stat().st_size > MEMBER_LIMIT:
        raise BundleError(t('The file is too large for a settings file'))
    return parse(_toml(source.read_bytes(), source.name), {}, {})


def _members(source: Path) -> dict[str, bytes]:
    """The known files of the .zip. Nothing leaves the archive: names outside the pattern are
    refused."""
    if source.stat().st_size > ZIP_LIMIT:
        raise BundleError(t('The file is too large for a settings file'))
    try:
        with zipfile.ZipFile(source) as archive:
            infos = archive.infolist()
            _check_names([i.filename for i in infos])
            return _read_members(archive, [i for i in infos if _known(i.filename)])
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError) as exc:
        raise BundleError(t('Invalid file: {exc}', exc=exc)) from exc


def _check_names(names: list[str]) -> None:
    if len(names) > MAX_MEMBERS:
        raise BundleError(t('Too many files inside the .zip'))
    if len(set(names)) != len(names):
        raise BundleError(t('The .zip repeats a file'))
    for name in names:
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name or '\0' in name:
            raise BundleError(t('Path refused inside the .zip: {name}', name=name[:60]))


def _known(name: str) -> bool:
    if name.startswith(SCRIPTS):
        return name.endswith('.json') and '/' not in name[len(SCRIPTS) :]
    return name in (MANIFEST, CONFIG, CONTACTS, SECRETS, *LEGACY_JSON)


def _read_members(archive: zipfile.ZipFile, infos: list[zipfile.ZipInfo]) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    total = 0
    for info in infos:
        with archive.open(info) as member:  # the header size can lie: reads with a cap
            data = member.read(MEMBER_LIMIT + 1)
        total += len(data)
        if len(data) > MEMBER_LIMIT or total > TOTAL_LIMIT:
            raise BundleError(t('A file inside the .zip is too large'))
        found[info.filename] = data
    return found


def _toml(data: bytes, name: str) -> dict[str, Any]:
    try:
        return tomllib.loads(data.decode('utf-8'))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise BundleError(t('{name} invalid: {exc}', name=name, exc=exc)) from exc


def _read_toml(members: dict[str, bytes]) -> Bundle:
    manifest = _toml(members[MANIFEST], MANIFEST)
    version = manifest.get('format_version')
    if manifest.get('format') != FORMAT or type(version) is not int or version < 1:
        raise BundleError(t('Not a settings file exported by Sonare'))
    if version > VERSION:
        raise BundleError(
            t('Unknown format {version}: update Sonare to import it', version=version)
        )
    if CONFIG not in members:
        raise BundleError(t('The .zip has no config.toml'))
    people = _toml(members[CONTACTS], CONTACTS) if CONTACTS in members else {}
    scripts = {
        name[len(SCRIPTS) : -len('.json')]: data
        for name, data in members.items()
        if name.startswith(SCRIPTS)
    }
    bundle = parse(_toml(members[CONFIG], CONFIG), people, scripts)
    return replace(
        bundle,
        created=_text(manifest, 'created'),
        app_version=_text(manifest, 'app_version'),
        locked=SECRETS in members,
    )


def read_locked(source: Path, passphrase: str) -> tuple[Bundle, secrets_mod.Secrets]:
    """An exported .zip and its passwords, from one reading of the file, so the settings checked
    are the ones used. Raises `ValueError` or `OSError` with the reason."""
    members = _members(source)
    if MANIFEST not in members:
        raise BundleError(t('Not a settings file exported by Sonare'))
    found = _read_toml(members)
    return found, secrets_mod.unseal(members.pop(SECRETS, b''), passphrase, members)


def _text(data: dict[str, Any], key: str) -> str:
    value = data.get(key, '')
    return value if isinstance(value, str) else ''


def _json(data: bytes, name: str) -> Any:
    try:
        return json.loads(data.decode('utf-8'))
    except (ValueError, RecursionError) as exc:
        raise BundleError(t('{name} invalid: {exc}', name=name, exc=exc)) from exc


def _read_legacy(members: dict[str, bytes]) -> Bundle:
    """The JSON .zip of versions 0.0.x: the same parts, in separate files."""
    manifest = _json(members['manifest.json'], 'manifest.json')
    if not isinstance(manifest, dict) or manifest.get('format') != FORMAT:
        raise BundleError(t('Not a settings file exported by Sonare'))
    if manifest.get('version') != 1:
        raise BundleError(t('Exported by another version of Sonare'))
    config = {
        key: _json(members[f'{file}.json'], f'{file}.json')
        for key, file in (
            ('settings', 'prefs'),
            ('accounts', 'accounts'),
            ('variables', 'variables'),
            ('webhooks', 'webhooks'),
        )
        if f'{file}.json' in members
    }
    return replace(parse(config, {}, {}), legacy=True, created=_text(manifest, 'created'))
