"""Home: the Notices, Quality and Mode cards, and the window options in Settings > General."""

import os
import time
from collections import namedtuple
from dataclasses import replace

import pytest

from sonare import autostart
from sonare.desk import layout
from sonare.desk.state import DeskState
from sonare.telephony.models import (
    DIRECT,
    CallEnded,
    CallRecord,
    EngineFailed,
    RegistrationChanged,
    RtpSample,
    RtpSeen,
)

HOUR = 3600.0
DiskUsage = namedtuple('DiskUsage', 'total used free')


def add_local(desk, user: str) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', user)
    desk.ui.click('f-save')
    desk.ui.navigate('home')


def alerts(desk) -> set[str]:
    return {key for key in ('engine', 'accounts-failed', 'accounts-off', 'folder', 'disk', 'dnd')
            if has(desk, f'alert-{key}')}  # fmt: skip


def has(desk, key: str) -> bool:
    try:
        desk.ui.find(key)
    except LookupError:
        return False
    return True


# ---------------------------------------------------------------- Notices


def test_alerts_say_all_good_when_nothing_is_wrong(desk) -> None:
    assert alerts(desk) == set()
    assert 'Tudo certo' in desk.ui.texts()


def test_engine_failure_shows_an_alert_and_the_button_reconnects(desk) -> None:
    desk.emit(EngineFailed('sem áudio'))
    assert alerts(desk) == {'engine'}
    desk.ui.click('alert-go-engine')
    assert any(c[0] == 'reconnect' for c in desk.engine.commands)


def test_failed_account_alert_opens_the_accounts_filtered_by_failures(desk) -> None:
    add_local(desk, '6491')
    account = desk.state.accounts[0].account
    desk.emit(RegistrationChanged(account.id, 403, 'Forbidden', False))
    assert alerts(desk) == {'accounts-failed'}
    desk.ui.click('alert-go-accounts-failed')
    assert desk.ui.page == 'accounts'
    assert desk.state.account_tab == 'failed'


def test_unregistered_account_alert_appears_only_for_enabled_accounts(desk) -> None:
    add_local(desk, '6491')
    account = desk.state.accounts[0].account
    desk.emit(RegistrationChanged(account.id, 200, 'OK', False))
    assert alerts(desk) == {'accounts-off'}
    desk.ui.click('alert-go-accounts-off')
    assert desk.ui.page == 'accounts'


def test_recording_folder_that_cannot_be_written_points_to_the_settings(desk, monkeypatch) -> None:
    monkeypatch.setattr('sonare.ui.home_cards.os.access', lambda *_: False)
    desk.ui.navigate('settings')
    desk.ui.navigate('home')
    assert alerts(desk) == {'folder'}
    desk.ui.click('alert-go-folder')
    assert desk.ui.page == 'settings'
    assert desk.state.prefs.section == 'recording'


def test_low_disk_alert_only_below_the_limit(desk, monkeypatch) -> None:
    monkeypatch.setattr('shutil.disk_usage', lambda _: DiskUsage(10**12, 10**12 - 10**8, 10**8))
    desk.ui.navigate('settings')
    desk.ui.navigate('home')
    assert alerts(desk) == {'disk'}
    desk.ui.click('alert-go-disk')
    assert desk.state.prefs.section == 'recording'
    monkeypatch.setattr('shutil.disk_usage', lambda _: DiskUsage(10**12, 0, 10**12))
    desk.ui.navigate('history')
    desk.ui.navigate('home')
    assert alerts(desk) == set()


def test_dnd_alert_button_turns_it_off_on_every_account(desk) -> None:
    add_local(desk, '6491')
    desk.ui.click('dnd-all')
    assert alerts(desk) == {'dnd'}
    desk.ui.click('alert-go-dnd')
    assert not any(v.account.dnd for v in desk.state.accounts)
    assert alerts(desk) == set()


# ---------------------------------------------------------------- Quality


def sample(**changes) -> RtpSample:
    base = RtpSample(1.0, 'PCMA', 100, 0, 0.0, 2.0, 100, None, None, None, None)
    return replace(base, **changes)


def finished(desk, ref: str, ago: float, mos: float, codec: str, jitter=None, loss=0.0) -> None:
    started = time.time() - ago
    desk.emit(RtpSeen(ref, sample(rx_jitter_ms=jitter, rx_loss_pct=loss)))
    desk.emit(
        CallEnded(
            CallRecord(
                ref,
                DIRECT,
                False,
                'sip:1@h',
                started,
                started + 1,
                started + 31,
                30.0,
                200,
                'OK',
                codec=codec,
                mos=mos,
            )
        )
    )


def stat(desk, key: str) -> str:
    """The Stat value and what sits below it (the codec's MOS)."""
    props = desk.ui.find(key).props
    return f'{props["value"]} {props.get("delta") or ""}'


def test_quality_without_calls_shows_dashes_not_zeros(desk) -> None:
    for key in ('q-mos', 'q-jitter', 'q-loss', 'q-best', 'q-worst'):
        assert '—' in stat(desk, key)
    assert '0' in stat(desk, 'q-low')


def test_quality_averages_the_stored_calls_of_the_period(desk) -> None:
    finished(desk, 'a', HOUR, 4.2, 'PCMA', jitter=4.0, loss=1.0)
    finished(desk, 'b', 2 * HOUR, 3.0, 'G722', jitter=8.0, loss=3.0)
    finished(desk, 'c', 3 * 24 * HOUR, 1.0, 'PCMU', jitter=50.0, loss=50.0)  # outside the 24 h
    assert '3,60' in stat(desk, 'q-mos')
    assert '6,0 ms' in stat(desk, 'q-jitter')
    assert '2,00 %' in stat(desk, 'q-loss')
    assert '1' in stat(desk, 'q-low')  # only the MOS 3.0 one is below 3.5
    assert 'PCMA' in stat(desk, 'q-best')
    assert 'G722' in stat(desk, 'q-worst')
    desk.ui.change('quality-range', '7d')
    assert '2,73' in stat(desk, 'q-mos')
    assert 'PCMU' in stat(desk, 'q-worst')


def test_a_single_codec_has_no_worst_one(desk) -> None:
    finished(desk, 'a', HOUR, 4.2, 'PCMA')
    assert 'PCMA' in stat(desk, 'q-best')
    assert '—' in stat(desk, 'q-worst')


# ---------------------------------------------------------------- Mode


def test_mode_toggles_change_the_outgoing_account(desk) -> None:
    add_local(desk, '6491')
    add_local(desk, '6492')
    first, second = (v.account.id for v in desk.state.accounts)
    desk.ui.click(f'home-account-{second}')
    desk.ui.change('home-mode-dnd', True)
    desk.ui.change('home-mode-auto', True)
    by_id = {v.account.id: v.account for v in desk.state.accounts}
    assert by_id[second].dnd
    assert by_id[second].auto_answer
    assert not by_id[first].dnd
    desk.ui.change('home-mode-record', True)
    assert desk.state.auto_record


def test_mode_all_switch_follows_the_header_bell(desk) -> None:
    add_local(desk, '6491')
    desk.ui.click('dnd-all')
    assert desk.ui.find('home-mode-all').props['checked']
    desk.ui.change('home-mode-all', False)
    assert not any(v.account.dnd for v in desk.state.accounts)


def test_mode_account_switches_are_disabled_on_a_direct_call(desk) -> None:
    assert desk.state.outgoing == DIRECT
    assert desk.ui.find('home-mode-dnd').props['disabled']


def test_new_cards_join_the_customize_system(desk) -> None:
    desk.ui.click('Personalizar')
    desk.ui.click('home-hide-alerts')
    assert 'alerts' in layout.hidden(desk.state.desk.home_cols)
    desk.ui.send('home-add', 'item:0')
    assert 'alerts' not in layout.hidden(desk.state.desk.home_cols)
    assert has(desk, 'home-hide-alerts')


# ---------------------------------------------------------------- Window (Settings > General)


def open_general(desk) -> None:
    desk.ui.navigate('settings')
    desk.ui.click('section-general')


def test_autostart_writes_and_removes_the_desktop_entry(desk, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr('sys.platform', 'linux')
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'cfg'))
    entry = tmp_path / 'cfg' / 'autostart' / 'sonare.desktop'
    open_general(desk)
    desk.ui.change('opt-autostart', True)
    text = entry.read_text(encoding='utf-8')
    assert 'Exec=' in text
    assert '-m sonare' in text
    assert desk.state.desk.autostart
    desk.ui.change('opt-autostart', False)
    assert not entry.exists()
    assert not desk.state.desk.autostart


def test_autostart_reads_the_entry_that_is_already_there(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr('sys.platform', 'linux')
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    assert not autostart.enabled()
    autostart.set_enabled(True)
    assert autostart.enabled()


def test_autostart_failure_keeps_the_switch_off(desk, tmp_path, monkeypatch) -> None:
    blocker = tmp_path / 'file'
    blocker.write_text('')
    monkeypatch.setenv('XDG_CONFIG_HOME', str(blocker))  # the folder cannot be created inside
    open_general(desk)
    desk.ui.change('opt-autostart', True)
    assert not desk.state.desk.autostart


def reopen(desk) -> None:
    """Runs again what the app does on open (the window already exists)."""
    desk.ui.session.submit(desk.ui.session.apply_handler, DeskState.boot).result()
    desk.ui.settle()


def window_actions(desk) -> list[str]:
    return [m['action'] for m in desk.ui.transport.messages if m['op'] == 'window']


def test_always_on_top_persists_and_is_applied_at_startup(desk) -> None:
    open_general(desk)
    desk.ui.change('opt-on-top', True)
    assert desk.store.get('on_top') == '1'
    assert 'on_top' in window_actions(desk)
    reopen(desk)
    assert desk.state.desk.on_top
    desk.ui.change('opt-on-top', False)
    assert desk.store.get('on_top') == '0'


def test_start_minimized_minimizes_the_window_once_on_startup(desk) -> None:
    assert 'minimize' not in window_actions(desk)
    open_general(desk)
    desk.ui.change('opt-minimized', True)
    assert desk.store.get('start_minimized') == '1'
    assert 'minimize' not in window_actions(desk)  # enabling the option does not minimize now
    reopen(desk)
    assert window_actions(desk).count('minimize') == 1


@pytest.mark.skipif(os.name == 'nt', reason='o .desktop é do Linux')
def test_desktop_entry_quotes_a_path_with_spaces(monkeypatch) -> None:
    monkeypatch.setattr(autostart, 'command', lambda: ['/opt/my app/python', '-m', 'sonare'])
    assert autostart._quoted(autostart.command()) == '"/opt/my app/python" -m sonare'
