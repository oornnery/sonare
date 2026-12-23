"""What goes into a live call besides voice, the typing notice and the simulated loss."""

import time
from dataclasses import replace
from types import SimpleNamespace

import pytest

from sonare.contacts import messages
from sonare.journal import Journal
from sonare.settings.prefs import Prefs
from sonare.telephony.audio import write_tone
from sonare.telephony.models import (
    DIRECT,
    CallChanged,
    CallInfo,
    MessageReceived,
    TextSeen,
    TypingSeen,
)

CALL = CallInfo(
    'c1', DIRECT, False, 'sip:1002@pbx.test', 'CONFIRMED', started_at=100.0, call_id='dlg-1',
    answered_at=101.0,
)  # fmt: skip


def commands(desk, action: str) -> list[tuple[object, ...]]:
    return [c[1:] for c in desk.engine.commands if c[0] == action]


def open_chat(desk, peer: str = 'ana@pbx.test') -> None:
    desk.emit(MessageReceived(DIRECT, f'sip:{peer}', 'Oi', 100.0))
    desk.ui.navigate('contacts')
    desk.ui.click(f'stranger-{peer}')


def test_received_text_grows_until_its_line_break():
    journal = Journal()
    for char in 'hey\bllo\r\nyou':
        journal.add_text('c1', char, sent=False)
    assert [x.text for x in journal.texts['c1']] == ['hello', 'you']


def test_sent_text_does_not_cut_the_line_being_received():
    journal = Journal()
    journal.add_text('c1', 'ab', sent=False)
    journal.add_text('c1', 'mine\n', sent=True)
    journal.add_text('c1', 'cd', sent=False)
    assert [(x.text, x.sent) for x in journal.texts['c1']] == [('abcd', False), ('mine', True)]


def test_wav_is_sent_to_the_call_and_the_same_button_stops_it(desk, tmp_path) -> None:
    desk.ui.navigate('history')
    desk.emit(CallChanged(CALL))
    tone = tmp_path / 'tone.wav'
    write_tone(tone)
    for path in (tmp_path / 'no.wav', tone):
        desk.ui.transport.file_answers.append(str(path))
        desk.ui.click('play-c1')
        time.sleep(0.05)  # Ardor delivers the dialog response on another thread
        desk.ui.settle()
    assert commands(desk, 'play into the call') == [('c1', str(tone))]

    desk.emit(CallChanged(replace(CALL, playing=str(tone))))
    desk.ui.click('play-c1')
    assert commands(desk, 'play into the call')[-1] == ('c1', None)


def test_text_tab_shows_what_arrives_and_sends_a_line(desk) -> None:
    desk.ui.navigate('history')
    desk.emit(CallChanged(CALL), TextSeen('c1', 'olá', sent=False))
    desk.ui.change('trace-tab', 'text')
    assert desk.ui.find('text-0').props['text'] == 'olá'

    desk.ui.send('text-composer', 'submit', 'tudo bem?')
    assert commands(desk, 'send text') == [('c1', 'tudo bem?\n')]


def test_typing_notice_shows_until_the_message_arrives(desk) -> None:
    open_chat(desk)
    desk.emit(TypingSeen('"Ana" <sip:ana@pbx.test>;tag=1', typing=True))
    assert desk.ui.find('typing')
    desk.emit(MessageReceived(DIRECT, 'sip:ana@pbx.test', 'pronto', 101.0))
    assert not desk.state.messages.typing


def test_typing_is_told_once_and_ends_after_a_pause(desk, monkeypatch) -> None:
    now = SimpleNamespace(value=1000.0)
    clock = SimpleNamespace(monotonic=lambda: now.value, time=time.time)
    monkeypatch.setattr(messages, 'time', clock)
    open_chat(desk)
    desk.ui.send('composer', 'change', 'o')
    desk.ui.send('composer', 'change', 'ol')
    assert [c[-1] for c in commands(desk, 'typing notice')] == [True]
    now.value += messages.TYPING_IDLE + 1
    session = desk.ui.session
    session.submit(session.apply_handler, messages.MessagesState.typing_tick).result()
    assert [c[-1] for c in commands(desk, 'typing notice')] == [True, False]


def test_simulated_loss_reaches_the_engine_and_is_validated():
    assert Prefs(rx_drop_pct=10).engine().rx_drop_pct == 10
    with pytest.raises(ValueError, match='0'):
        Prefs(tx_drop_pct=101)


def test_simulated_loss_is_announced_in_the_header(desk) -> None:
    desk.ui.navigate('settings')
    desk.ui.click('section-audio')
    desk.ui.send('tx-drop', 'input', 20)
    desk.ui.click('prefs-save')
    assert desk.state.prefs.saved.tx_drop_pct == 20
    desk.ui.navigate('home')
    assert desk.ui.find('loss-warning')
