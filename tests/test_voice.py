"""Speak and Listen (Piper and Whisper, not shipped), and the Register and After triggers."""

from __future__ import annotations

import asyncio
import concurrent.futures
import time
from types import SimpleNamespace
from typing import Any, override

import pytest

from sonare import voice
from sonare.automation import running, store
from sonare.automation.catalog import new_step
from sonare.automation.check import validate
from sonare.automation.model import MAX_CHAIN, Script, after_matches
from sonare.automation.runner import Live, Note
from sonare.automation.state import AutomationState
from sonare.settings.prefs import Prefs
from sonare.telephony.models import Account, AccountOpened, RegistrationChanged
from test_automation import FakeCall, FakePhone, call, final, handler, run, script


class VoiceCall(FakeCall):
    def __init__(self, phone: VoicePhone, target: str) -> None:
        super().__init__(phone, target)
        self.words = phone.words
        self.said: list[tuple[str, Any]] = []
        self.listened: list[tuple[float, Any]] = []

    async def say(self, text: str, *, tts: Any = None, interrupt: bool = False) -> bool:
        self.said.append((text, tts))
        return True

    async def listen(self, timeout: float = 10, *, stt: Any = None, **_: Any) -> str:
        self.listened.append((timeout, stt))
        return self.words.pop(0) if self.words else ''


class VoicePhone(FakePhone):
    def __init__(self, *words: str) -> None:
        super().__init__()
        self.words = list(words)
        self.made: list[VoiceCall] = []

    @override
    async def dial(self, target: str, headers: Any = None) -> VoiceCall:
        made = VoiceCall(self, target)
        self.made.append(made)
        return made


@pytest.fixture(autouse=True)
def clean_triggers():
    for box in (running._waiting, running._registered):
        box.clear()
    running._live = None
    yield
    for box in (running._waiting, running._registered):
        box.clear()
    running._live = None


@pytest.fixture
def engines(monkeypatch):
    """Fake Piper and Whisper: the extra is not installed in tests."""

    async def speaker(path: str) -> str:
        return f'tts:{path}'

    async def listener(model: str, language: str) -> str:
        return f'stt:{model}:{language}'

    monkeypatch.setattr(voice, 'speaker', speaker)
    monkeypatch.setattr(voice, 'listener', listener)


# ---------------------------------------------------------------- Speak and Listen


def test_say_speaks_the_text_with_the_variables_filled_in(engines) -> None:
    phone = VoicePhone()
    live = Live(script(), prefs=Prefs(tts_voice='/vozes/faber.onnx'))
    sc = script(*call(new_step('say', text='Olá ${nome}, bom dia')))
    ok, notes = run(sc, phone, variables={'nome': 'Ana'}, live=live)

    assert ok, final(notes).text
    assert phone.made[0].said == [('Olá Ana, bom dia', 'tts:/vozes/faber.onnx')]


def test_listen_stores_the_transcript_and_passes_when_it_contains_the_phrase(engines) -> None:
    phone = VoicePhone('Sim, pode confirmar.')
    live = Live(script(), prefs=Prefs(stt_model='base', stt_language='pt'))
    sc = script(*call(
        new_step('listen', timeout='7', contains='PODE', save_as='fala'),
        new_step('if', left='${fala}', op='contém', right='confirmar'),
        new_step('set_var', name='ok', value='1'),
        new_step('end'),
    ))  # fmt: skip
    ok, notes = run(sc, phone, live=live)

    assert ok, final(notes).text
    assert phone.made[0].listened == [(7.0, 'stt:base:pt')]
    assert '${ok} = 1' in [n.text for n in notes if isinstance(n, Note)]  # the If read ${fala}


def test_listen_without_the_phrase_fails_and_shows_what_was_heard(engines) -> None:
    sc = script(*call(new_step('listen', contains='sim')))
    ok, notes = run(sc, VoicePhone('Não quero.'))

    assert not ok
    assert 'esperava "sim", ouviu "Não quero."' in final(notes).text


def test_listen_without_the_phrase_jumps_to_the_label_instead_of_failing(engines) -> None:
    sc = script(*call(
        new_step('listen', contains='sim', miss='fim'),
        new_step('set_var', name='pulado', value='1'),
        new_step('wait', label='fim', seconds='0'),
    ))  # fmt: skip
    ok, notes = run(sc, VoicePhone('Não quero.'))

    texts = [n.text for n in notes if isinstance(n, Note)]
    assert ok, final(notes).text
    assert '${pulado} = 1' not in texts
    assert any('sem "sim" → fim' in text for text in texts)


def test_listen_is_limited_to_a_minute_and_the_label_must_exist() -> None:
    def problems(**values: str):
        return [str(p) for p in validate(script(new_step('listen', **values)))]

    assert problems(timeout='60') == []
    assert any('1 a 60' in p for p in problems(timeout='61'))
    assert any('não existe' in p for p in problems(miss='nada'))


def test_without_the_extra_the_steps_fail_with_a_clear_message(monkeypatch) -> None:
    monkeypatch.setattr(voice, 'find_spec', lambda _name: None)
    monkeypatch.setattr(voice, 'no_engines', lambda: False)  # on 3.15 the message differs
    phone = VoicePhone()
    for kind in ('say', 'listen'):
        ok, notes = run(script(*call(new_step(kind))), phone)
        assert not ok
        assert 'Instale o Sonare com o extra voz' in final(notes).text
    assert voice.missing('say') == voice.missing('listen') != ''
    assert voice.missing('dial') == ''


def test_without_the_voice_or_the_model_the_step_says_where_to_set_it(monkeypatch) -> None:
    monkeypatch.setattr(voice, 'find_spec', lambda _name: object())
    ok, notes = run(script(*call(new_step('say'))), VoicePhone())
    assert not ok
    assert 'Ajustes' in final(notes).text
    ok, notes = run(script(*call(new_step('listen'))), VoicePhone())
    assert not ok
    assert 'Whisper' in final(notes).text


# ---------------------------------------------------------------- local models


def test_voice_file_must_be_a_lowercase_onnx_with_its_json(tmp_path) -> None:
    onnx = tmp_path / 'pt.onnx'
    assert voice.voice_problem('') == ''
    assert 'arquivo não encontrado' in voice.voice_problem(str(onnx))
    onnx.write_bytes(b'x')
    assert '.json' in voice.voice_problem(str(onnx))
    (tmp_path / 'pt.onnx.json').write_text('{}')
    assert voice.voice_problem(str(onnx)) == ''
    upper = tmp_path / 'PT.ONNX'  # another suffix: Piper would treat it as a name and download
    upper.write_bytes(b'x')
    assert '.onnx' in voice.voice_problem(str(upper))
    assert '.onnx' in voice.voice_problem(str(tmp_path / 'voz.bin'))


def test_whisper_model_is_a_short_name_or_a_folder_with_model_bin(tmp_path) -> None:
    assert voice.model_problem('') == voice.model_problem('base') == ''
    assert 'model.bin' in voice.model_problem(str(tmp_path / 'nao-existe'))
    assert 'model.bin' in voice.model_problem(str(tmp_path))
    (tmp_path / 'model.bin').write_bytes(b'x')
    assert voice.model_problem(str(tmp_path)) == ''


def test_engines_only_open_local_files(monkeypatch, tmp_path) -> None:
    made: dict[str, Any] = {}

    class Engine:
        def __init__(self, **options: Any) -> None:
            made.update(options)

        async def load(self) -> None:
            return None

    monkeypatch.setattr(voice, 'find_spec', lambda _name: object())
    monkeypatch.setattr(voice, 'PiperTTS', Engine)
    monkeypatch.setattr(voice, 'WhisperSTT', Engine)
    voice._engines.clear()
    onnx = tmp_path / 'pt.onnx'
    onnx.write_bytes(b'x')
    (tmp_path / 'pt.onnx.json').write_text('{}')

    asyncio.run(voice.speaker(str(onnx)))
    asyncio.run(voice.listener('base', 'pt'))

    assert made['voice'] == str(onnx)  # a path: Piper never downloads
    assert made['local_files_only'] is True  # Whisper never downloads
    voice._engines.clear()


def test_a_model_that_does_not_open_is_reported_not_raised(monkeypatch) -> None:
    class Broken:
        def __init__(self, **_: Any) -> None:
            pass

        async def load(self) -> None:
            raise RuntimeError('Cannot find an appropriate cached snapshot folder')

    monkeypatch.setattr(voice, 'find_spec', lambda _name: object())
    monkeypatch.setattr(voice, 'WhisperSTT', Broken)
    voice._engines.clear()
    with pytest.raises(voice.VoiceError, match='não está neste computador'):
        asyncio.run(voice.listener('base', 'pt'))
    voice._engines.clear()


def test_prefs_refuse_an_unknown_transcription_language() -> None:
    assert Prefs(stt_language='es').stt_language == 'es'
    with pytest.raises(ValueError, match='Idioma da transcrição'):
        Prefs(stt_language='xx')


def test_settings_refuse_a_voice_file_that_does_not_exist(desk) -> None:
    prefs = desk.state.prefs
    with pytest.raises(ValueError, match='Voz: arquivo não encontrado'):
        prefs.set(tts_voice='/nao/existe/voz.onnx').check_voice()
    prefs.set(tts_voice='').check_voice()


# ---------------------------------------------------------------- triggers


def _fake_engine(desk, monkeypatch) -> list[str]:
    started: list[str] = []
    for account in ('a', 'b'):
        desk.store.save_account(Account(id=account, label=account, server='s', user='u'))

    def record(work):
        coro = work(SimpleNamespace(phone=lambda _a: FakePhone()))
        started.append(coro.__name__)
        coro.close()
        return concurrent.futures.Future()

    monkeypatch.setattr(desk.engine, 'run', record, raising=False)
    return started


def _active(desk, name: str, **trigger: str) -> Script:
    sc = Script(name, (new_step('trigger', **trigger), new_step('wait', seconds='0')), active=True)
    store.save(desk.store.db, sc)
    return sc


def _tick(desk) -> None:
    running._live = None  # the fake run never ends; the next one can start
    handler(desk, AutomationState.waiting_tick)


def _finish(desk, sc: Script, chain: int = 0) -> None:
    """Runs the script by the button (the engine is fake), and gives it the end `passou`."""
    handler(desk, AutomationState.request_run, sc.id)
    live = running._live
    assert live is not None
    live.chain = chain
    live.notes.put(Note(-1, 'passed', 'ok', 0.1))
    handler(desk, AutomationState.drain)


def _registration(account: str, active: bool = True) -> RegistrationChanged:
    return RegistrationChanged(account, 200 if active else 0, 'OK', active)


def test_registered_trigger_fires_once_per_registration_of_its_account(desk, monkeypatch) -> None:
    started = _fake_engine(desk, monkeypatch)
    _active(desk, 'Ao registrar', mode='registered', on_account='a')
    handler(desk, AutomationState.boot)

    desk.emit(_registration('b'))  # another account
    _tick(desk)
    assert started == []

    desk.emit(_registration('a'), _registration('a'))  # the renewal does not count
    _tick(desk)
    assert started == ['execute']
    assert desk.state.automation.last.trigger == 'conta registrou'

    desk.emit(_registration('a', active=False), _registration('a'))  # dropped and registered again
    _tick(desk)
    assert started == ['execute', 'execute']

    desk.emit(AccountOpened('a', 'x:1'), _registration('a'))  # the account reopened in the engine
    _tick(desk)
    assert started == ['execute'] * 3


def test_registered_trigger_without_account_takes_any_and_waits_its_turn(desk, monkeypatch) -> None:
    started = _fake_engine(desk, monkeypatch)
    _active(desk, 'Qualquer', mode='registered')
    handler(desk, AutomationState.boot)

    desk.emit(_registration('a'), _registration('b'))
    assert started == []  # nothing runs inside the event: waits for the tick
    assert len(running._waiting) == 1  # one script, once in the queue

    _tick(desk)
    assert started == ['execute']


def test_after_trigger_waits_for_the_delay_after_the_other_script_ends(desk, monkeypatch) -> None:
    started = _fake_engine(desk, monkeypatch)
    first = _active(desk, 'Primeiro')
    _active(desk, 'Segundo', mode='after', after='primeiro', delay='30')
    handler(desk, AutomationState.boot)

    _finish(desk, first)
    started.clear()

    (due, _, why, chain) = running._waiting[0]
    assert 29 < due - time.monotonic() <= 30
    assert (why, chain) == ('depois de Primeiro', 1)
    _tick(desk)
    assert started == []  # still time to go

    running._waiting[0] = (0.0, *running._waiting[0][1:])
    _tick(desk)
    assert started == ['execute']
    assert running._live is not None
    assert running._live.chain == 1


def test_after_trigger_ignores_a_failure_unless_told_otherwise() -> None:
    done = Script('Base', ())
    only = new_step('trigger', mode='after', after='base', only_passed='1')
    always = new_step('trigger', mode='after', after='BASE', only_passed='')
    other = new_step('trigger', mode='after', after='outro', only_passed='')
    on_open = new_step('trigger', mode='after', after='')

    assert after_matches(only, done, True)
    assert not after_matches(only, done, False)
    assert after_matches(always, done, False)
    assert after_matches(new_step('trigger', mode='after', after=done.id), done, True)
    assert not after_matches(other, done, True)
    assert not after_matches(on_open, done, True)  # this one waits for the opening, not a script


def test_after_trigger_without_script_runs_when_the_app_opens(desk, monkeypatch) -> None:
    started = _fake_engine(desk, monkeypatch)
    _active(desk, 'Na abertura', mode='after', delay='0')
    handler(desk, AutomationState.boot)

    assert [w[2] for w in running._waiting] == ['abertura do Sonare']
    _tick(desk)
    assert started == ['execute']


def test_a_loop_of_after_scripts_is_cut_after_the_chain_limit(desk, monkeypatch) -> None:
    _fake_engine(desk, monkeypatch)
    sc = _active(desk, 'Laço', mode='after', after='Laço', delay='0')
    handler(desk, AutomationState.boot)
    _finish(desk, sc, chain=MAX_CHAIN)

    assert running._waiting == []


def test_trigger_modes_validate_and_the_delay_is_checked_only_for_after() -> None:
    for mode in ('registered', 'after'):
        assert validate(Script('x', (new_step('trigger', mode=mode),)), None) == ()
    late = {'delay': '-3'}
    assert any('Esperar' in str(p) for p in validate(
        Script('x', (new_step('trigger', mode='after', **late),)), None))  # fmt: skip
    assert validate(Script('x', (new_step('trigger', mode='registered', **late),)), None) == ()
