"""The header: do-not-disturb bell, light/dark and appearance; and the call that opens History."""

from dataclasses import replace

from sonare.state import Sonare
from sonare.telephony.models import DIRECT, Account, CallChanged, CallInfo

LIVE = CallInfo('c1', DIRECT, False, 'sip:1002@10.0.0.5', 'CALLING', started_at=1.0, call_id='x1')


def two_accounts(desk) -> None:
    desk.store.save_account(Account(id='a', label='Um', server='h', user='1'))
    desk.store.save_account(Account(id='b', label='Dois', server='h', user='2'))
    desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.boot).result()
    desk.ui.settle()


def stored_dnd(desk) -> list[bool]:
    return [a.dnd for a in desk.store.accounts()]


def test_bell_turns_dnd_on_for_every_enabled_account_and_persists(desk) -> None:
    two_accounts(desk)
    desk.ui.click('dnd-all')
    assert stored_dnd(desk) == [True, True]
    assert 'ligado em 2 de 2' in desk.ui.find('dnd-all').props['tooltip']


def test_bell_turns_dnd_off_everywhere_when_any_account_has_it(desk) -> None:
    two_accounts(desk)
    desk.ui.click('dnd-all')
    desk.ui.navigate('accounts')
    desk.ui.click('dnd-a')  # one account receives again; another stays on do not disturb
    assert stored_dnd(desk) == [False, True]
    desk.ui.click('dnd-all')
    assert stored_dnd(desk) == [False, False]


def test_bell_shows_how_many_accounts_have_dnd(desk) -> None:
    two_accounts(desk)
    assert 'Não perturbe em todas as contas' in desk.ui.find('dnd-all').props['tooltip']
    desk.ui.click('dnd-all')
    assert '2 de 2 contas' in desk.ui.find('dnd-all').props['tooltip']


def test_light_dark_button_flips_the_mode(desk) -> None:
    desk.ui.click('mode')
    first = desk.state.prefs.look.mode
    desk.ui.click('mode')
    assert {first, desk.state.prefs.look.mode} == {'light', 'dark'}


def test_dialing_opens_the_history_with_the_live_call(desk) -> None:
    desk.ui.navigate('home')
    desk.emit(CallChanged(LIVE))
    assert desk.ui.page == 'history'
    assert desk.state.diag.selected == 'x1'


def test_answering_an_incoming_call_opens_the_history(desk) -> None:
    desk.emit(CallChanged(replace(LIVE, incoming=True, state='INCOMING')))
    desk.ui.navigate('home')
    desk.emit(CallChanged(replace(LIVE, incoming=True, state='CONFIRMED', answered_at=2.0)))
    assert desk.ui.page == 'history'


def test_a_call_started_by_a_script_does_not_steal_the_screen(desk, monkeypatch) -> None:
    monkeypatch.setattr('sonare.state.script_running', lambda: True)
    desk.ui.navigate('home')
    desk.emit(CallChanged(LIVE))
    assert desk.ui.page == 'home'
