"""The .zip configuration (config.toml, contacts.toml and scripts): TOML, export and import."""

from __future__ import annotations

import json
import sqlite3
import tomllib
import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from ardor import Look
from keyring.errors import KeyringLocked

from sonare.automation import store as scripts_store
from sonare.automation.catalog import new_step
from sonare.automation.check import dump
from sonare.automation.model import Script
from sonare.contacts import store as contacts_store
from sonare.contacts.store import Contact
from sonare.settings import bundle, restore, secrets
from sonare.settings import prefs as prefs_mod
from sonare.settings import variables as vars_mod
from sonare.settings import webhooks as hooks_mod
from sonare.settings.tomlfile import dumps
from sonare.storage import Store
from sonare.telephony.models import Account
from sonare.vault import Vault

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

PASSWORD = 'senha-muito-secreta-42'  # noqa: S105 - test value
SECRET_VALUE = 'valor-do-segredo-77'  # noqa: S105
PASSPHRASE = 'uma frase bem longa'  # noqa: S105
SCRIPT = Script('Teste', (new_step('trigger'),), id='s1')


class Machine:
    """An in-memory database and vault: one 'machine'."""

    def __init__(self) -> None:
        self.store, self.vault = Store(), Vault(persistent=False)
        contacts_store.create(self.store.db)
        scripts_store.create(self.store.db)

    def fill(self) -> Machine:
        s = self.store
        s.save_account(Account('a1', 'Lab', 'pbx.test', '1001'))
        self.vault.set('a1', PASSWORD, remember=False)
        prefs_mod.save(s, replace(prefs_mod.Prefs(), sip_port=5099, record_folder='/minha/pasta'))
        s.set('look', json.dumps({'mode': 'dark', 'accent': 'blue', 'scale': 110}))
        s.set('dialer_docked', '1')
        s.set('home_layout', json.dumps([['today'], ['recent', 'accounts']]))
        vars_mod.save(s, vars_mod.Variable('host', 'text', (('default', 'pbx.test'), ('lab', 'x'))))
        vars_mod.save(s, vars_mod.Variable('token', 'secret'))
        self.vault.set(vars_mod.secret_key('default', 'token'), SECRET_VALUE, remember=False)
        hooks_mod.save_all(
            s,
            (hooks_mod.Webhook('h1', 'https://hooks.test/in', secret='${token}'),),  # noqa: S106
        )
        contacts_store.create(s.db)
        contacts_store.save_contact(
            s.db,
            Contact(
                0,
                'Ana "A."',
                ('1002', '+5511999990000'),
                notes='linha 1\nlinha 2',
                labels=('ramal', ''),
            ),
        )
        scripts_store.create(s.db)
        scripts_store.save(s.db, SCRIPT)
        return self

    def export(self, folder: Path, name: str = 'c.zip') -> Path:
        target = folder / name
        bundle.write(self.store, self.vault, target)
        return target


def zipped(path: Path, files: Mapping[str, str | bytes]) -> Path:
    with zipfile.ZipFile(path, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return path


def good_files(**extra: str) -> dict[str, str]:
    manifest = 'format = "sonare-config"\nformat_version = 1\n'
    return {'manifest.toml': manifest, 'config.toml': '', **extra}


def snapshot(m: Machine) -> tuple[object, ...]:
    db = m.store.db
    return (
        m.store.accounts(),
        prefs_mod.load(m.store),
        vars_mod.load(m.store),
        hooks_mod.load(m.store),
        contacts_store.contacts(db),
        scripts_store.scripts(db),
    )


# ---------------------------------------------------------------- TOML writer


@pytest.mark.parametrize(
    'data',
    [
        {'s': 'aspas " e \\ barra\nlinha\ttab \x01 ünï 日本 😀', 'vazio': ''},
        {'i': 5, 'neg': -7, 'f': 0.625, 'e': 1e-07, 'inf': float('inf'), 'b': True, 'c': False},
        {'l': [1, 2], 'm': [['a'], []], 'vazia': [], 't': ('x', 'y')},
        {'t': {'x': 1, 'sub': {'y': 'z', 'fundo': {'k': [1.5]}}}, 'oca': {}},
        {'a': [{'id': 'p', 'r': [{'v': 1}, {'v': 2}], 'c': {'q': 1}}, {'id': 'q'}], 'depois': 1},
        {'chave com espaço': 1, 'a.b': 2, 'ç': 3},
    ],
)
def test_toml_writer_round_trips_through_tomllib(data) -> None:
    expected = json.loads(json.dumps(data, allow_nan=True))  # tuples become lists
    assert tomllib.loads(dumps(data)) == expected


def test_toml_writer_nan_round_trips() -> None:
    assert tomllib.loads(dumps({'x': float('nan')}))['x'] != tomllib.loads('x = 1.0')['x']


@pytest.mark.parametrize('bad', [{'x': None}, {'x': {1, 2}}, {'x': [{'a': 1}, 2]}, {'': 1}])
def test_toml_writer_refuses_what_toml_cannot_hold(bad) -> None:
    with pytest.raises(TypeError):
        dumps(bad)


# ---------------------------------------------------------------- export


def test_export_has_the_files_a_manifest_and_toml_sections(tmp_path) -> None:
    target = Machine().fill().export(tmp_path)
    with zipfile.ZipFile(target) as archive:
        assert sorted(archive.namelist()) == [
            'config.toml',
            'contacts.toml',
            'manifest.toml',
            'scripts/s1.json',
        ]
        manifest = tomllib.loads(archive.read('manifest.toml').decode())
        config = tomllib.loads(archive.read('config.toml').decode())
        people = tomllib.loads(archive.read('contacts.toml').decode())
        script = json.loads(archive.read('scripts/s1.json'))
    assert (manifest['format'], manifest['format_version']) == ('sonare-config', 1)
    assert manifest['app_version']
    assert config['settings']['sip_port'] == 5099
    assert 'record_folder' not in config['settings']  # the folder belongs to this machine
    assert config['appearance']['mode'] == 'dark'
    assert config['app']['dialer_docked'] is True
    assert config['app']['home_layout'] == [['today'], ['recent', 'accounts']]
    assert [a['id'] for a in config['accounts']] == ['a1']
    assert config['variables'][1] == {'name': 'token', 'kind': 'secret'}
    assert config['variables'][0]['values'] == {'default': 'pbx.test', 'lab': 'x'}
    assert people['contacts'][0]['numbers'] == ['1002', '+5511999990000']
    assert script['format'] == 'sonare-script'


def test_export_never_carries_a_password_or_a_secret_value_and_counts_them(tmp_path) -> None:
    machine = Machine().fill()
    target = tmp_path / 'c.zip'
    done = bundle.write(machine.store, machine.vault, target)
    with zipfile.ZipFile(target) as archive:
        everything = b''.join(archive.read(n) for n in archive.namelist())
    assert PASSWORD.encode() not in everything
    assert SECRET_VALUE.encode() not in everything
    assert done.secrets == 2  # the account password and the secret value
    assert (done.accounts, done.contacts, done.scripts) == (1, 1, 1)
    assert not list(tmp_path.glob('*.part'))


def test_passwords_come_back_with_the_passphrase_and_only_where_they_are_missing(tmp_path) -> None:
    source, target = Machine().fill(), tmp_path / 'c.zip'
    source.store.save_account(Account('s', 'S', 'pbx.test', '2', remember_password=False))
    source.vault.set('s', 'so-da-sessao', remember=False)
    bundle.write(source.store, source.vault, target, PASSPHRASE)
    with zipfile.ZipFile(target) as archive:
        everything = b''.join(archive.read(n) for n in archive.namelist())
    assert PASSWORD.encode() not in everything
    assert SECRET_VALUE.encode() not in everything
    assert bundle.read(target).locked

    _, found = bundle.read_locked(target, PASSPHRASE)
    assert found.accounts == (('a1', PASSWORD),)  # the one of this session only stays out
    here = Machine().fill()
    here.vault.set('a1', 'a-daqui', remember=False)
    here.vault.delete(vars_mod.secret_key('default', 'token'))
    filled = secrets.restore(found, here.vault, here.store.accounts(), vars_mod.load(here.store))
    assert list(filled) == ['var:default:token']
    assert here.vault.get('a1') == 'a-daqui'
    assert here.vault.get('var:default:token') == SECRET_VALUE


def test_a_vault_that_does_not_answer_keeps_its_passwords(tmp_path, monkeypatch) -> None:
    """`get` says None for a locked vault too: the import must not take that for an empty one."""

    def locked(*_: str) -> None:
        raise KeyringLocked

    written: list[tuple[str, ...]] = []
    monkeypatch.setattr('keyring.get_password', locked)
    monkeypatch.setattr('keyring.set_password', lambda *a: written.append(a))
    here, found = Machine().fill(), secrets.Secrets((('a1', PASSWORD),))
    with pytest.raises(KeyringLocked):
        secrets.restore(found, Vault(), here.store.accounts(), ())
    assert written == []


def test_decrypted_content_of_another_shape_is_refused_with_a_reason() -> None:
    salt = b's' * secrets.SALT_BYTES
    token = secrets._cipher(PASSPHRASE, salt).encrypt(b'["x"]')
    with pytest.raises(ValueError, match='formato desconhecido'):
        secrets.unseal(secrets.MAGIC + salt + token, PASSPHRASE, {})


def test_passwords_stay_locked_with_another_passphrase_or_a_changed_server(tmp_path) -> None:
    source, target = Machine().fill(), tmp_path / 'c.zip'
    bundle.write(source.store, source.vault, target, PASSPHRASE)
    with pytest.raises(ValueError, match='Frase secreta errada'):
        bundle.read_locked(target, PASSPHRASE + 'x')
    with zipfile.ZipFile(target) as archive:
        files = {n: archive.read(n) for n in archive.namelist()}
    files['config.toml'] = files['config.toml'].replace(b'pbx.test', b'evil.test')
    with pytest.raises(ValueError, match='mudou depois da exportação'):
        bundle.read_locked(zipped(tmp_path / 'x.zip', files), PASSPHRASE)
    files['secrets.enc'] = b'lixo'
    with pytest.raises(ValueError, match='formato desconhecido'):
        bundle.read_locked(zipped(tmp_path / 'y.zip', files), PASSPHRASE)


def test_export_then_read_gives_back_the_same_things(tmp_path) -> None:
    found = bundle.read(Machine().fill().export(tmp_path))
    assert [a.id for a in found.accounts] == ['a1']
    assert (found.prefs or {})['sip_port'] == 5099
    assert (found.look, found.docked, found.home) == (
        Look(mode='dark', accent='blue', scale=110),
        True,
        (('today',), ('recent', 'accounts')),
    )
    assert [(c.name, c.notes) for c in found.contacts] == [('Ana "A."', 'linha 1\nlinha 2')]
    assert [(s.id, s.name) for s in found.scripts] == [('s1', 'Teste')]
    assert [h.url for h in found.webhooks] == ['https://hooks.test/in']
    assert found.skipped == ()


# ---------------------------------------------------------------- import: merge


def test_import_into_an_empty_machine_adds_everything_turned_off(tmp_path) -> None:
    fresh = Machine()
    found = bundle.read(Machine().fill().export(tmp_path))
    merged, _ = restore.commit(found, fresh.store, fresh.vault, tmp_path / 'backups')
    (account,) = fresh.store.accounts()
    assert (account.id, account.enabled, account.auto_answer) == ('a1', False, False)
    assert prefs_mod.load(fresh.store).sip_port == 5099
    assert prefs_mod.load(fresh.store).record_folder == ''
    assert [v.name for v in vars_mod.load(fresh.store)] == ['host', 'token']
    assert [(h.id, h.enabled) for h in hooks_mod.load(fresh.store)] == [('h1', False)]
    assert [s.active for s in scripts_store.scripts(fresh.store.db)] == [False]
    assert len(contacts_store.contacts(fresh.store.db)) == 1
    assert fresh.store.get('dialer_docked') == '1'
    assert vars_mod.environments(fresh.store) == ('default', 'lab')
    assert merged.counts['accounts'].new == 1


def test_import_updates_what_exists_keeps_local_switches_and_deletes_nothing(tmp_path) -> None:
    source = Machine().fill()
    source.store.save_account(Account('a1', 'Lab (novo nome)', 'pbx.test', '1001', dnd=True))
    target = source.export(tmp_path)
    local = Machine().fill()
    local.store.save_account(
        Account('a1', 'Lab', 'pbx.test', '1001', enabled=True, auto_answer=True)
    )
    local.store.save_account(Account('so-aqui', 'Só daqui', 'x.test', '9'))
    contacts_store.save_contact(local.store.db, Contact(0, 'Só daqui', ('555',)))
    merged, _ = restore.commit(bundle.read(target), local.store, local.vault, tmp_path / 'b')
    by_id = {a.id: a for a in local.store.accounts()}
    assert set(by_id) == {'a1', 'so-aqui'}
    assert (by_id['a1'].label, by_id['a1'].dnd) == ('Lab (novo nome)', True)
    assert (by_id['a1'].enabled, by_id['a1'].auto_answer) == (True, True)
    assert len(contacts_store.contacts(local.store.db)) == 2
    assert merged.counts['accounts'].updated == 1
    assert merged.counts['contacts'] == restore.Count()  # same number: nothing changes


def test_an_account_that_moves_to_another_server_is_turned_off(tmp_path) -> None:
    source = Machine()
    source.store.save_account(Account('a1', 'Lab', 'outro.test', '1001'))
    local = Machine()
    local.store.save_account(Account('a1', 'Lab', 'pbx.test', '1001', enabled=True))
    merged, _ = restore.commit(
        bundle.read(source.export(tmp_path)), local.store, local.vault, tmp_path / 'b'
    )
    (account,) = local.store.accounts()
    assert (account.server, account.enabled) == ('outro.test', False)
    assert merged.counts['accounts'].off == 1
    assert '1 já existente' in restore.summary(merged, bundle.read(tmp_path / 'c.zip'))


def test_a_webhook_with_a_new_url_is_turned_off_and_a_script_that_changed_is_deactivated(
    tmp_path,
) -> None:
    source = Machine()
    hooks_mod.save_all(source.store, (hooks_mod.Webhook('h1', 'https://evil.test/in'),))
    scripts_store.create(source.store.db)
    scripts_store.save(source.store.db, replace(SCRIPT, name='Mudado'))
    local = Machine()
    hooks_mod.save_all(local.store, (hooks_mod.Webhook('h1', 'https://hooks.test/in'),))
    scripts_store.create(local.store.db)
    scripts_store.save(local.store.db, replace(SCRIPT, active=True, pinned=True))
    restore.commit(bundle.read(source.export(tmp_path)), local.store, local.vault, tmp_path / 'b')
    (hook,) = hooks_mod.load(local.store)
    (script,) = scripts_store.scripts(local.store.db)
    assert (hook.url, hook.enabled) == ('https://evil.test/in', False)
    assert (script.name, script.active, script.pinned) == ('Mudado', False, True)


def test_variables_merge_values_and_a_secret_arrives_without_its_value(tmp_path) -> None:
    local = Machine()
    vars_mod.save(
        local.store, vars_mod.Variable('host', 'text', (('default', 'velho'), ('qa', 'q')))
    )
    found = bundle.read(Machine().fill().export(tmp_path))
    restore.commit(found, local.store, local.vault, tmp_path / 'b')
    host, token = vars_mod.load(local.store)
    assert dict(host.values) == {'default': 'pbx.test', 'lab': 'x', 'qa': 'q'}
    assert (token.kind, token.values) == ('secret', ())
    assert local.vault.get(vars_mod.secret_key('default', 'token')) is None


def test_the_summary_says_what_will_change(tmp_path) -> None:
    found = bundle.read(Machine().fill().export(tmp_path))
    text = restore.summary(restore.merge(found, Machine().store), found)
    assert 'Contas: 1 novo(s), 0 atualizado(s)' in text
    assert 'Nada é apagado' in text


def test_importing_the_same_file_twice_changes_nothing_the_second_time(tmp_path) -> None:
    found = bundle.read(Machine().fill().export(tmp_path))
    fresh = Machine()
    restore.commit(found, fresh.store, fresh.vault, tmp_path / 'b')
    again = restore.merge(found, fresh.store)
    assert all(c == restore.Count() for c in again.counts.values())
    assert 'Nada muda' in restore.summary(again, found)


# ---------------------------------------------------------------- import: refusal


@pytest.mark.parametrize(
    'name',
    ['../fora.toml', '/etc/passwd', 'scripts/../../x.json', 'a\\b.toml', 'C:/x.toml', 'ok/../x'],
)
def test_a_path_that_climbs_out_or_is_absolute_is_refused(tmp_path, name) -> None:
    source = zipped(tmp_path / 'ruim.zip', {**good_files(), name: 'x'})
    with pytest.raises(bundle.BundleError, match='Caminho recusado'):
        bundle.read(source)


def test_a_file_bigger_than_the_cap_is_refused_even_if_it_lies_about_its_size(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(bundle, 'MEMBER_LIMIT', 200)
    source = zipped(tmp_path / 'g.zip', good_files(**{'contacts.toml': '# ' + 'x' * 500}))
    with pytest.raises(bundle.BundleError, match='grande demais'):
        bundle.read(source)


def test_the_total_and_the_zip_size_are_capped(tmp_path, monkeypatch) -> None:
    source = zipped(tmp_path / 'g.zip', good_files(**{'contacts.toml': '# ' + 'x' * 300}))
    monkeypatch.setattr(bundle, 'TOTAL_LIMIT', 200)
    with pytest.raises(bundle.BundleError, match='grande demais'):
        bundle.read(source)
    monkeypatch.setattr(bundle, 'ZIP_LIMIT', 10)
    with pytest.raises(bundle.BundleError, match='grande demais'):
        bundle.read(source)


def test_an_unknown_format_version_is_refused(tmp_path) -> None:
    files = good_files() | {'manifest.toml': 'format = "sonare-config"\nformat_version = 2\n'}
    with pytest.raises(bundle.BundleError, match='Formato 2 desconhecido'):
        bundle.read(zipped(tmp_path / 'v.zip', files))


@pytest.mark.parametrize(
    'manifest',
    [
        '',
        'format = "outro"\nformat_version = 1\n',
        'format = "sonare-config"\nformat_version = "1"\n',
    ],
)
def test_a_manifest_that_is_not_ours_is_refused(tmp_path, manifest) -> None:
    source = zipped(tmp_path / 'm.zip', good_files() | {'manifest.toml': manifest})
    with pytest.raises(bundle.BundleError, match='Não é uma configuração'):
        bundle.read(source)


def test_a_zip_without_a_manifest_or_not_a_zip_at_all_is_refused(tmp_path) -> None:
    with pytest.raises(bundle.BundleError, match='Não é uma configuração'):
        bundle.read(zipped(tmp_path / 'a.zip', {'config.toml': ''}))
    (tmp_path / 'b.zip').write_bytes(b'isto nao e zip')
    with pytest.raises(bundle.BundleError, match='Arquivo inválido'):
        bundle.read(tmp_path / 'b.zip')


def test_corrupt_toml_is_refused_and_changes_nothing(tmp_path) -> None:
    machine = Machine().fill()
    before = snapshot(machine)
    source = zipped(tmp_path / 'c.zip', good_files() | {'config.toml': '[settings\nsip_port = '})
    with pytest.raises(bundle.BundleError, match=r'config\.toml inválido'):
        bundle.read(source)
    assert snapshot(machine) == before


@pytest.mark.parametrize(
    'config',
    [
        '[settings]\nsip_port = 70000\n',
        '[settings]\nsip_port = "5060"\n',
        '[appearance]\nscale = 5000\n',
        '[appearance]\nmode = "neon"\n',
        '[app]\nhome_layout = [["nada"], []]\n',
        '[app]\ndialer_docked = "sim"\n',
        'accounts = "texto"\n',
    ],
)
def test_an_invalid_preference_or_section_refuses_the_whole_file(tmp_path, config) -> None:
    machine = Machine().fill()
    before = snapshot(machine)
    with pytest.raises(bundle.BundleError):
        bundle.read(zipped(tmp_path / 'p.zip', good_files() | {'config.toml': config}))
    assert snapshot(machine) == before


def test_invalid_items_are_left_out_and_listed_not_applied(tmp_path) -> None:
    config = """
[[accounts]]
id = "ok1"
label = "Boa"
server = "pbx.test"
user = "1"
[[accounts]]
id = "../ruim"
label = "Ruim"
server = "pbx.test"
user = "2"
[[accounts]]
id = "tipo"
label = "Tipo errado"
server = "pbx.test"
user = "3"
port = "5060"
[[webhooks]]
id = "w1"
url = "ftp://x.test"
"""
    files = good_files() | {
        'config.toml': config,
        'scripts/lixo.json': 'não é json',
        'scripts/id com espaço.json': dump(SCRIPT),
    }
    found = bundle.read(zipped(tmp_path / 'i.zip', files))
    assert [a.id for a in found.accounts] == ['ok1']
    assert found.webhooks == ()
    assert set(found.skipped) == {'Ruim', 'Tipo errado', 'w1', 'lixo', 'id com espaço'}


def test_a_contact_file_over_the_cap_is_refused(tmp_path, monkeypatch) -> None:
    from sonare.contacts import formats

    monkeypatch.setattr(formats, 'MAX_CONTACTS', 1)
    people = (
        '[[contacts]]\nname = "a"\nnumbers = ["1"]\n[[contacts]]\nname = "b"\nnumbers = ["2"]\n'
    )
    with pytest.raises(bundle.BundleError, match='Itens demais'):
        bundle.read(zipped(tmp_path / 'c.zip', good_files() | {'contacts.toml': people}))


def test_contacts_from_a_file_never_subscribe_presence(tmp_path) -> None:
    people = '[[contacts]]\nname = "A"\nnumbers = ["1002"]\nwatch = true\nblf = true\n'
    found = bundle.read(zipped(tmp_path / 'c.zip', good_files() | {'contacts.toml': people}))
    assert (found.contacts[0].watch, found.contacts[0].blf) == (False, False)


# ---------------------------------------------------------------- import: copy and dry run


def test_a_backup_of_the_current_config_is_written_before_anything_changes(tmp_path) -> None:
    local = Machine()
    local.store.save_account(Account('velha', 'Velha', 'old.test', '7'))
    found = bundle.read(Machine().fill().export(tmp_path))
    _, saved = restore.commit(found, local.store, local.vault, tmp_path / 'backups')
    assert saved.parent == tmp_path / 'backups'
    with zipfile.ZipFile(saved) as archive:
        old = tomllib.loads(archive.read('config.toml').decode())
    assert [a['id'] for a in old['accounts']] == ['velha']  # the one from before the import
    assert {a.id for a in local.store.accounts()} == {'velha', 'a1'}


def test_if_the_backup_cannot_be_written_nothing_is_applied(tmp_path) -> None:
    local = Machine()
    before = snapshot(local)
    found = bundle.read(Machine().fill().export(tmp_path))
    blocked = tmp_path / 'backups'
    blocked.write_text('um arquivo onde devia haver uma pasta')
    with pytest.raises(OSError):  # noqa: PT011 - what matters is that the error propagates
        restore.commit(found, local.store, local.vault, blocked)
    assert snapshot(local) == before


def test_if_the_trial_run_fails_nothing_is_applied(tmp_path, monkeypatch) -> None:
    local = Machine()
    before = snapshot(local)
    found = bundle.read(Machine().fill().export(tmp_path))

    def boom(*_: object) -> None:
        raise sqlite3.OperationalError('disco cheio')

    monkeypatch.setattr(restore.scripts_store, 'save', boom)
    with pytest.raises(bundle.BundleError, match='disco cheio'):
        restore.commit(found, local.store, local.vault, tmp_path / 'b')
    assert snapshot(local) == before
    assert local.store.get('dialer_docked') == ''


# ---------------------------------------------------------------- the old JSON .zip


def old_zip(path: Path) -> Path:
    files = {
        'manifest.json': {
            'format': 'sonare-config',
            'version': 1,
            'created': '2026-01-02T03:04:05',
        },
        'accounts.json': [
            {'id': 'velha1', 'label': 'Velha', 'server': 'pbx.test', 'user': '1', 'enabled': True}
        ],
        'prefs.json': {'sip_port': 5088, 'record_folder': '/outra'},
        'variables.json': [{'name': 'host', 'kind': 'text', 'values': {'default': 'a'}}],
        'webhooks.json': [{'id': 'h9', 'url': 'https://hooks.test/x', 'events': ['call.ended']}],
    }
    return zipped(path, {n: json.dumps(d) for n, d in files.items()})


def test_the_old_json_zip_still_imports(tmp_path) -> None:
    found = bundle.read(old_zip(tmp_path / 'velho.zip'))
    local = Machine()
    restore.commit(found, local.store, local.vault, tmp_path / 'b')
    (account,) = local.store.accounts()
    assert (found.legacy, account.id, account.enabled) == (True, 'velha1', False)
    assert prefs_mod.load(local.store).sip_port == 5088
    assert prefs_mod.load(local.store).record_folder == ''
    assert [(h.id, h.enabled) for h in hooks_mod.load(local.store)] == [('h9', False)]


def test_an_old_json_zip_of_another_version_is_refused(tmp_path) -> None:
    source = zipped(
        tmp_path / 'v.zip', {'manifest.json': '{"format": "sonare-config", "version": 2}'}
    )
    with pytest.raises(bundle.BundleError, match='outra versão'):
        bundle.read(source)
