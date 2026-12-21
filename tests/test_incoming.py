"""Ring, key tone, early media, 480 rejection, answering after N s, and the codecs and
DTMF in the account editor, over the fake engine."""

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from sonare.accounts.handlers import AccountView, imported_accounts
from sonare.settings import prefs as prefs_mod
from sonare.settings.state import SettingsState
from sonare.telephony.audio import write_tone
from sonare.telephony.models import Account, CallChanged, CallInfo, EngineStarted

RUNNING = EngineStarted(('PCMA/8000/1', 'PCMU/8000/1', 'opus/48000/2'), '0.1.25')
INCOMING = CallInfo('c1', 'a1', True, 'sip:9@h', 'INCOMING', started_at=1.0)


def run(desk, handler, *args) -> None:
    desk.ui.session.submit(desk.ui.session.apply_handler, handler, *args).result()
    desk.ui.settle()


def put(state, view: AccountView) -> None:
    state.accounts = (*state.accounts, view)


def open_account(desk, **changes) -> Account:
    account = Account('a1', 'Lab', '127.0.0.1', 'lab', kind='local', **changes)
    desk.store.save_account(account)
    desk.emit(RUNNING)
    run(desk, put, AccountView(account, 'ready'))
    return account


def exported(*accounts: Account) -> list[dict[str, Any]]:
    """How the account list comes back from the export JSON file."""
    return json.loads(json.dumps([asdict(a) for a in accounts]))


def set_prefs(desk, **changes) -> None:
    prefs_mod.save(desk.store, replace(prefs_mod.load(desk.store), **changes))
    run(desk, SettingsState.reload)


def commands(desk, name: str) -> list[tuple[str, ...]]:
    return [c for c in desk.engine.commands if c[0] == name]


def edit(desk, account: Account) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click(f'edit-{account.id}')


# ---------------------------------------------------------------- codecs in the editor


def test_codec_picker_in_the_editor_starts_with_pcma_and_pcmu(desk) -> None:
    desk.emit(RUNNING)
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')

    assert desk.ui.find('codecs').props['value'] == ['PCMA', 'PCMU']
    assert 'Vale para todas as contas.' in ' '.join(desk.ui.texts())


def test_codec_picker_in_the_editor_writes_the_same_pref_as_settings(desk) -> None:
    desk.emit(RUNNING)
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')

    desk.ui.change('codecs', ['opus', 'PCMA'])

    assert prefs_mod.load(desk.store).codecs == ('opus', 'PCMA')
    assert desk.engine.commands[-1] == ('switch codecs', ('opus', 'PCMA'))
    desk.ui.navigate('settings')
    desk.ui.click('section-audio')
    assert desk.ui.find('codecs').props['value'] == ['opus', 'PCMA']


def test_codec_change_keeps_other_unsaved_settings_and_survives_saving_the_account(desk) -> None:
    desk.emit(RUNNING)
    desk.ui.navigate('settings')
    desk.ui.click('section-network')
    desk.ui.type('sip-port', '5099')
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.change('codecs', ['PCMU'])
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', '1001')

    desk.ui.click('f-save')

    assert prefs_mod.load(desk.store).codecs == ('PCMU',)
    assert desk.state.prefs.sip_port.value == '5099'
    assert prefs_mod.load(desk.store).sip_port == 5070


# ---------------------------------------------------------------- DTMF, ring and delay in editor


def test_editor_saves_dtmf_ringtone_and_answer_delay(desk) -> None:
    account = open_account(desk, auto_answer=True)
    edit(desk, account)

    desk.ui.change('DTMF', 'info')
    desk.ui.change('f-ringtone', 'none')
    desk.ui.type('f-auto-delay', '7')
    desk.ui.click('f-save')

    saved = desk.store.accounts()[0]
    assert (saved.dtmf, saved.ringtone, saved.auto_answer_delay) == ('info', 'none', 7)


def test_editor_picks_a_wav_for_the_ringtone(desk, tmp_path) -> None:
    wav = write_tone(tmp_path / 'meu-toque.wav')
    account = open_account(desk)
    edit(desk, account)
    desk.ui.transport.file_answers.append((str(wav),))

    desk.ui.change('f-ringtone', 'file')
    desk.ui.settle()
    desk.ui.click('f-save')

    assert desk.store.accounts()[0].ringtone == str(wav)


def test_editor_refuses_a_ringtone_that_is_not_a_wav(desk, tmp_path) -> None:
    fake = tmp_path / 'toque.wav'
    fake.write_text('não é áudio')
    account = open_account(desk)
    edit(desk, account)
    desk.ui.transport.file_answers.append((str(fake),))

    desk.ui.change('f-ringtone', 'file')
    desk.ui.settle()

    assert desk.state.form.ringtone == ''


def test_answer_delay_outside_0_to_30_is_refused(desk) -> None:
    account = open_account(desk, auto_answer=True)
    edit(desk, account)

    desk.ui.type('f-auto-delay', '31')
    desk.ui.click('f-save')

    assert '0 a 30' in desk.state.form.error
    assert desk.store.accounts()[0].auto_answer_delay == 0


def test_dtmf_and_ringtone_survive_export_and_import(tmp_path) -> None:
    wav = write_tone(tmp_path / 'toque.wav')
    account = Account('a1', 'Lab', 'pbx.test', '1001', dtmf='inband', ringtone=str(wav))

    [back] = imported_accounts(exported(account))

    assert (back.dtmf, back.ringtone) == ('inband', str(wav))


@pytest.mark.parametrize(
    ('dtmf', 'ringtone'), [('morse', 'none'), ('info', '/nao/existe.wav'), ('info', 'toque')]
)
def test_import_turns_unknown_dtmf_and_ringtone_into_the_default(dtmf, ringtone) -> None:
    [row] = exported(Account('a1', 'Lab', 'pbx.test', '1001'))
    row |= {'dtmf': dtmf, 'ringtone': ringtone}

    [back] = imported_accounts([row])

    assert back.dtmf == (dtmf if dtmf == 'info' else 'rfc4733')
    assert back.ringtone == ('none' if ringtone == 'none' else '')


# ---------------------------------------------------------------- ring


def test_incoming_call_rings_with_the_default_ring(desk) -> None:
    open_account(desk)

    desk.emit(CallChanged(INCOMING))

    [(_, ref, path)] = commands(desk, 'play ringtone')
    assert ref == 'c1'
    assert Path(path).is_file()


def test_ring_plays_the_wav_the_account_chose(desk, tmp_path) -> None:
    wav = write_tone(tmp_path / 'meu-toque.wav')
    open_account(desk, ringtone=str(wav))

    desk.emit(CallChanged(INCOMING))

    assert commands(desk, 'play ringtone') == [('play ringtone', 'c1', str(wav))]


def test_ring_falls_back_to_the_default_when_the_wav_is_gone(desk, tmp_path) -> None:
    open_account(desk, ringtone=str(tmp_path / 'sumiu.wav'))

    desk.emit(CallChanged(INCOMING))

    [(_, _, path)] = commands(desk, 'play ringtone')
    assert Path(path).name == 'toque.wav'


@pytest.mark.parametrize(
    'changes', [{'ringtone': 'none'}, {'dnd': True}, {'auto_answer': True}], ids=str
)
def test_no_ring_when_silent_do_not_disturb_or_answered_at_once(desk, changes) -> None:
    open_account(desk, **changes)

    desk.emit(CallChanged(INCOMING))

    assert commands(desk, 'play ringtone') == []


def test_ring_goes_on_while_a_delayed_auto_answer_waits(desk) -> None:
    open_account(desk, auto_answer=True, auto_answer_delay=5)

    desk.emit(CallChanged(INCOMING))

    assert commands(desk, 'answer') == [('answer', 'c1', 5.0)]
    assert len(commands(desk, 'play ringtone')) == 1


def test_auto_answer_without_delay_answers_at_once(desk) -> None:
    open_account(desk, auto_answer=True)

    desk.emit(CallChanged(INCOMING))

    assert commands(desk, 'answer') == [('answer', 'c1', 0.0)]


# ---------------------------------------------------------------- key tone


def test_keypad_carries_the_tone_marker_only_when_key_tones_are_on(desk) -> None:
    desk.emit(RUNNING)
    desk.ui.click('fab')
    assert desk.ui.find('key-tones-on').key == 'key-tones-on'

    set_prefs(desk, key_tones=False)

    with pytest.raises(LookupError):
        desk.ui.find('key-tones-on')


def test_key_tones_are_switched_off_in_settings_audio(desk) -> None:
    desk.emit(RUNNING)
    desk.ui.navigate('settings')
    desk.ui.click('section-audio')

    desk.ui.change('key-tones', False)
    desk.ui.click('prefs-save')

    assert not prefs_mod.load(desk.store).key_tones


# ---------------------------------------------------------------- early media and rejection


def test_early_media_pref_sends_183_to_a_ringing_call(desk) -> None:
    open_account(desk)
    assert commands(desk, 'early media') == []
    desk.ui.navigate('settings')
    desk.ui.click('section-audio')
    desk.ui.change('early-media', True)
    desk.ui.click('prefs-save')

    desk.emit(CallChanged(INCOMING))

    assert commands(desk, 'early media') == [('early media', 'c1', 'answer', 183)]


def test_no_early_media_when_the_call_is_answered_at_once(desk) -> None:
    open_account(desk, auto_answer=True)
    set_prefs(desk, early_media=True)

    desk.emit(CallChanged(INCOMING))

    assert commands(desk, 'early media') == []


def test_reject_menu_sends_486_or_480(desk) -> None:
    open_account(desk)
    desk.emit(CallChanged(INCOMING))

    desk.ui.send('reject-more-c1', 'item:0')
    assert desk.engine.commands[-1] == ('reject', 'c1', 'reject', 486)
    desk.ui.send('reject-more-c1', 'item:1')

    assert desk.engine.commands[-1] == ('reject', 'c1', 'reject', 480)


def test_reject_button_still_sends_486(desk) -> None:
    open_account(desk)
    desk.emit(CallChanged(INCOMING))

    desk.ui.click('reject-c1')

    assert desk.engine.commands[-1] == ('reject', 'c1', 'reject', 486)
