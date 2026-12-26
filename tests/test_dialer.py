"""The dialer: modes, redial, message and the docked column."""

import pytest

from sonare.desk.layout import DOCK_MAX, DOCK_MIN, DOCK_WIDTH, clamp_dock
from sonare.desk.state import DeskState
from sonare.telephony.models import DIRECT, CallEnded, EngineStarted
from test_history import RECORD


def with_account(desk):
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': 'segredo'}.items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    account = desk.state.accounts[-1].account
    desk.ui.click('fab')
    desk.ui.change('outgoing', account.id)
    return account


def run(desk, handler) -> None:
    desk.ui.session.submit(desk.ui.session.apply_handler, handler).result()
    desk.ui.settle()


def saved(desk):
    return desk.store.accounts()[-1]


def test_dnd_mode_flips_and_saves_the_selected_account(desk) -> None:
    with_account(desk)
    desk.ui.change('mode-dnd', True)
    assert saved(desk).dnd
    assert desk.state.accounts[-1].account.dnd
    desk.ui.change('mode-dnd', False)
    assert not saved(desk).dnd


def test_auto_answer_mode_flips_and_saves_the_selected_account(desk) -> None:
    with_account(desk)
    desk.ui.change('mode-auto', True)
    assert saved(desk).auto_answer
    desk.ui.change('mode-auto', False)
    assert not saved(desk).auto_answer


def test_record_mode_flips_and_saves_the_preference(desk) -> None:
    desk.ui.click('fab')
    desk.ui.change('mode-record', True)
    assert desk.state.auto_record
    assert desk.store.get('auto_record') == '1'


def test_dnd_and_auto_are_disabled_on_direct_calls(desk) -> None:
    desk.ui.click('fab')
    assert desk.state.outgoing == DIRECT
    assert desk.ui.find('mode-dnd').props['disabled']
    assert desk.ui.find('mode-auto').props['disabled']
    assert not desk.ui.find('mode-record').props.get('disabled')


def test_a_contact_in_the_dialer_is_called_and_not_the_last_number(desk) -> None:
    desk.ui.navigate('contacts')
    desk.ui.click('new-contact')
    desk.ui.type('c-name', 'Diego Alves')
    desk.ui.type('c-number-0', '1007@pbx.test')
    desk.ui.click('c-save')
    desk.emit(EngineStarted(('PCMA/8000/1',), '0.1.38'), CallEnded(RECORD))
    desk.ui.click('fab')
    desk.ui.change('dialer-tab', 'contacts')
    desk.ui.click(f'dial-contact-{desk.state.contacts.items[0].id}')
    dialed = [c[2] for c in desk.engine.commands if c[0] == 'dial']
    assert len(dialed) == 1
    assert '1007@pbx.test' in dialed[0]


def test_redial_is_disabled_until_a_number_was_dialed(desk) -> None:
    desk.ui.click('fab')
    assert desk.ui.find('redial').props['disabled']


def test_message_button_opens_the_chat_with_the_typed_number(desk) -> None:
    desk.ui.click('fab')
    desk.ui.type('number', '1002@10.0.0.5')
    desk.ui.click('message')
    assert desk.ui.page == 'messages'
    assert '1002@10.0.0.5' in repr(desk.state.contacts)


def test_docking_pins_the_column_and_persists(desk) -> None:
    desk.ui.click('fab')
    desk.ui.click('dialer-dock')
    assert desk.state.desk.docked
    assert desk.store.get('dialer_docked') == '1'
    assert desk.ui.find('dialer').kind == 'sidepanel'
    desk.ui.click('fab')  # closes
    assert not desk.state.desk.dialer
    run(desk, DeskState.boot)  # the next start comes back with the phone docked
    assert desk.state.desk.dialer
    desk.ui.click('dialer-dock')
    assert not desk.state.desk.docked
    assert desk.store.get('dialer_docked') == '0'


def test_dragging_the_docked_column_persists_its_width(desk) -> None:
    desk.ui.click('fab')
    desk.ui.click('dialer-dock')
    assert desk.ui.find('dialer').props['size'] == DOCK_WIDTH

    desk.ui.send('dialer', 'change', 400)

    assert desk.state.desk.dock_width == 400
    assert desk.store.get('dock_width') == '400'
    desk.store.set('dock_width', '350')
    run(desk, DeskState.boot)  # the next start comes back with the stored width
    assert desk.ui.find('dialer').props['size'] == 350


@pytest.mark.parametrize(
    ('saved', 'width'), [('9999', DOCK_MAX), ('10', DOCK_MIN), ('x', DOCK_WIDTH)]
)
def test_saved_dock_width_stays_inside_the_limits(saved, width) -> None:
    assert clamp_dock(saved) == width


def test_dial_button_becomes_hangup_during_a_call_and_hangs_it_up(desk) -> None:
    from sonare.telephony.models import CallChanged, CallInfo

    live = CallInfo('c1', DIRECT, False, 'sip:1@h', 'CONFIRMED', answered_at=2.0, call_id='x')
    desk.ui.click('fab')
    assert 'Ligar' in desk.ui.texts()
    desk.emit(CallChanged(live))
    assert not desk.state.desk.dialer  # floating, it gets out of the ladder's way
    desk.ui.click('fab')
    assert 'Desligar' in desk.ui.texts()
    assert 'Ligar' not in desk.ui.texts()
    desk.ui.click('dial')
    assert desk.engine.commands[-1] == ('hang up', 'c1', 'hangup')
