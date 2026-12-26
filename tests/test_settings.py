"""The Settings page: preferences, variables, webhooks, appearance and the .zip configuration."""

import json
import time
import zipfile
from dataclasses import replace

import pytest

from sonare.settings import prefs as prefs_mod
from sonare.telephony.models import (
    DIRECT,
    Account,
    CallChanged,
    CallEnded,
    CallInfo,
    CallRecord,
    EngineStarted,
)

RUNNING = EngineStarted(('PCMA/8000/1', 'opus/48000/2'), '0.1.25')
CALL = CallInfo('c1', DIRECT, False, 'sip:1002@h', 'CONFIRMED', started_at=1.0, answered_at=2.0)
RECORD = CallRecord('c1', DIRECT, False, 'sip:1002@h', 1.0, 2.0, 30.0, 28.0, 200, 'OK', mos=2.1)


def section(desk, name: str) -> None:
    desk.ui.navigate('settings')
    desk.ui.click(f'section-{name}')


def pick(desk, key: str, answer) -> None:
    desk.ui.transport.file_answers.append(answer)
    desk.ui.click(key)
    time.sleep(0.05)
    desk.ui.settle()


@pytest.mark.parametrize(
    'name', ['variables', 'audio', 'network', 'recording', 'webhooks', 'general', 'appearance']
)
def test_every_section_renders(desk, name) -> None:
    desk.emit(RUNNING)
    section(desk, name)
    assert desk.ui.find('settings-section')


def test_network_save_reconnects_with_the_new_config_and_discard_restores(desk) -> None:
    section(desk, 'network')
    assert 'Tudo salvo' in desk.ui.texts()
    desk.ui.type('sip-port', '5090')
    desk.ui.type('bind-address', '127.0.0.1')
    desk.ui.type('stun', 'stun.test:3478\n')
    assert 'Você tem alterações não salvas' in desk.ui.texts()
    desk.ui.click('prefs-save')
    action, config, _ = desk.engine.commands[-1]
    assert action == 'reconnect'
    assert (config.sip_port, config.bind_address, config.stun) == (
        5090,
        '127.0.0.1',
        ('stun.test:3478',),
    )
    assert prefs_mod.load(desk.store).sip_port == 5090
    desk.ui.type('sip-port', 'abc')
    desk.ui.click('prefs-discard')
    assert desk.state.prefs.sip_port.value == '5090'


def test_invalid_pref_is_refused_with_the_reason(desk) -> None:
    section(desk, 'network')
    desk.ui.type('rtp-port', '40001')
    desk.ui.click('prefs-save')
    assert 'número par' in desk.state.prefs.error
    assert prefs_mod.load(desk.store).rtp_port == 40000


def test_codec_order_goes_to_the_engine(desk) -> None:
    desk.emit(RUNNING)
    section(desk, 'audio')
    desk.ui.change('codecs', ['opus', 'PCMA'])
    assert desk.engine.commands[-1] == ('switch codecs', ('opus', 'PCMA'))


def test_recording_scope_in_skips_outgoing_calls(desk) -> None:
    section(desk, 'recording')
    desk.ui.change('auto-record', True)
    desk.ui.change('record-scope', 'in')
    desk.ui.click('prefs-save')
    desk.emit(CallChanged(replace(CALL, answered_at=None)), CallChanged(CALL))
    assert not any(c[0] == 'record' for c in desk.engine.commands)
    incoming = replace(CALL, ref='c2', incoming=True)
    desk.emit(CallChanged(replace(incoming, answered_at=None)), CallChanged(incoming))
    assert [c[1] for c in desk.engine.commands if c[0] == 'record'] == ['c2']


def test_secret_variable_lives_only_in_the_vault_and_reaches_the_engine(desk) -> None:
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'token')
    desk.ui.change('var-kind', 'secret')
    desk.ui.type('var-value', 'xyz-secreto')
    desk.ui.click('var-save')
    assert 'xyz-secreto' not in '\n'.join(desk.store.db.iterdump())
    assert desk.engine.variables == {'token': 'xyz-secreto'}
    assert 'xyz-secreto' not in desk.ui.texts()


def test_filling_a_password_variable_reopens_the_accounts_that_use_it(desk) -> None:
    uses = Account('a1', 'Lab', 'pbx.test', '1001', enabled=True)
    other = Account('a2', 'Outro', 'pbx.test', '1002', enabled=True)
    off = Account('a3', 'Desligada', 'pbx.test', '1003', enabled=False)
    for account, password in ((uses, '${LAB_PASSWORD}'), (other, 'fixa'), (off, '${LAB_PASSWORD}')):
        desk.store.save_account(account)
        desk.services.vault.set(account.id, password, remember=True)
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'LAB_PASSWORD')
    desk.ui.change('var-kind', 'secret')
    desk.ui.type('var-value', 'segredo')
    desk.ui.click('var-save')

    opened = [c for c in desk.engine.commands if c[0] == 'open account']
    assert [(c[1].id, c[2]) for c in opened] == [('a1', '${LAB_PASSWORD}')]


def test_text_variable_has_one_value_per_environment(desk) -> None:
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'ramal')
    desk.ui.type('var-value', '1001')
    desk.ui.click('var-save')
    desk.ui.click('new-env')
    desk.ui.type('env-name', 'lab')
    desk.ui.click('env-save')
    assert desk.engine.variables == {'ramal': '1001'}  # no lab value, the Default's applies
    desk.ui.click('var-edit-ramal')
    desk.ui.type('var-value', '2002')
    desk.ui.click('var-save')
    assert desk.engine.variables == {'ramal': '2002'}
    desk.ui.change('env', 'default')
    assert desk.engine.variables == {'ramal': '1001'}


def test_value_typed_in_the_table_is_stored_per_environment_and_a_secret_never_shows(
    desk,
) -> None:
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'ramal')
    desk.ui.click('var-save')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'token')
    desk.ui.change('var-kind', 'secret')
    desk.ui.type('var-value', 'xyz-secreto')
    desk.ui.click('var-save')
    desk.ui.change('var-value-ramal', '1001')
    assert desk.engine.variables == {'ramal': '1001', 'token': 'xyz-secreto'}
    desk.ui.click('new-env')
    desk.ui.type('env-name', 'lab')
    desk.ui.click('env-save')
    desk.ui.change('var-value-ramal', '2002')
    assert desk.engine.variables['ramal'] == '2002'
    assert dict(desk.state.prefs.variables[0].values) == {'default': '1001', 'lab': '2002'}
    assert desk.ui.find('var-value-token').props['placeholder'] == 'no cofre'
    assert 'xyz-secreto' not in str(desk.ui.find('var-table').props) + '\n'.join(desk.ui.texts())


def test_variable_is_renamed_with_its_secret_and_deleted_only_after_confirming(desk) -> None:
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'token')
    desk.ui.change('var-kind', 'secret')
    desk.ui.type('var-value', 'xyz-secreto')
    desk.ui.click('var-save')
    desk.ui.click('var-edit-token')
    desk.ui.type('var-name', 'chave')
    desk.ui.click('var-save')
    assert desk.engine.variables == {'chave': 'xyz-secreto'}
    desk.ui.click('var-delete-chave')
    assert desk.engine.variables == {'chave': 'xyz-secreto'}  # not confirmed yet
    desk.ui.answer('yes')
    assert desk.engine.variables == {}


def test_a_used_variable_without_a_value_is_flagged(desk) -> None:
    from sonare.accounts.handlers import AccountView
    from sonare.telephony.models import Account

    account = Account('a1', 'Lab', 'pbx.test', '1001', headers=('X-Host: ${host}',))

    def put(state) -> None:
        state.accounts = (AccountView(account, 'ready'),)

    desk.ui.session.submit(desk.ui.session.apply_handler, put).result()
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'host')
    desk.ui.click('var-save')
    assert 'usado em conta Lab' in desk.ui.texts()
    assert desk.ui.find('var-missing-host')
    desk.ui.change('var-value-host', 'pbx.test')
    with pytest.raises(LookupError):
        desk.ui.find('var-missing-host')


def test_webhook_fires_for_marked_events_only(desk, monkeypatch) -> None:
    fired = []
    monkeypatch.setattr(
        'sonare.settings.webhooks.post', lambda h, e, d, v, r: fired.append((h.url, e))
    )
    section(desk, 'webhooks')
    desk.ui.click('new-hook')
    desk.ui.type('hook-url', 'file:///etc/passwd')
    desk.ui.click('hook-save')
    assert 'URL inválida' in desk.state.prefs.hook_error
    desk.ui.type('hook-url', 'https://hooks.test/in')
    desk.ui.change('hook-event-call.low_mos', True)
    desk.ui.click('hook-save')
    desk.emit(CallChanged(CALL), CallEnded(RECORD))
    assert fired == [
        ('https://hooks.test/in', 'call.ended'),
        ('https://hooks.test/in', 'call.low_mos'),
    ]


def test_webhook_signature_is_hmac_of_the_body() -> None:
    import hashlib
    import hmac

    from sonare.settings import webhooks as hooks

    hook = hooks.Webhook('h', 'https://hooks.test/x', secret='${s}')  # noqa: S106 - a reference, not a secret
    req = hooks.request(hook, 'call.ended', {'a': 1}, {'s': 'k'})
    body = req.data
    expected = 'sha256=' + hmac.new(b'k', body, hashlib.sha256).hexdigest()
    assert req.get_header('X-sonare-signature') == expected
    with pytest.raises(ValueError, match='segredo'):
        hooks.check_secret('texto-puro')


def test_appearance_is_saved(desk) -> None:
    section(desk, 'appearance')
    desk.ui.change('appearance', {'mode': 'dark', 'accent': 'blue', 'scale': 110})
    assert json.loads(desk.store.get('look'))['scale'] == 110
    assert desk.store.get('theme') == 'dark'


def test_config_export_has_no_password_and_import_brings_the_account_back_turned_off(
    desk, tmp_path
) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': 'segredo'}.items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    account_id = desk.state.accounts[-1].account.id
    target = tmp_path / 'config.zip'
    section(desk, 'general')
    desk.ui.click('export-config')
    pick(desk, 'pack-go', str(target))
    assert 'Configuração exportada' in desk.ui.toasts
    with zipfile.ZipFile(target) as archive:
        assert {'manifest.toml', 'config.toml', 'contacts.toml'} <= set(archive.namelist())
        assert 'segredo' not in ''.join(archive.read(n).decode() for n in archive.namelist())
    from sonare.state import Sonare

    desk.ui.session.submit(
        desk.ui.session.apply_handler, Sonare.delete_account, account_id
    ).result()
    desk.ui.settle()
    assert desk.state.accounts == ()
    pick(desk, 'import-config', (str(target),))
    desk.ui.answer('yes')
    (imported,) = desk.state.accounts
    assert (imported.account.id, imported.account.enabled) == (account_id, False)
    assert 'Configuração importada' in desk.ui.toasts
    assert len(list((desk.folder / 'backups').glob('sonare-backup-*.zip'))) == 1


def test_passwords_travel_only_with_the_passphrase(desk, tmp_path) -> None:
    from sonare.state import Sonare

    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': 'segredo'}.items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    account_id = desk.state.accounts[-1].account.id
    target = tmp_path / 'config.zip'
    section(desk, 'general')
    desk.ui.click('export-config')
    desk.ui.change('pack-secrets', True)
    desk.ui.type('pack-pass', 'curta')
    desk.ui.click('pack-go')
    assert 'pelo menos 12' in desk.state.prefs.pack_error
    desk.ui.type('pack-pass', 'uma frase bem longa')
    desk.ui.type('pack-again', 'outra frase longa')
    desk.ui.click('pack-go')
    assert desk.state.prefs.pack_error == 'As duas frases são diferentes'
    desk.ui.type('pack-again', 'uma frase bem longa')
    pick(desk, 'pack-go', str(target))
    assert (desk.state.prefs.pack, desk.state.prefs.pack_pass.value) == ('', '')
    assert b'segredo' not in target.read_bytes()

    desk.ui.session.submit(
        desk.ui.session.apply_handler, Sonare.delete_account, account_id
    ).result()
    desk.ui.settle()
    assert desk.services.vault.get(account_id) is None
    pick(desk, 'import-config', (str(target),))
    desk.ui.type('pack-pass', 'uma frase bem errada')
    desk.ui.click('pack-go')
    assert desk.state.prefs.pack_error == 'Frase secreta errada ou arquivo danificado'
    assert desk.state.accounts == ()
    desk.ui.type('pack-pass', 'uma frase bem longa')
    desk.ui.click('pack-go')
    assert [v.account.enabled for v in desk.state.accounts] == [False]
    assert desk.services.vault.get(account_id) == 'segredo'
    assert account_id in desk.state.passwords


def test_export_says_when_the_vault_is_locked(desk, tmp_path, monkeypatch) -> None:
    from keyring.errors import KeyringLocked

    def locked(_key: str) -> bool:
        raise KeyringLocked

    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': 'segredo'}.items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    monkeypatch.setattr(desk.services.vault, 'lacks', locked)
    target = tmp_path / 'config.zip'
    section(desk, 'general')
    pick(desk, 'export-config', str(target))
    assert 'O cofre do sistema não respondeu' in desk.ui.toasts
    assert target.exists()


def test_open_config_toml_writes_no_secret_and_reload_goes_through_the_import_question(
    desk, tmp_path
) -> None:
    from sonare.paths import data_dir

    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': 'segredo'}.items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    section(desk, 'variables')
    desk.ui.click('new-variable')
    desk.ui.type('var-name', 'token')
    desk.ui.change('var-kind', 'secret')
    desk.ui.type('var-value', 'xyz-secreto')
    desk.ui.click('var-save')
    section(desk, 'config')
    desk.ui.click('open-config')
    target = data_dir() / 'config.toml'
    text = target.read_text(encoding='utf-8')
    assert desk.ui.opened == [('open', str(target))]
    assert 'pbx.test' in text
    assert 'segredo' not in text
    assert 'xyz-secreto' not in text
    target.write_text(text.replace('pbx.test', 'outro.test'), encoding='utf-8')
    desk.ui.click('reload-config')
    assert desk.ui.dialogs[-1].get('title') == 'Salvar o config.toml?'
    desk.ui.answer('yes')
    assert desk.state.accounts[0].account.server == 'outro.test'  # moved: updated, turned off
    assert desk.state.accounts[0].account.enabled is False


def test_config_editor_applies_the_text_after_the_question(desk) -> None:
    section(desk, 'config')
    text = desk.ui.find('config-text').props['value']
    assert desk.ui.find('config-save').props['disabled']
    desk.ui.type('config-text', text.replace('sip_port = 5070', 'sip_port = 5099'))
    desk.ui.click('config-save')
    assert desk.state.prefs.saved.sip_port == 5070  # nothing before the answer
    desk.ui.answer('yes')
    assert desk.state.prefs.saved.sip_port == 5099
    assert desk.state.prefs.config_draft is None
    assert 'sip_port = 5099' in desk.ui.find('config-text').props['value']


def test_config_editor_marks_the_broken_line_and_does_not_save(desk) -> None:
    section(desk, 'config')
    desk.ui.type('config-text', '[app]\nlanguage = \n')
    editor = desk.ui.find('config-text')
    assert editor.props['diagnostics'][0]['line'] == 2
    assert desk.ui.find('config-save').props['disabled']
    desk.ui.click('config-discard')
    assert 'sip_port' in desk.ui.find('config-text').props['value']


def test_config_editor_does_not_undo_a_change_made_meanwhile(desk) -> None:
    section(desk, 'config')
    text = desk.ui.find('config-text').props['value']
    desk.ui.type('config-text', text.replace('sip_port = 5070', 'sip_port = 5099'))
    section(desk, 'network')
    desk.ui.type('rtp-port', '41000')
    desk.ui.click('prefs-save')
    section(desk, 'config')
    assert desk.ui.find('config-stale')
    assert desk.ui.find('config-save').props['disabled']
    desk.ui.send('config-text', 'save', text)  # Ctrl+S
    assert not desk.ui.dialogs


def test_zip_with_a_path_outside_is_refused(desk, tmp_path) -> None:
    bad = tmp_path / 'ruim.zip'
    with zipfile.ZipFile(bad, 'w') as archive:
        archive.writestr('manifest.toml', 'format = "sonare-config"\nformat_version = 1\n')
        archive.writestr('config.toml', '')
        archive.writestr('../fora.toml', '')
    section(desk, 'general')
    pick(desk, 'import-config', (str(bad),))
    assert 'Importação recusada' in desk.ui.toasts
    assert not desk.ui.dialogs or desk.ui.dialogs[-1].get('title') != 'Importar a configuração?'
    assert not (tmp_path.parent / 'fora.toml').exists()


def test_import_asks_first_and_changes_nothing_when_the_answer_is_no(desk, tmp_path) -> None:
    target = tmp_path / 'novo.zip'
    with zipfile.ZipFile(target, 'w') as archive:
        archive.writestr('manifest.toml', 'format = "sonare-config"\nformat_version = 1\n')
        archive.writestr(
            'config.toml', '[[accounts]]\nid = "x1"\nlabel = "X"\nserver = "a.test"\nuser = "9"\n'
        )
    section(desk, 'general')
    pick(desk, 'import-config', (str(target),))
    assert desk.ui.dialogs[-1].get('title') == 'Importar a configuração?'
    assert 'Contas: 1 novo(s)' in desk.ui.dialogs[-1].get('message', '')
    desk.ui.answer('no')
    assert desk.state.accounts == ()
    assert not (desk.folder / 'backups').exists()


def test_history_keeps_a_ceiling_and_deletes_the_oldest(desk) -> None:
    for i in range(3):
        desk.store.add_call(
            replace(RECORD, ref=f'r{i}', started_at=float(i), recording=f'/x/{i}.wav')
        )
    assert desk.store.trim_calls(limit=2) == ('/x/0.wav',)
    assert [r.ref for r in desk.store.calls()] == ['r2', 'r1']


def test_deleting_a_call_asks_and_removes_only_its_wav_inside_the_folder(desk) -> None:
    folder = desk.folder / 'recordings'
    folder.mkdir(exist_ok=True)
    wav = folder / 'a.wav'
    wav.write_bytes(b'RIFF')
    outside = desk.folder / 'fora.wav'
    outside.write_bytes(b'RIFF')
    desk.emit(CallEnded(replace(RECORD, recording=str(wav))))
    desk.emit(CallEnded(replace(RECORD, ref='c2', recording=str(outside))))
    first, second = sorted(desk.state.history, key=lambda r: r.ref)
    from sonare.state import Sonare

    desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.delete_call, first.id).result()
    desk.ui.settle()
    assert wav.exists()  # not confirmed yet
    desk.ui.answer('yes')
    desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.delete_call, second.id).result()
    desk.ui.settle()
    desk.ui.answer('yes')
    assert not wav.exists()
    assert outside.exists()
    assert desk.state.history == ()


def test_language_choice_is_saved_for_next_start_and_says_so(desk, monkeypatch, tmp_path) -> None:
    from sonare import i18n

    choice = tmp_path / 'language'
    monkeypatch.setattr(i18n, '_CHOICE', choice)
    section(desk, 'general')
    desk.ui.change('language', 'en')
    desk.ui.answer('no')
    assert choice.read_text(encoding='utf-8') == 'en'
    assert desk.ui.find('language').props['value'] == 'en'  # the choice, not the one in use
    assert i18n.t('O idioma muda na próxima abertura do Sonare.') in desk.ui.toasts


def test_language_card_has_one_title_and_the_restart_note(desk) -> None:
    section(desk, 'general')
    texts = desk.ui.texts()
    assert 'Idioma' not in texts
    assert desk.ui.find('language').props['label'] == 'Idioma'
    assert 'O idioma muda na próxima abertura do Sonare.' in texts


def test_save_bar_is_on_form_sections_and_not_on_variables(desk) -> None:
    section(desk, 'audio')
    assert desk.ui.find('prefs-save')
    section(desk, 'variables')
    with pytest.raises(LookupError):
        desk.ui.find('prefs-save')


def test_echo_slider_label_shows_the_value_in_ms(desk) -> None:
    section(desk, 'audio')
    assert desk.ui.find('ec-tail').props['label'] == 'Cancelamento de eco: 200 ms'


def test_language_choice_closes_the_app_when_confirmed(desk, monkeypatch, tmp_path) -> None:
    from sonare import i18n

    monkeypatch.setattr(i18n, '_CHOICE', tmp_path / 'language')
    section(desk, 'general')

    desk.ui.change('language', 'en')
    desk.ui.answer('yes')

    assert desk.ui.transport.closed


def test_language_chosen_in_settings_wins_over_the_environment(monkeypatch, tmp_path) -> None:
    from sonare import i18n

    choice = tmp_path / 'language'
    choice.write_text('en', encoding='utf-8')
    monkeypatch.setattr(i18n, '_CHOICE', choice)
    monkeypatch.setenv('SONARE_LANG', 'pt-BR')

    assert i18n.chosen() == 'en'


def test_language_defaults_to_english_and_follows_a_portuguese_system(
    monkeypatch, tmp_path
) -> None:
    from sonare import i18n

    monkeypatch.setattr(i18n, '_CHOICE', tmp_path / 'language')
    monkeypatch.delenv('SONARE_LANG')
    monkeypatch.setattr(i18n.locale, 'getlocale', lambda: (None, None))
    monkeypatch.delenv('LANG', raising=False)
    assert i18n.chosen() == 'en'

    monkeypatch.setattr(i18n.locale, 'getlocale', lambda: ('pt_BR', 'UTF-8'))
    assert i18n.chosen() == 'pt-BR'

    monkeypatch.setenv('SONARE_LANG', 'xx')
    assert i18n.chosen() == 'en'


def test_open_folder_asks_the_system_to_open_the_recordings_folder(desk, tmp_path) -> None:
    folder = tmp_path / 'gravacoes'
    section(desk, 'recording')
    pick(desk, 'choose-folder', (str(folder),))

    desk.ui.click('open-folder')

    assert desk.ui.opened == [('open', str(folder.resolve()))]
    assert folder.is_dir()


def test_transport_picker_offers_only_what_the_engine_build_has(desk) -> None:
    from sonare.telephony.models import EngineStarted

    desk.emit(EngineStarted((), '0.1.29', ('udp', 'tcp')))
    desk.ui.navigate('settings')
    desk.ui.click('Rede e NAT')

    values = [o['value'] for o in desk.ui.find('transport').props['options']]
    assert values == ['udp', 'tcp']


def test_voice_says_the_engines_are_missing_on_this_python_not_that_the_extra_is(
    desk, monkeypatch
) -> None:
    monkeypatch.setattr('sonare.voice.find_spec', lambda module: None)
    monkeypatch.setattr('sonare.voice.no_engines', lambda: True)
    monkeypatch.setattr('sonare.settings.voice.no_engines', lambda: True)  # its own reference
    section(desk, 'voice')
    alert = desk.ui.find('voice-extra').props
    assert (
        alert['title']
        == 'Os motores de voz ainda não têm versão para este Python: use o Python 3.14'
    )
    assert alert['text'].startswith('Falar e Ouvir funcionam no Python 3.14')


def test_mos_alert_shows_the_comma_and_is_unchanged_by_it(desk) -> None:
    desk.ui.navigate('settings')
    form = desk.state.prefs

    assert form.mos_alert.value == '3,5'
    assert form.draft_prefs() == form.saved
