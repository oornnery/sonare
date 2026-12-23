"""The whole UI, without a window, over a fake engine."""

import os
import sys
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from sonare import autostart
from sonare.app import main, prepare_display, relaunch_command
from sonare.state import Sonare
from sonare.telephony.models import (
    DIRECT,
    AccountFailed,
    CallChanged,
    CallEnded,
    CallInfo,
    CallRecord,
    CommandFailed,
    EngineStarted,
    RegistrationChanged,
)

RUNNING = EngineStarted(('PCMA/8000/1',), '0.1.25')


def add_account(desk, password='segredo'):  # noqa: S107 - test password
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', '1001')
    desk.ui.type('f-password', password)
    desk.ui.click('f-save')
    return desk.state.accounts[-1].account


CALL = CallInfo('c1', DIRECT, False, 'sip:1002@10.0.0.5', 'CALLING', started_at=100.0)
RECORD = CallRecord('c1', DIRECT, False, 'sip:1002@10.0.0.5', 100.0, 101.0, 131.0, 30.0, 200, 'OK')


def call(ref: str = 'c1', **changes: Any) -> CallInfo:
    return replace(CALL, ref=ref, **changes)


def record(**changes: Any) -> CallRecord:
    return replace(RECORD, **changes)


def test_boot_starts_the_engine_and_shows_it_running(desk) -> None:
    assert desk.engine.commands[0] == ('start', ())
    desk.emit(RUNNING)
    assert desk.state.engine == 'running'
    assert 'Engine ativa' in desk.ui.texts()


def test_saving_an_account_opens_it_with_the_password_and_never_stores_the_password(desk) -> None:
    account = add_account(desk)

    assert desk.engine.commands[-1] == ('open account', account, 'segredo')
    assert desk.store.accounts() == (account,)
    dump = '\n'.join(desk.store.db.iterdump())
    assert 'segredo' not in dump
    assert desk.state.form.password.value == ''


def test_account_without_server_shows_the_error_and_saves_nothing(desk) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.click('f-save')

    assert desk.state.form.error == 'Servidor e usuário são obrigatórios'
    assert desk.store.accounts() == ()


def test_registration_events_move_only_their_own_account(desk) -> None:
    first = add_account(desk)
    second = add_account(desk)

    desk.emit(
        RegistrationChanged(first.id, 200, 'OK', True), AccountFailed(second.id, '403 Forbidden')
    )

    assert [(v.status, v.detail) for v in desk.state.accounts] == [
        ('registered', '200 OK'),
        ('failed', '403 Forbidden'),
    ]


def test_dialing_a_bare_number_without_an_account_is_refused(desk) -> None:
    desk.emit(RUNNING)
    desk.ui.click('fab')
    desk.ui.type('number', '1002')
    desk.ui.click('dial')

    assert not [c for c in desk.engine.commands if c[0] == 'dial']
    assert desk.ui.toasts[-1].startswith('Sem conta escolhida')


def test_keypad_and_dial_send_the_normalized_target(desk) -> None:
    desk.emit(RUNNING)
    account = add_account(desk)
    desk.ui.click('fab')
    desk.ui.change('outgoing', account.id)
    for key in '10':
        desk.ui.click(f'key-{key}')
    desk.ui.type('number', '(11) 4002-8922')
    desk.ui.click('dial')

    assert desk.engine.commands[-1] == ('dial', account.id, '1140028922')
    assert desk.state.number.value == ''


def test_incoming_call_can_be_answered_from_any_page(desk) -> None:
    desk.ui.navigate('settings')
    desk.emit(CallChanged(call(incoming=True, state='INCOMING')))

    desk.ui.click('answer-c1')

    assert desk.engine.commands[-1] == ('answer', 'c1', 0.0)


def test_events_of_one_call_do_not_touch_another(desk) -> None:
    desk.emit(CallChanged(call('c1')), CallChanged(call('c2', remote='sip:9@h')))
    desk.emit(CallChanged(call('c1', state='CONFIRMED', answered_at=5.0, held=True)))

    assert [(c.ref, c.state, c.held) for c in desk.state.calls] == [
        ('c1', 'CONFIRMED', True),
        ('c2', 'CALLING', False),
    ]


def test_ended_call_leaves_the_screen_and_survives_in_the_history(desk) -> None:
    desk.emit(CallChanged(call()), CallEnded(record()))

    assert desk.state.calls == ()
    saved = desk.store.calls()
    assert [(r.remote, r.duration, r.account_label) for r in saved] == [
        ('sip:1002@10.0.0.5', 30.0, 'Direto (IP ou URI)')
    ]
    desk.ui.navigate('history')
    assert '1002@10.0.0.5' in desk.ui.texts()


def test_technical_data_is_always_on_without_an_engineering_switch(desk) -> None:
    desk.ui.navigate('settings')

    assert desk.state.engineering is True
    with pytest.raises(LookupError):
        desk.ui.find('engineering')


def test_failed_command_becomes_a_toast(desk) -> None:
    desk.emit(CommandFailed('dial', 'Conta indisponível'))

    assert desk.ui.toasts[-1] == 'A engine SIP recusou o comando'


def test_closing_the_window_does_not_wait_for_the_engine(desk) -> None:
    desk.ui.close()  # `main` stops the engine after the window is gone

    assert ('stop',) not in desk.engine.commands


def test_quit_closes_the_app_when_no_call_is_up(desk) -> None:
    desk.ui.press('ctrl+q')

    assert desk.ui.transport.closed


def test_quit_asks_first_while_a_call_is_up(desk) -> None:
    desk.emit(CallChanged(call('c1')))

    desk.ui.press('ctrl+q')

    assert not desk.ui.transport.closed
    desk.ui.answer('yes')
    assert desk.ui.transport.closed


def test_switching_profile_closes_sonare_to_open_it_again_on_the_other(desk, monkeypatch) -> None:
    chosen = []
    monkeypatch.setattr('sonare.paths.use_profile', chosen.append)
    desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.switch_profile, 'work').result()
    desk.ui.settle()

    assert chosen == ['work']
    assert desk.services.relaunch is True
    assert desk.ui.transport.closed


def test_profile_does_not_switch_during_a_call(desk, monkeypatch) -> None:
    monkeypatch.setattr('sonare.paths.use_profile', lambda name: pytest.fail('switched'))
    desk.emit(CallChanged(call('c1')))
    desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.switch_profile, 'work').result()
    desk.ui.settle()

    assert not desk.ui.transport.closed
    assert desk.ui.toasts[-1] == 'Desligue antes de trocar de perfil'


@pytest.mark.parametrize(
    ('executable', 'appimage', 'head'),
    [
        ('/usr/bin/python3', '', ['/usr/bin/python3', '-m', 'sonare']),
        ('', '', ['/opt/Sonare/Sonare']),  # the packaged Windows app has no `sys.executable`
        ('/mnt/S/python3', '/opt/Sonare.AppImage', ['/opt/Sonare.AppImage']),
        ('/usr/bin/python3', '/opt/Editor.AppImage', ['/usr/bin/python3', '-m', 'sonare']),
    ],
)
def test_reopening_keeps_the_command_line_options(monkeypatch, executable, appimage, head) -> None:
    monkeypatch.setattr('sys.executable', executable)
    monkeypatch.setattr('sys.orig_argv', ['/opt/Sonare/Sonare'])
    monkeypatch.setenv('APPIMAGE', appimage)
    monkeypatch.setenv('APPDIR', '/mnt/S')
    monkeypatch.setattr('sys.argv', ['sonare', '--web', '--port', '8799'])

    assert relaunch_command() == [*head, '--web', '--port', '8799']
    assert autostart.command() == head


def test_sonare_opens_again_where_qt_is_not_installed(monkeypatch, tmp_path) -> None:
    started, stopped = [], []

    def build(services):
        services.relaunch = True  # what a profile switch leaves behind
        return SimpleNamespace(run=lambda: None)

    monkeypatch.setitem(sys.modules, 'PySide6', None)  # as on Windows and macOS
    monkeypatch.setattr('sys.argv', ['sonare', '--web'])
    monkeypatch.setattr('os._exit', lambda code: None)  # the exit guard outlives the test
    monkeypatch.setattr('sonare.app.root_dir', lambda: tmp_path)
    monkeypatch.setattr('sonare.app.data_dir', lambda: tmp_path)
    monkeypatch.setattr('sonare.app.build', build)
    monkeypatch.setattr('sonare.app.SipEngine.stop', lambda self: stopped.append(True))
    monkeypatch.setattr('subprocess.Popen', lambda command, **options: started.append(command))

    main()

    assert started == [relaunch_command()]
    assert stopped == [True]


@pytest.mark.parametrize('platform', ['', 'wayland;xcb'])
def test_no_display_ends_with_a_message_that_points_to_web_mode(monkeypatch, platform) -> None:
    monkeypatch.setattr('sys.platform', 'linux')
    monkeypatch.setenv('QT_QPA_PLATFORM', platform)
    for name in ('DISPLAY', 'WAYLAND_DISPLAY'):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(SystemExit, match='--web'):
        prepare_display()


def test_offscreen_platform_turns_the_gpu_off(monkeypatch) -> None:
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    monkeypatch.setenv('QTWEBENGINE_CHROMIUM_FLAGS', '--no-sandbox')
    monkeypatch.delenv('QT_QUICK_BACKEND', raising=False)

    prepare_display()

    assert os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] == '--no-sandbox --disable-gpu'
    assert os.environ['QT_QUICK_BACKEND'] == 'software'


def test_a_display_is_left_alone(monkeypatch) -> None:
    monkeypatch.setenv('DISPLAY', ':0')
    monkeypatch.delenv('QT_QPA_PLATFORM', raising=False)
    monkeypatch.delenv('QTWEBENGINE_CHROMIUM_FLAGS', raising=False)

    prepare_display()

    assert 'QTWEBENGINE_CHROMIUM_FLAGS' not in os.environ
