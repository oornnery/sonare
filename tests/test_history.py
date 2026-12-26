"""History: the call detail, the ladder with the message beside it and the buttons."""

import json
from dataclasses import replace

from sonare.state import Sonare
from sonare.telephony.models import (
    DIRECT,
    CallChanged,
    CallEnded,
    CallRecord,
    Digit,
    DtmfEnded,
    DtmfSeen,
    EngineStarted,
    LevelsSeen,
    RtpSeen,
    SipSeen,
)
from test_diagnostics import CALL, DIALOG, RECORD, msg, sample

OK = 'SIP/2.0 200 OK\r\nVia: SIP/2.0/UDP 10.0.0.2:5070;branch=z9hG4bKabc\r\nCSeq: 1 CANCEL\r\n\r\n'


def open_dialog(desk, *extra) -> None:
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')))
    desk.emit(*(SipSeen(DIRECT, m) for m in DIALOG), *extra)
    desk.ui.navigate('history')


def tree(desk) -> str:
    return json.dumps(desk.ui.tree.to_json(), ensure_ascii=False)


def html_of(desk, key: str) -> str:
    return str(desk.ui.find(key).props['html'])


def test_selecting_a_ladder_row_shows_its_headers_as_a_table(desk) -> None:
    open_dialog(desk)
    desk.ui.send('sip-0', 'h1')
    table = html_of(desk, 'sip-table')
    assert desk.state.diag.message == 0
    assert '<span>Via</span>' in table
    assert 'branch=z9hG4bKabc' in table
    assert '<span>m</span>' in table  # the SDP comes as lines after the headers


def test_raw_shows_the_sanitized_text_and_never_the_credentials(desk) -> None:
    open_dialog(desk)
    desk.ui.send('sip-0', 'h1')
    desk.ui.change('sip-view', 'raw')
    shown = html_of(desk, 'sip-raw')
    assert '<span class="tone-request">INVITE</span>' in shown
    assert 'sip:1002@pbx.test' in shown
    assert '&lt;removed&gt;' in shown
    assert 'deadbeef' not in shown
    assert 'hunter2' not in shown


def test_the_last_message_is_open_until_another_is_chosen(desk) -> None:
    open_dialog(desk)
    assert desk.state.diag.message == -1
    assert 'hl-code">200</span>' in html_of(desk, 'sip-table')


def test_message_title_names_the_request_a_response_answers(desk) -> None:
    ok = replace(msg(3.0, 'SIP/2.0 200 OK', False, OK), cseq='1 CANCEL')
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')), SipSeen(DIRECT, ok))
    desk.ui.navigate('history')
    assert '200 OK · CANCEL' in tree(desk)


def test_ladder_header_names_both_sides_with_their_address(desk) -> None:
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')), SipSeen(DIRECT, DIALOG[0]))
    desk.ui.navigate('history')
    shown = tree(desk)
    assert '10.0.0.2:5070' in shown  # the Via of the first request
    assert '10.0.0.9:5060' in shown  # the peer


def test_dtmf_and_rtp_start_show_up_as_ladder_rows(desk) -> None:
    call = replace(CALL, call_id='dlg-1')
    open_dialog(
        desk,
        RtpSeen('c1', sample(2.0)),
        DtmfSeen('c1', Digit(3.0, '5', False)),
        DtmfEnded('c1', '5', 160),
    )
    desk.emit(CallChanged(replace(call, answered_at=101.0)))
    shown = tree(desk)
    assert 'DTMF 5 · RFC 4733 · 160 ms' in shown
    assert 'RTP recebido · PCMA' in shown


def test_close_button_deselects_the_call(desk) -> None:
    open_dialog(desk)
    assert 'call-card' in tree(desk)
    desk.ui.click('close-call')
    assert 'call-card' not in tree(desk)
    assert 'Nenhuma chamada escolhida' in tree(desk)


def test_ended_call_shows_only_the_buttons_that_work(desk) -> None:
    desk.emit(CallEnded(replace(RECORD, call_id='dlg-1')))
    desk.ui.navigate('history')
    desk.ui.click(f'record-{desk.state.history[0].id}')
    assert 'Mudo' not in tree(desk)
    assert 'Transferir' not in tree(desk)
    assert not desk.ui.find(f'redial-{desk.state.history[0].id}').props.get('disabled')


def test_call_again_dials_the_open_call_and_not_the_last_one(desk) -> None:
    old = replace(RECORD, ref='old', call_id='old', incoming=True, remote='sip:1005@pbx.test')
    desk.emit(EngineStarted(('PCMA/8000/1',), '0.1.38'), CallEnded(old))
    desk.emit(CallEnded(replace(RECORD, ref='new', call_id='new')))
    opened = next(r for r in desk.state.history if '1005' in r.remote)
    desk.ui.navigate('history')
    desk.ui.click(f'record-{opened.id}')
    desk.ui.click(f'redial-{opened.id}')
    dialed = [c[2] for c in desk.engine.commands if c[0] == 'dial']
    assert len(dialed) == 1
    assert '1005@pbx.test' in dialed[0]


def test_failed_outgoing_call_says_why_in_its_badge(desk) -> None:
    failed = CallRecord('c2', DIRECT, False, 'sip:1009@pbx.test', 1.0, None, 3.0, 0.0, 487, 'Busy')
    desk.emit(CallEnded(failed))
    desk.ui.navigate('history')
    desk.ui.click(f'record-{desk.state.history[0].id}')
    assert 'Falhou 487' in tree(desk)


def test_live_call_has_a_visible_record_button(desk) -> None:
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1', answered_at=101.0)))
    desk.ui.navigate('history')
    desk.ui.click('record-c1')
    assert desk.engine.commands[-1][:2] == ('record', 'c1')


def test_live_call_shows_how_loud_each_side_is(desk) -> None:
    def ask() -> None:
        desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.ask_levels).result()

    open_dialog(desk)
    ask()
    assert ('levels', 'c1') not in desk.engine.commands  # not answered: nothing to measure
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1', answered_at=101.0)))
    ask()
    assert ('levels', 'c1') in desk.engine.commands
    desk.emit(LevelsSeen('c1', received=80, sent=25))
    html = html_of(desk, 'levels')
    assert '--level: 0.25' in html
    assert '--level: 0.8' in html
    assert desk.ui.find('call-volume')


def test_refresh_reloads_the_list_from_the_store(desk) -> None:
    desk.ui.navigate('history')
    desk.store.add_call(replace(RECORD, ref='x', account_label='x'), (), [])
    desk.ui.click('refresh-history')
    assert len(desk.state.history) == 1
