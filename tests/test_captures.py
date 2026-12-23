"""The packets of a call: kept only when asked, exported with the SIP, dropped with the call."""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from ardor.tree import UNSET

from sonare.diagnostics import capture
from sonare.diagnostics.state import DiagState
from sonare.settings.prefs import Prefs
from sonare.state import Sonare
from sonare.telephony import captures
from sonare.telephony.captures import Captures
from sonare.telephony.engine import SipEngine
from sonare.telephony.models import (
    Account,
    CallChanged,
    CallEnded,
    EngineConfig,
    EngineStarted,
    RtpSeen,
)
from test_diagnostics import RECORD
from test_engine import incoming_at_bob, wait_for

LABEL = 'Exportar como PCAP (com áudio)'


def ended_call(ref: str) -> Any:
    def save(path, rtp):
        path.write_bytes(b'capture of ' + ref.encode())
        return path

    return SimpleNamespace(ref=ref, rtp=['packet'], trace=SimpleNamespace(save=save))


@pytest.mark.sip
@pytest.mark.parametrize('keep', [True, False])
def test_capture_has_the_audio_and_the_sip_only_when_asked(keep) -> None:
    engine = SipEngine(audio=False, sip_port=15120)
    accounts = [
        (Account(id=n, label=n, server='127.0.0.1', user=n, register=False), None)
        for n in ('alice', 'bob')
    ]
    engine.start(accounts, EngineConfig(sip_port=15120, capture_rtp=keep))
    try:
        wait_for(engine, EngineStarted)
        ref = incoming_at_bob(engine)
        engine.answer(ref)
        wait_for(engine, CallChanged, lambda e: e.call.state == 'CONFIRMED')
        wait_for(engine, RtpSeen, lambda e: e.sample.rx_packets > 20)
        engine.hangup(ref)
        wait_for(engine, CallEnded, lambda e: e.record.ref == ref)

        data = engine.captures.pcapng(ref)

        assert (data is not None) is keep
        if data is not None:
            assert 'INVITE' in {m.method for m in capture.parse_pcap(data)}
            packets = engine.captures._calls[ref].rtp
            assert {p.direction for p in packets} == {'TX', 'RX'}
            assert len(data) > sum(len(p.data) for p in packets) > 20 * 160
    finally:
        engine.stop()


def test_only_the_last_calls_stay_in_memory() -> None:
    kept = Captures()
    for n in range(captures.MAX_CALLS + 1):
        kept.keep(ended_call(f'c{n}'))
    assert 'c0' not in kept
    assert 'c1' in kept
    assert kept.pcapng('c0') is None


def test_clearing_drops_all_but_the_calls_still_in_history() -> None:
    kept = Captures()
    kept.keep(ended_call('old'))
    kept.keep(ended_call('new'))
    kept.clear(keep={'new'})
    assert 'old' not in kept
    assert 'new' in kept
    kept.clear()
    assert 'new' not in kept


def open_ended(desk):
    desk.emit(CallEnded(RECORD))
    record = desk.state.history[0]
    desk.ui.navigate('history')
    desk.ui.click(f'record-{record.id}')
    return record.id


def run(desk, handler, *args) -> None:
    session = desk.ui.session
    session.submit(session.apply_handler, handler, UNSET, *args).result()


def test_export_with_audio_shows_only_for_a_captured_call(desk, tmp_path) -> None:
    call_id = open_ended(desk)
    assert LABEL not in json.dumps(desk.ui.tree.to_json(), ensure_ascii=False)

    desk.engine.captures.keep(ended_call(RECORD.ref))
    desk.ui.navigate('home')
    desk.ui.navigate('history')
    assert LABEL in json.dumps(desk.ui.tree.to_json(), ensure_ascii=False)
    run(desk, DiagState.write_capture, str(tmp_path / 'x.pcapng'))
    assert (tmp_path / 'x.pcapng').read_bytes() == b'capture of ' + RECORD.ref.encode()

    run(desk, Sonare.remove_call, call_id)
    assert RECORD.ref not in desk.engine.captures


def test_capture_is_off_by_default_and_reaches_the_engine() -> None:
    assert not Prefs().engine().capture_rtp
    assert Prefs(capture_rtp=True).engine().capture_rtp
