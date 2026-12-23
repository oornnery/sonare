"""The logs screen: filters, account per line, open line, probable cause, pause, copy, clearing."""

from typing import TYPE_CHECKING

from sonare.logs import causes
from sonare.telephony.models import (
    DIRECT,
    CallChanged,
    CallInfo,
    Digit,
    DtmfSeen,
    LogSeen,
    RegistrationChanged,
    RtpSample,
    RtpSeen,
    SipMsg,
    SipSeen,
)

if TYPE_CHECKING:
    from sonare.journal import LogLine

CALL_ID = 'kGzy-n1sB03Yh9'
RAW = (
    'SIP/2.0 486 Busy Here\r\nVia: SIP/2.0/UDP 10.0.0.1:5060;branch=z9hG4bK1\r\n'
    f'Call-ID: {CALL_ID}\r\nCSeq: 1 INVITE\r\n'
    'Proxy-Authorization: Digest username="1001", response="segredo"\r\n\r\n'
)


def add_account(desk):
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', '1001')
    desk.ui.click('f-save')
    return desk.state.accounts[-1].account


def busy(account_id: str, at: float = 10.0) -> SipSeen:
    message = SipMsg(
        at,
        False,
        '10.0.0.1:5060',
        'udp',
        'SIP/2.0 486 Busy Here',
        None,
        486,
        '1 INVITE',
        CALL_ID,
        RAW,
    )
    return SipSeen(account_id, message)


def call(account_id: str) -> CallChanged:
    info = CallInfo('r1', account_id, False, 'sip:1002@pbx.test', 'CALLING', call_id=CALL_ID)
    return CallChanged(info)


def rows(desk) -> list[LogLine]:
    """The list rows, as the screen has them (the list stores the `LogLine`s)."""
    return list(desk.ui.find('log-list').data)


def pick(desk, text: str) -> None:
    index = next(i for i, line in enumerate(rows(desk)) if text in line.text)
    desk.ui.send('log-list', 'pick', index)


# ---------------------------------------------------------------- probable cause


def test_probable_cause_explains_error_responses_and_known_failures() -> None:
    assert causes.probable('← 10.0.0.1 SIP/2.0 486 Busy Here') == 'O destino está ocupado.'
    assert 'credenciais' in causes.probable('x', 401)
    assert causes.probable('x', 499).startswith('O pedido foi recusado')
    assert causes.probable('← SIP/2.0 180 Ringing') == ''
    assert 'DNS' in causes.probable('getaddrinfo failed', level='error')
    assert causes.probable('getaddrinfo failed', level='info') == ''


# ---------------------------------------------------------------- screen


def test_sip_filter_and_account_filter_show_only_their_lines(desk) -> None:
    a = add_account(desk)
    desk.emit(
        call(a.id), busy(a.id), LogSeen('info', 'engine', 'engine pronta'), busy(DIRECT, 11.0)
    )
    desk.ui.navigate('logs')

    desk.ui.change('log-kind', 'sip')
    assert {line.source for line in rows(desk)} == {'sip'}
    assert len(rows(desk)) == 2

    desk.ui.change('log-account', a.id)
    (line,) = rows(desk)
    assert line.source == 'sip'
    assert a.label in desk.ui.texts()


def test_picked_sip_line_shows_the_whole_message_without_credentials_and_the_cause(desk) -> None:
    a = add_account(desk)
    desk.emit(call(a.id), busy(a.id))
    desk.ui.navigate('logs')
    pick(desk, '486')

    raw = desk.ui.find('log-raw').props['text']
    assert f'Call-ID: {CALL_ID}' in raw
    assert 'segredo' not in raw
    assert desk.ui.find('log-cause').props['text'] == 'O destino está ocupado.'

    desk.ui.click('log-call')
    assert desk.ui.page == 'history'
    assert desk.state.diag.selected == CALL_ID


def test_errors_filter_counts_engine_errors_and_refused_registrations(desk) -> None:
    a = add_account(desk)
    desk.emit(
        LogSeen('error', 'engine', 'Request timed out'),
        RegistrationChanged(a.id, 200, 'OK', True),
        RegistrationChanged(a.id, 403, 'Forbidden', False),
        LogSeen('warning', 'engine', 'aviso'),
    )
    desk.ui.navigate('logs')

    options = desk.ui.find('log-kind').props['options']
    assert any(o.get('label') == 'Erros (2)' for o in options)
    desk.ui.change('log-kind', 'error')
    assert [line.text for line in rows(desk)] == ['Request timed out', f'{a.label}: 403 Forbidden']
    pick(desk, 'timed out')
    assert 'Sem resposta do servidor' in desk.ui.find('log-cause').props['text']
    pick(desk, '403')
    assert desk.ui.find('log-cause').props['text'].startswith('O servidor recusou o pedido')


def test_search_finds_text_inside_the_whole_sip_message(desk) -> None:
    desk.emit(busy(DIRECT), LogSeen('info', 'engine', 'outra coisa'))
    desk.ui.navigate('logs')
    desk.ui.type('log-search', CALL_ID.lower())

    (line,) = rows(desk)
    assert '486' in line.text


def test_pause_holds_new_lines_until_follow(desk) -> None:
    desk.emit(LogSeen('info', 'engine', 'primeira'))
    desk.ui.navigate('logs')
    desk.ui.click('log-follow')
    desk.emit(LogSeen('info', 'engine', 'segunda'))

    assert [line.text for line in rows(desk)] == ['primeira']
    assert desk.ui.find('log-count').props['text'] == '1 novas em pausa'

    desk.ui.click('log-follow')
    assert [line.text for line in rows(desk)] == ['primeira', 'segunda']


def test_scrolling_up_pauses_the_list_and_coming_back_to_the_end_follows(desk) -> None:
    desk.emit(LogSeen('info', 'engine', 'primeira'))
    desk.ui.navigate('logs')

    desk.ui.send('log-scroll', 'scroll', {'top': 40, 'at_top': False, 'at_bottom': False})
    desk.emit(LogSeen('info', 'engine', 'segunda'))
    assert [line.text for line in rows(desk)] == ['primeira']
    assert desk.ui.find('log-follow').props['text'] == 'Seguir'

    desk.ui.send('log-scroll', 'scroll', {'top': 90, 'at_top': False, 'at_bottom': True})
    assert [line.text for line in rows(desk)] == ['primeira', 'segunda']
    assert desk.ui.find('log-follow').props['text'] == 'Pausar'


def test_copy_takes_the_filtered_lines_without_credentials(desk) -> None:
    desk.emit(LogSeen('info', 'engine', 'para sip:1001:segredo@pbx.test'))
    desk.ui.navigate('logs')
    desk.ui.click('log-copy')

    (text,) = [p[1] for p in desk.ui.patches if p[0] == 'copy']
    assert 'sip:1001:<removed>@pbx.test' in text
    assert 'segredo' not in text


def test_logs_css_is_exposed_for_the_app_to_register() -> None:
    from sonare.logs.views import LOGS_CSS

    assert '.log-list' in LOGS_CSS


def test_clear_empties_the_list(desk) -> None:
    desk.emit(LogSeen('info', 'engine', 'uma linha'))
    desk.ui.navigate('logs')
    desk.ui.click('log-clear')

    assert desk.ui.find('Nenhuma linha ainda')


def test_rtp_lines_say_when_audio_starts_and_when_nothing_arrives(desk) -> None:
    a = add_account(desk)

    def sample(at: float, packets: int) -> RtpSeen:
        return RtpSeen(
            'r1', RtpSample(at, 'PCMU', packets, 0, 0.0, None, int(at), None, None, None, None)
        )

    desk.emit(call(a.id), sample(1, 50), *(sample(t, 50) for t in range(2, 7)))
    desk.ui.navigate('logs')
    desk.ui.change('log-kind', 'rtp')

    texts = [line.text for line in rows(desk)]
    assert texts == [
        'RTP PCMU with sip:1002@pbx.test',
        'RTP: nothing received in 4 s with sip:1002@pbx.test',
    ]
    pick(desk, 'nothing received')
    assert 'só para um lado' in desk.ui.find('log-cause').props['text']
    assert desk.ui.find('log-call')


def test_dtmf_line_belongs_to_its_call(desk) -> None:
    a = add_account(desk)
    desk.emit(call(a.id), DtmfSeen('r1', Digit(1.0, '5', False)))
    desk.ui.navigate('logs')
    desk.ui.change('log-kind', 'dtmf')
    pick(desk, 'Received 5')

    assert a.label in desk.ui.find('log-meta').props['text']
    assert desk.ui.find('log-call')


def test_sent_digit_is_not_written_in_the_log(desk) -> None:
    a = add_account(desk)
    desk.emit(call(a.id), DtmfSeen('r1', Digit(1.0, '7', True, 'info', 160)))
    desk.ui.navigate('logs')
    desk.ui.change('log-kind', 'dtmf')
    assert [line.text for line in rows(desk)] == ['Sent a digit (info)']


def test_refused_tls_certificate_is_named_even_with_a_sip_code_in_the_line() -> None:
    line = 'SIP registration failed, status=503 (SSL certificate verification error)'

    assert 'TLS' in causes.probable(line, level='warning')
