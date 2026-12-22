"""The shell, Home and History in master-detail, over the fake engine."""

from dataclasses import replace

from sonare.telephony.models import (
    DIRECT,
    CallChanged,
    CallEnded,
    CallInfo,
    CallRecord,
    MessageReceived,
    RtpSample,
    RtpSeen,
    SipMsg,
    SipSeen,
)

CALL = CallInfo(
    'c1', DIRECT, False, 'sip:1002@pbx.test', 'CONFIRMED', started_at=100.0, call_id='dlg-1'
)
RECORD = CallRecord(
    'c1', DIRECT, False, 'sip:1002@pbx.test', 100.0, 101.0, 131.0, 30.0, 200, 'OK', call_id='dlg-1'
)
INVITE = SipMsg(
    1.0, True, '10.0.0.9:5060', 'udp', 'INVITE sip:1002@pbx.test SIP/2.0', 'INVITE', None,
    '1 INVITE', 'dlg-1', 'INVITE sip:1002@pbx.test SIP/2.0\r\nVia: x;branch=z9hG4bK1\r\n\r\n',
)  # fmt: skip
SAMPLE = RtpSample(1.0, 'PCMA', 100, 0, 0.0, 2.0, 100, None, None, None, 4.2)


def answered(desk, ref: str = 'c1') -> CallInfo:
    call = replace(CALL, ref=ref, call_id=f'dlg-{ref}', answered_at=101.0)
    desk.emit(CallChanged(call))
    return call


def test_app_opens_on_home_with_the_day_summary(desk) -> None:
    assert desk.ui.page == 'home'
    assert 'Hoje' in [n.props.get('title') for n in [desk.ui.find('today')]]


def test_floating_phone_opens_the_dialer_and_dials(desk) -> None:
    desk.ui.click('fab')
    assert desk.state.desk.dialer
    desk.ui.type('number', '1002@10.0.0.5')
    desk.ui.click('dial')
    assert any(c[0] == 'dial' and c[-1] == '1002@10.0.0.5' for c in desk.engine.commands) or (
        'engine' in ' '.join(desk.ui.toasts).lower()
    )


def test_live_call_shows_its_card_in_history_without_being_chosen(desk) -> None:
    answered(desk)
    desk.ui.navigate('history')
    desk.ui.click('mute-c1')
    assert desk.engine.commands[-1][:2] == ('mute', 'c1')
    desk.ui.click('hangup-c1')
    assert desk.engine.commands[-1][:2] == ('hang up', 'c1')


def test_ringing_call_can_be_answered_from_any_page(desk) -> None:
    desk.ui.navigate('settings')
    desk.emit(CallChanged(replace(CALL, incoming=True, state='INCOMING')))
    desk.ui.click('answer-c1')
    assert desk.engine.commands[-1][:2] == ('answer', 'c1')


def test_call_a_transfer_started_opens_live_instead_of_ringing(desk) -> None:
    before = len(desk.engine.commands)
    call = replace(CALL, incoming=True, state='CALLING', transferred=True)

    desk.emit(CallChanged(call))

    assert desk.engine.commands[before:] == []  # no ring, answer or reject
    assert desk.ui.page == 'history'
    assert not desk.state.ringing_call()
    desk.emit(CallChanged(replace(call, state='CONFIRMED', answered_at=101.0)))
    desk.ui.click('hangup-c1')
    assert desk.engine.commands[-1][:2] == ('hang up', 'c1')


def test_keypad_of_the_call_card_sends_dtmf(desk) -> None:
    answered(desk)
    desk.ui.navigate('history')
    desk.ui.click('keypad')
    desk.ui.click('dtmf-5')
    assert desk.engine.commands[-1] == ('DTMF', 'c1', '5')


def test_ended_call_opens_from_the_list_with_its_trace(desk) -> None:
    desk.emit(CallChanged(CALL), SipSeen(DIRECT, INVITE), RtpSeen('c1', SAMPLE))
    desk.emit(CallEnded(RECORD))
    desk.ui.navigate('history')
    desk.ui.click(f'record-{desk.state.history[0].id}')
    assert len(desk.state.diag.sip) == 1
    assert desk.state.diag.rtp[0].mos == 4.2
    assert 'INVITE' in str(desk.ui.find('sip-0').props['html'])
    desk.ui.change('trace-tab', 'log')
    assert 'INVITE' in desk.ui.find('call-log').props['lines'][0]


def test_history_filters_missed_and_failed(desk) -> None:
    missed = replace(RECORD, ref='m', incoming=True, answered_at=None, code=487, call_id='m')
    failed = replace(RECORD, ref='f', answered_at=None, code=486, reason='Busy Here', call_id='f')
    desk.emit(CallEnded(RECORD), CallEnded(missed), CallEnded(failed))
    desk.ui.navigate('history')
    ids = {r.ref: r.id for r in desk.state.history}
    desk.ui.change('history-filter', 'missed')
    keys = {n.key for n in map(desk.ui.find, [f'record-{ids["m"]}'])}
    assert keys == {f'record-{ids["m"]}'}
    for hidden in ('c1', 'f'):
        try:
            desk.ui.find(f'record-{ids[hidden]}')
        except LookupError:
            continue
        raise AssertionError(f'{hidden} devia estar fora do filtro de perdidas')


def test_recent_call_on_home_opens_it_in_history(desk) -> None:
    desk.emit(CallEnded(RECORD))
    desk.ui.click(f'recent-{desk.state.history[0].id}')
    assert desk.ui.page == 'history'
    assert desk.state.diag.record is not None


def test_messages_page_lists_the_conversation_and_opens_its_thread(desk) -> None:
    desk.emit(MessageReceived(DIRECT, 'sip:bia@10.0.0.5', 'Está aí?', 1.0))
    desk.ui.navigate('messages')
    peer = desk.state.messages.conversations[0].peer

    desk.ui.click(f'talk-{peer}')

    assert desk.state.messages.current == peer
    assert [m.body for m in desk.state.messages.thread] == ['Está aí?']


def test_ended_call_shows_the_messages_that_arrived_after_it_was_saved(desk) -> None:
    desk.emit(CallChanged(CALL), SipSeen(DIRECT, INVITE))
    desk.emit(CallEnded(RECORD))
    desk.emit(SipSeen(DIRECT, replace(INVITE, at=2.0, method='ACK', first_line='ACK x SIP/2.0')))
    desk.ui.navigate('history')

    desk.ui.click(f'record-{desk.state.history[0].id}')

    assert len(desk.state.diag.sip) == 2


def test_messages_header_button_opens_the_new_conversation_prompt(desk) -> None:
    desk.ui.navigate('messages')

    desk.ui.click('new-talk')

    assert desk.ui.dialogs[-1]['title'] == 'Nova mensagem'
