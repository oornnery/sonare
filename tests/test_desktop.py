"""Tray and notifications: what they send to the app through the queue."""

import asyncio
import queue
import threading
import time
from dataclasses import replace
from typing import Any

import desktop_notifier
import pytest
from ardor import MenuCheck

from conftest import Desk
from sonare.desktop import ICON, ArdorNotifier, DesktopAction, Notifier
from sonare.telephony.models import CallChanged, CallInfo


class FakeNotifier:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.cleared: list[str] = []

    async def send(self, **fields) -> str:
        self.sent.append(fields)
        return f'n{len(self.sent)}'

    async def clear(self, identifier: str) -> None:
        self.cleared.append(identifier)


def running_notifier(events: queue.Queue[object]) -> tuple[Notifier, FakeNotifier]:
    notifier, fake = Notifier(events.put), FakeNotifier()
    notifier._notifier = fake
    notifier._loop = asyncio.new_event_loop()
    threading.Thread(target=notifier._loop.run_forever, daemon=True).start()
    return notifier, fake


def wait_until(check, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline, 'não aconteceu a tempo'
        time.sleep(0.01)


def test_incoming_call_notification_answers_and_rejects_through_the_queue() -> None:
    events: queue.Queue[object] = queue.Queue()
    notifier, fake = running_notifier(events)

    notifier.incoming('c1', 'Bob', 'Alice')
    wait_until(lambda: fake.sent)
    answer, reject = fake.sent[0]['buttons']
    answer.on_pressed()
    reject.on_pressed()
    fake.sent[0]['on_clicked']()

    assert [events.get_nowait() for _ in range(3)] == [
        DesktopAction('answer', 'c1'),
        DesktopAction('reject', 'c1'),
        DesktopAction('show'),
    ]
    notifier.stop()


def test_clearing_a_call_removes_its_notification() -> None:
    notifier, fake = running_notifier(queue.Queue())
    notifier.incoming('c1', 'Bob', '')
    wait_until(lambda: 'c1' in notifier._ids)

    notifier.clear('c1')

    wait_until(lambda: fake.cleared == ['n1'])
    notifier.stop()


def test_quitting_removes_the_notification_of_a_ringing_call() -> None:
    notifier, fake = running_notifier(queue.Queue())
    notifier.incoming('c1', 'Bob', '')
    wait_until(lambda: 'c1' in notifier._ids)

    notifier.stop()

    wait_until(lambda: fake.cleared == ['n1'])


def test_notifier_that_never_started_ignores_calls() -> None:
    notifier = Notifier(queue.Queue().put)

    notifier.incoming('c1', 'Bob', 'Alice')
    notifier.clear('c1')


def test_notifications_carry_the_sonare_icon(monkeypatch) -> None:
    made: list[dict[str, Any]] = []
    monkeypatch.setattr(desktop_notifier, 'DesktopNotifier', lambda **fields: made.append(fields))
    notifier = Notifier(queue.Queue().put)

    notifier.start()
    notifier.stop()

    assert made[0]['app_icon'].path == ICON
    assert ICON.is_file()


RINGING = CallInfo('c1', '', True, 'sip:9@h', 'INCOMING', started_at=1.0)


def test_linux_notification_answers_the_call_and_leaves_when_it_ends(desk) -> None:
    desk.services.notifier = ArdorNotifier(desk.engine.events.put)
    desk.emit(CallChanged(RINGING))

    note, _ = desk.ui.transport.notifications[0]
    assert note.stay
    assert [label for label, _ in note.actions] == ['Atender', 'Recusar']
    desk.ui.click_notification(action='Atender')
    desk.emit()
    assert desk.engine.commands[-1][:2] == ('answer', 'c1')

    desk.emit(CallChanged(replace(RINGING, state='CONFIRMED', answered_at=2.0)))
    assert desk.ui.dismissed_notifications == ['c1']


def test_linux_script_notification_goes_through_the_queue(desk) -> None:
    notifier = ArdorNotifier(desk.engine.events.put)

    assert notifier.message(' ', 'x' * 2000)
    desk.emit()

    assert desk.ui.notifications == [('Sonare', 'x' * 1024)]


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def incoming(self, ref: str, caller: str, account: str) -> None:
        self.calls.append(('incoming', ref, caller))

    def clear(self, ref: str) -> None:
        self.calls.append(('clear', ref))


def test_ringing_call_notifies_and_answering_clears_it(desk) -> None:
    recorder = Recorder()
    desk.services.notifier = recorder

    desk.emit(CallChanged(RINGING))
    desk.emit(CallChanged(replace(RINGING, state='CONFIRMED', answered_at=2.0)))

    assert recorder.calls == [('incoming', 'c1', 'sip:9@h'), ('clear', 'c1')]


def test_answer_from_the_notification_reaches_the_engine(desk) -> None:
    desk.emit(DesktopAction('answer', 'c1'))

    assert desk.engine.commands[-1][:2] == ('answer', 'c1')


def test_tray_show_and_answer_bring_the_window_forward(desk) -> None:
    desk.emit(DesktopAction('show'))
    desk.emit(DesktopAction('answer', 'c1'))

    focused = [m for m in desk.ui.transport.messages if m['op'] == 'window']
    # 'show' takes the window out of the tray
    assert [m['action'] for m in focused] == ['show', 'focus', 'show', 'focus']


class FakeTray:
    def __init__(self, *, running: bool = True) -> None:
        self.running = running


def window_actions(desk) -> list[str]:
    return [m['action'] for m in desk.ui.transport.messages if m['op'] == 'window']


def enable_close_to_tray(desk) -> None:
    desk.ui.navigate('settings')
    desk.ui.click('section-general')
    desk.ui.change('opt-tray', True)


def test_close_to_tray_is_off_and_disabled_without_a_running_tray(desk) -> None:
    desk.ui.navigate('settings')
    desk.ui.click('section-general')
    assert desk.ui.find('opt-tray').props['disabled']
    desk.services.tray = FakeTray(running=False)  # the tray exists, but did not start
    desk.ui.navigate('home')
    desk.ui.navigate('settings')
    assert desk.ui.find('opt-tray').props['disabled']


def test_close_to_tray_hides_the_window_instead_of_closing_it(desk) -> None:
    desk.services.tray = FakeTray()
    enable_close_to_tray(desk)
    assert desk.store.get('close_to_tray') == '1'

    assert desk.ui.try_close() is False  # the app stays open
    assert 'hide' not in window_actions(desk)  # here it would lock on Windows
    desk.emit()
    assert window_actions(desk)[-1] == 'hide'
    assert ('stop',) not in desk.engine.commands  # the engine stays up

    desk.emit(DesktopAction('show'))  # the tray's "Open Sonare" (pt-BR UI text)
    assert window_actions(desk)[-2:] == ['show', 'focus']


def test_close_to_tray_closes_normally_when_the_tray_is_gone(desk) -> None:
    desk.services.tray = FakeTray()
    enable_close_to_tray(desk)
    desk.services.tray = None  # the tray went down: hiding the window would lose it forever

    assert desk.ui.try_close() is True
    assert 'hide' not in window_actions(desk)


def test_close_without_the_option_closes_the_app(desk) -> None:
    desk.services.tray = FakeTray()
    assert desk.ui.try_close() is True
    assert 'hide' not in window_actions(desk)


def test_tray_quit_really_quits_even_with_close_to_tray_on(desk) -> None:
    desk.services.tray = FakeTray()
    enable_close_to_tray(desk)
    desk.emit(DesktopAction('quit'))
    assert desk.ui.transport.closed  # quit_app really closes


def open_general(desk) -> None:
    desk.ui.navigate('settings')
    desk.ui.click('section-general')


class FakeHotkeys:
    def __init__(self, works: bool) -> None:
        self.works, self.on = works, False

    def start(self) -> bool:
        self.on = self.works
        return self.works

    def stop(self) -> None:
        self.on = False


def test_global_shortcuts_stay_off_where_the_system_refuses_them(desk) -> None:
    desk.services.hotkeys = FakeHotkeys(works=False)
    open_general(desk)
    desk.ui.change('opt-global-keys', True)

    assert desk.state.desk.global_keys is False
    assert desk.store.get('global_keys') == '0'


def test_global_shortcuts_turn_on_and_act_only_on_a_call(desk) -> None:
    desk.services.hotkeys = FakeHotkeys(works=True)
    open_general(desk)
    desk.ui.change('opt-global-keys', True)
    assert desk.services.hotkeys.on is True
    assert desk.store.get('global_keys') == '1'

    desk.emit(DesktopAction('answer'), DesktopAction('hangup'))  # no call: nothing to do

    assert not [c for c in desk.engine.commands if c[0] in ('answer', 'hangup')]


def dnd_item(desk) -> MenuCheck:
    return next(e for e in desk.ui.tray.entries if isinstance(e, MenuCheck))


@pytest.fixture
def tray_desk(tmp_path):
    desk = Desk(tmp_path, tray=True)
    yield desk
    desk.ui.close()  # Quit closes the window only: the timer would go on into the next tests


def test_linux_tray_runs_and_its_menu_follows_do_not_disturb(tray_desk) -> None:
    desk = tray_desk
    assert desk.services.tray is not None
    assert desk.services.tray.running
    desk.ui.session.tray_on = False  # Ardor found no tray on this desktop
    assert not desk.services.tray.running
    desk.ui.session.tray_on = True

    assert dnd_item(desk).disabled  # no account to silence
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', '1001')
    desk.ui.click('f-save')

    desk.ui.tray.pick('Não perturbe')
    desk.emit()
    assert dnd_item(desk).checked
    assert desk.store.accounts()[0].dnd

    desk.ui.tray.pick('Abrir o Sonare')
    desk.emit()
    assert window_actions(desk)[-2:] == ['show', 'focus']
    desk.ui.tray.pick('Sair')
    desk.emit()
    assert desk.ui.transport.closed
