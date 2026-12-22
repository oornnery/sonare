"""Diagnostics, call controls, audio and account management, over the fake engine."""

import json
import struct
import time
from dataclasses import replace
from xml.etree import ElementTree

import pytest

from sonare.diagnostics import export, highlight, pcap, sipp, trace
from sonare.diagnostics.findings import findings
from sonare.telephony.models import (
    DIRECT,
    CallChanged,
    CallEnded,
    CallInfo,
    CallRecord,
    EngineStarted,
    OpenRequested,
    RegistrationChanged,
    RequestResult,
    RtpSample,
    RtpSeen,
    SipMsg,
    SipSeen,
)

RUNNING = EngineStarted(('PCMA/8000/1',), '0.1.25')
IMPORT_ACCOUNTS, EXPORT_ACCOUNTS = 'item:3', 'item:4'  # items of the Accounts "…" menu
DUPLICATE = 'item:5'  # item of an account's "…" menu
INVITE = (
    'INVITE sip:1002@pbx.test SIP/2.0\r\n'
    'Via: SIP/2.0/UDP 10.0.0.2:5070;branch=z9hG4bKabc\r\n'
    'Authorization: Digest username="1001", response="deadbeef"\r\n'
    'Contact: <sip:1001:hunter2@10.0.0.2>\r\n'
    'Content-Type: application/sdp\r\n\r\nv=0\r\nm=audio 4000 RTP/AVP 8\r\n'
)
CALL = CallInfo('c1', DIRECT, False, 'sip:1002@pbx.test', 'CONFIRMED', started_at=100.0)
RECORD = CallRecord('c1', DIRECT, False, 'sip:1002@pbx.test', 100.0, 101.0, 131.0, 30.0, 200, 'OK')


def msg(at: float, first_line: str, outgoing: bool, raw: str = '') -> SipMsg:
    method = None if first_line.startswith('SIP/2.0') else first_line.split(' ', 1)[0]
    code = int(first_line.split(' ')[1]) if method is None else None
    return SipMsg(
        at, outgoing, '10.0.0.9:5060', 'udp', first_line, method, code, '1 INVITE', 'dlg-1',
        raw or f'{first_line}\r\nVia: SIP/2.0/UDP x;branch=z9hG4bK{at}\r\n\r\n',
    )  # fmt: skip


def sample(at: float, **changes) -> RtpSample:
    base = RtpSample(at, 'PCMA', 100, 0, 0.0, 2.0, 100, None, None, None, None)
    return replace(base, **changes)


DIALOG = (
    msg(1.0, 'INVITE sip:1002@pbx.test SIP/2.0', True, INVITE),
    msg(1.5, 'INVITE sip:1002@pbx.test SIP/2.0', True, INVITE),
    msg(1.6, 'SIP/2.0 180 Ringing', False),
    msg(2.0, 'SIP/2.0 200 OK', False),
)


def menu(desk, key: str, text: str) -> None:
    """Picks item `text` of menu `key`."""
    items = desk.ui.find(key).props['items']
    index = next(i for i, item in enumerate(items) if item.get('text') == text)
    desk.ui.send(key, f'item:{index}')


def pick(desk, key: str, answer, item: str | None = None) -> None:
    """Clicks a button (or the `item` of a menu) that opens a file dialog and waits for the
    response to be applied."""
    desk.ui.transport.file_answers.append(answer)
    if item is None:
        desk.ui.click(key)
    else:
        desk.ui.send(key, item)
    time.sleep(0.05)  # Ardor delivers the dialog response on another thread
    desk.ui.settle()


def answered(desk, ref: str = 'c1') -> CallInfo:
    call = replace(CALL, ref=ref, remote=f'sip:{ref}@pbx.test')
    desk.emit(CallChanged(call), CallChanged(replace(call, answered_at=101.0)))
    return call


# ---------------------------------------------------------------- export


def test_sanitize_hides_auth_headers_and_passwords_in_uris() -> None:
    clean = export.sanitize(INVITE)
    assert 'deadbeef' not in clean
    assert 'hunter2' not in clean
    assert 'Authorization: [oculto]' in clean
    assert 'INVITE sip:1002@pbx.test' in clean


def classes(raw: str, tone: str = 'success') -> list[list[str]]:
    return [[c for c, _ in row] for row in highlight.lines(raw, tone)]


def test_highlight_colours_the_request_line_by_method_and_mutes_the_version() -> None:
    row = next(highlight.lines('INVITE sip:1002@pbx.test SIP/2.0', 'request'))
    assert row[0] == ('tone-request', 'INVITE')
    assert row[-1] == ('hl-muted', 'SIP/2.0')


def test_highlight_colours_the_status_code_by_class() -> None:
    row = next(highlight.lines('SIP/2.0 486 Busy Here', 'destructive'))
    assert ('tone-destructive hl-code', '486') in row
    assert row[-1] == ('', ' Busy Here')


def test_highlight_separates_header_names_blank_line_and_sdp() -> None:
    raw = 'SIP/2.0 200 OK\nCall-ID: abc\n\nv=0\nm=audio 4000 RTP/AVP 8'
    assert classes(raw) == [
        ['hl-muted', 'tone-success hl-code', ''],
        ['hl-name', ''],
        [''],
        ['hl-key', ''],
        ['hl-key', ''],
    ]


def test_highlighted_raw_keeps_credentials_hidden_and_escapes_the_text() -> None:
    raw = export.sanitize(INVITE) + '\n<script>'
    html = str(highlight.render(raw, 'request').props['html'])
    assert 'deadbeef' not in html
    assert 'hunter2' not in html
    assert '[oculto]' in html
    assert '<script>' not in html


def test_retransmission_is_the_same_message_sent_again() -> None:
    assert export.retransmissions(DIALOG) == {1}


def test_ladder_text_points_the_arrow_at_the_receiver() -> None:
    lines = export.ladder_text(DIALOG).splitlines()
    assert '▶' in lines[1]
    assert 'INVITE (SDP)' in lines[1]
    assert 'retransmission' in lines[2]
    assert '◀' in lines[3]
    assert '180 Ringing' in lines[3]


def test_pcap_has_one_packet_per_message_with_addresses_and_no_credentials() -> None:
    data = pcap.sip_pcap(DIALOG)

    magic, _major, _minor, _zone, _sig, _snap, link = struct.unpack_from('<IHHiIII', data)
    assert (magic, link) == (0xA1B2C3D4, 101)
    packets, at = [], 24
    while at < len(data):
        seconds, micros, size, _original = struct.unpack_from('<IIII', data, at)
        packets.append((seconds + micros / 1e6, data[at + 16 : at + 16 + size]))
        at += 16 + size
    assert [round(when, 1) for when, _ in packets] == [1.0, 1.5, 1.6, 2.0]

    def ends(packet: bytes) -> tuple[str, int, str, int]:
        source, target = packet[12:16], packet[16:20]
        ports = struct.unpack_from('!HH', packet, 20)
        return '.'.join(map(str, source)), ports[0], '.'.join(map(str, target)), ports[1]

    assert ends(packets[0][1]) == ('10.0.0.2', 5070, '10.0.0.9', 5060)  # sent
    assert ends(packets[2][1]) == ('10.0.0.9', 5060, '10.0.0.2', 5070)  # received
    assert packets[0][1][28:].startswith(b'INVITE sip:1002@pbx.test')
    assert b'deadbeef' not in data
    assert b'hunter2' not in data


SNGREP = """\
2026/12/22 10:00:00.100000 10.0.0.2:5070 -> 93.184.216.34:5060
INVITE sip:1002@pbx.test SIP/2.0
Via: SIP/2.0/UDP 10.0.0.2:5070;branch=z9hG4bK1
Call-ID: abc@10.0.0.2
CSeq: 1 INVITE
Content-Type: application/sdp

v=0
c=IN IP4 10.0.0.2
m=audio 4000 RTP/AVP 8

2026/12/22 10:00:00.350000 93.184.216.34:5060 -> 10.0.0.2:5070
SIP/2.0 486 Busy Here
Via: SIP/2.0/UDP 10.0.0.2:5070;branch=z9hG4bK1
Call-ID: abc@10.0.0.2
CSeq: 1 INVITE
"""
ASTERISK_LOG = """\
<--- SIP read from UDP:198.51.100.7:5060 --->
OPTIONS sip:pbx.test SIP/2.0
Via: SIP/2.0/UDP 198.51.100.7:5060;branch=z9hG4bK2
CSeq: 7 OPTIONS

<------------->
<--- Transmitting (no NAT) to 198.51.100.7:5060 --->
SIP/2.0 200 OK
Via: SIP/2.0/UDP 198.51.100.7:5060;branch=z9hG4bK2
CSeq: 7 OPTIONS
"""


def test_pasted_sngrep_trace_becomes_messages_with_sides_times_and_headers() -> None:
    invite, busy = trace.parse(SNGREP)

    assert (invite.method, invite.outgoing, invite.peer) == ('INVITE', True, '93.184.216.34:5060')
    assert (busy.code, busy.outgoing, busy.peer) == (486, False, '93.184.216.34:5060')
    assert (invite.call_id, invite.cseq, invite.has_sdp) == ('abc@10.0.0.2', '1 INVITE', True)
    assert round(busy.at - invite.at, 3) == 0.25
    assert 'm=audio 4000' in invite.raw


def test_asterisk_log_gives_the_direction_and_bare_messages_use_the_via() -> None:
    read, sent = trace.parse(ASTERISK_LOG)
    assert (read.outgoing, sent.outgoing, sent.peer) == (False, True, '198.51.100.7:5060')

    bare = '\n'.join(line for line in SNGREP.split('\n') if ' -> ' not in line)
    invite, busy = trace.parse(bare)
    assert (invite.outgoing, busy.outgoing) == (True, False)
    assert trace.parse('nothing that looks like SIP') == ()


def test_pcap_written_by_sonare_reads_back_and_other_files_are_refused() -> None:
    back = trace.parse_pcap(pcap.sip_pcap(DIALOG))

    assert [m.label for m in back] == [m.label for m in DIALOG]
    assert [m.outgoing for m in back] == [m.outgoing for m in DIALOG]
    assert back[0].peer == '10.0.0.9:5060'
    with pytest.raises(ValueError, match='pcap'):
        trace.parse_pcap(b'\n\r\r\n' + bytes(40))  # pcapng


def test_findings_name_retransmission_private_sdp_refusal_and_nothing_on_a_clean_call() -> None:
    found = [f.text for f in findings(trace.parse(SNGREP))]
    assert any('10.0.0.2' in text for text in found)  # private address to a public peer
    assert any('486' in text for text in found)

    assert any('1 ' in f.text for f in findings(DIALOG))  # the repeated INVITE
    clean = (DIALOG[0], DIALOG[2], DIALOG[3])
    assert findings(clean) == []
    assert any('INVITE' in f.text for f in findings(DIALOG[:1]))  # never answered


def test_sipp_scenario_sends_what_left_here_once_and_waits_for_the_answers() -> None:
    text = sipp.scenario(DIALOG)
    root = ElementTree.fromstring(text.split('\n', 2)[2])  # noqa: S314 - text made by this test

    assert [step.tag for step in root] == ['send', 'recv', 'recv']  # the repeated INVITE is out
    assert [step.get('response') for step in root][1:] == ['180', '200']
    assert root[1].get('optional') == 'true'
    sent = root[0].text or ''
    assert 'Call-ID' not in INVITE  # the sample has none, so only the Via and the length change
    assert 'branch=[branch]' in sent
    assert 'Content-Length: [len]' in sent
    assert 'deadbeef' not in text
    assert 'hunter2' not in text


def test_report_carries_no_credentials_and_says_it_is_not_a_pcap() -> None:
    text = json.dumps(export.report(RECORD, DIALOG, [sample(1.0)]))
    assert 'deadbeef' not in text
    assert 'hunter2' not in text
    assert 'PCAP' in text


# ---------------------------------------------------------------- screens


def test_sip_dialog_shows_up_as_a_ladder(desk) -> None:
    desk.emit(*(SipSeen(DIRECT, m) for m in DIALOG))
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')))
    desk.ui.navigate('history')
    html = ' '.join(str(n.props.get('html', '')) for n in map(desk.ui.find, ['sip-0', 'sip-2']))
    assert 'INVITE' in html
    assert '180 Ringing' in html
    assert 'retransmissão' in str(desk.ui.find('sip-1').props['html'])


def test_clicking_a_message_shows_it_without_credentials(desk) -> None:
    desk.emit(*(SipSeen(DIRECT, m) for m in DIALOG))
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')))
    desk.ui.navigate('history')
    desk.ui.send('sip-0', 'h1')
    shown = json.dumps(desk.ui.tree.to_json())
    assert desk.state.diag.message == 0
    assert 'audio 4000 RTP/AVP 8' in shown
    assert 'deadbeef' not in shown


def test_history_call_opens_with_its_stored_trace(desk) -> None:
    desk.emit(CallChanged(CALL), RtpSeen('c1', sample(1.0, mos=4.2)))
    desk.emit(*(SipSeen(DIRECT, replace(m, call_id='dlg-1')) for m in DIALOG))
    desk.emit(CallEnded(replace(RECORD, call_id='dlg-1')))
    desk.ui.navigate('history')
    desk.ui.click(f'record-{desk.state.history[0].id}')
    assert len(desk.state.diag.sip) == len(DIALOG)
    assert desk.state.diag.rtp[0].mos == 4.2


def test_rtp_panel_says_not_measured_instead_of_zero(desk) -> None:
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')), SipSeen(DIRECT, DIALOG[0]))
    desk.emit(RtpSeen('c1', sample(1.0)), RtpSeen('c1', sample(2.0, rx_packets=150)))
    desk.emit(CallChanged(replace(CALL, call_id='dlg-1')))
    desk.ui.navigate('history')
    desk.ui.change('trace-tab', 'rtp')
    texts = desk.ui.texts()
    assert 'Ainda não medido.' in texts
    assert 'Áudio chegando' in json.dumps(desk.ui.tree.to_json(), ensure_ascii=False)


def test_recording_goes_to_the_recordings_folder_and_stops(desk) -> None:
    call = answered(desk)
    desk.ui.navigate('history')
    desk.ui.click('record-c1')
    action, ref, path = desk.engine.commands[-1]
    assert (action, ref) == ('record', 'c1')
    assert path.startswith(str(desk.folder / 'recordings'))
    desk.emit(CallChanged(replace(call, answered_at=101.0, recording=path)))
    desk.ui.click('record-c1')
    assert desk.engine.commands[-1] == ('record', 'c1', None)


def test_auto_record_is_off_until_the_user_turns_it_on(desk) -> None:
    answered(desk)
    assert not any(c[0] == 'record' for c in desk.engine.commands)
    desk.ui.navigate('settings')
    desk.ui.click('section-recording')
    desk.ui.change('auto-record', True)
    answered(desk, 'c2')
    assert [c[1] for c in desk.engine.commands if c[0] == 'record'] == ['c2']


def test_blind_transfer_normalizes_the_target(desk) -> None:
    answered(desk)
    desk.ui.navigate('history')
    desk.ui.click('transfer-c1')
    desk.ui.answer('yes', '(11) 4002-8922')
    assert desk.engine.commands[-1] == ('transfer', 'c1', '1140028922')


def test_two_answered_calls_can_be_merged_and_split(desk) -> None:
    answered(desk, 'c1')
    answered(desk, 'c2')
    desk.ui.navigate('history')
    menu(desk, 'more-c1', 'Conferência')
    assert desk.engine.commands[-1] == ('conference', 'c1', 'c2', 'conference', True)
    assert desk.state.conference == ('c1', 'c2')
    menu(desk, 'more-c1', 'Separar a conferência')
    assert desk.engine.commands[-1] == ('conference', 'c1', 'c2', 'conference', False)
    assert desk.state.conference == ()


def test_attended_transfer_connects_the_two_calls(desk) -> None:
    answered(desk, 'c1')
    answered(desk, 'c2')
    desk.ui.navigate('history')
    menu(desk, 'more-c1', 'Transferência assistida')
    assert desk.engine.commands[-1] == ('transfer', 'c1', 'c2', 'attended_transfer')


def test_gain_reaches_the_answered_calls(desk) -> None:
    answered(desk)
    desk.ui.navigate('settings')
    desk.ui.click('section-audio')
    desk.ui.send('mic-gain', 'input', 150)
    assert desk.engine.commands[-1] == ('volume', 'c1', 'gain', 1.5, 1.0)
    assert desk.store.get('mic_gain') == '150'


# ---------------------------------------------------------------- accounts


def add_account(desk, **typed: str):
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in (
        {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': 'segredo'} | typed
    ).items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    return desk.state.accounts[-1].account


def test_dnd_account_rejects_and_auto_answer_account_answers(desk) -> None:
    account = add_account(desk)
    incoming = replace(CALL, account_id=account.id, incoming=True, state='INCOMING')
    desk.ui.click(f'edit-{account.id}')
    desk.ui.session.submit(desk.ui.session.apply_handler, set_flag('dnd')).result()
    desk.ui.click('f-save')
    desk.emit(CallChanged(incoming))
    assert desk.engine.commands[-1][:2] == ('reject', 'c1')
    desk.ui.click(f'edit-{account.id}')
    desk.ui.session.submit(
        desk.ui.session.apply_handler, set_flag('auto_answer', dnd=False)
    ).result()
    desk.ui.click('f-save')
    desk.emit(CallChanged(replace(incoming, ref='c2')))
    assert desk.engine.commands[-1][:2] == ('answer', 'c2')


def set_flag(name: str, **others: bool):
    def handler(state) -> None:
        setattr(state.form, name, True)
        for other, value in others.items():
            setattr(state.form, other, value)

    return handler


def test_options_test_reports_reachability_not_registration(desk) -> None:
    desk.emit(RUNNING)
    account = add_account(desk)
    desk.ui.click(f'test-{account.id}')
    action, account_id, _, target, _, key = desk.engine.commands[-1]
    assert (action, account_id, target) == ('OPTIONS', account.id, 'sip:pbx.test:5060')
    desk.emit(RequestResult(key, 'OPTIONS', target, 401, 'Unauthorized', 12.0))
    view = desk.state.accounts[0]
    assert view.options == 'OPTIONS: 401 Unauthorized em 12 ms'
    assert view.reachable is True
    assert view.status != 'registered'
    desk.emit(RequestResult(key, 'OPTIONS', target, None, '', None))
    assert desk.state.accounts[0].reachable is False


def test_exported_accounts_have_no_password_and_import_back_disabled(desk, tmp_path) -> None:
    account = add_account(desk)
    target = tmp_path / 'contas.json'
    pick(desk, 'accounts-menu', str(target), EXPORT_ACCOUNTS)
    assert 'segredo' not in target.read_text(encoding='utf-8')
    pick(desk, 'accounts-menu', (str(target),), IMPORT_ACCOUNTS)
    imported = desk.state.accounts[-1].account
    assert (imported.server, imported.user, imported.enabled) == ('pbx.test', '1001', False)
    assert imported.id != account.id
    # no password comes in: only the name of the variable that will hold it
    assert desk.services.vault.get(imported.id) == '${_1001_PBX_TEST_PASSWORD}'


def test_invalid_import_is_refused_and_bad_entries_are_skipped(desk, tmp_path) -> None:
    bad = tmp_path / 'ruim.json'
    bad.write_text('{"não": "lista"}', encoding='utf-8')
    desk.ui.navigate('accounts')
    pick(desk, 'accounts-menu', (str(bad),), IMPORT_ACCOUNTS)
    assert desk.state.accounts == ()
    assert 'Importação recusada' in desk.ui.toasts
    bad.write_text('[{"server": "", "user": "x"}, 7, {"server": "a.test", "user": "9"}]', 'utf-8')
    desk.ui.navigate('accounts')
    pick(desk, 'accounts-menu', (str(bad),), IMPORT_ACCOUNTS)
    assert [v.account.server for v in desk.state.accounts] == ['a.test']


def test_duplicate_is_a_disabled_copy_without_the_password(desk) -> None:
    account = add_account(desk)
    desk.emit(RegistrationChanged(account.id, 200, 'OK', True))
    desk.ui.send(f'menu-{account.id}', DUPLICATE)
    copy = desk.state.accounts[-1].account
    assert (copy.server, copy.enabled) == (account.server, False)
    assert desk.services.vault.get(copy.id) is None


def test_advanced_account_fields_are_saved(desk) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', '1001')
    desk.ui.type('f-keepalive', '30')
    desk.ui.type('f-headers', 'X-Cliente: ${cliente}')
    desk.ui.type('f-max-calls', '2')
    desk.ui.click('f-save')
    account = desk.store.accounts()[0]
    assert (account.keepalive, account.headers, account.max_calls) == (
        30,
        ('X-Cliente: ${cliente}',),
        2,
    )


def test_target_from_the_system_fills_the_dialer_and_does_not_dial(desk) -> None:
    desk.ui.navigate('settings')
    desk.emit(OpenRequested('tel:+55 (11) 4002-8922'))
    assert desk.state.desk.dialer
    assert desk.state.number.value == '+551140028922'
    assert not any(c[0] == 'dial' for c in desk.engine.commands)
