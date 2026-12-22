"""The PDD, who ended the call and the recording player in the History detail."""

import json
import struct
import wave
from dataclasses import replace
from pathlib import Path

import pytest

from sonare.app import media_folders
from sonare.diagnostics import timing
from sonare.telephony.models import DIRECT, CallEnded, SipSeen
from sonare.telephony.waveform import peaks
from test_diagnostics import RECORD, msg
from test_history import tree

INVITE = 'INVITE sip:1002@pbx.test SIP/2.0'
RINGING, OK, BUSY = 'SIP/2.0 180 Ringing', 'SIP/2.0 200 OK', 'SIP/2.0 486 Busy Here'


def trace(*rows: tuple[float, str, bool]):
    return tuple(msg(at, line, outgoing) for at, line, outgoing in rows)


ANSWERED_OUT = trace((1.0, INVITE, True), (1.2, 'SIP/2.0 100 Trying', False), (1.6, RINGING, False),
                     (2.0, OK, False), (9.0, 'BYE sip:1001@10.0.0.2 SIP/2.0', False))  # fmt: skip


def test_pdd_runs_from_the_invite_to_the_first_18x() -> None:
    assert timing.pdd(ANSWERED_OUT) == pytest.approx(0.6)


def test_pdd_counts_183_and_ignores_100() -> None:
    progress = trace((1.0, INVITE, True), (1.1, 'SIP/2.0 100 Trying', False),
                     (1.4, 'SIP/2.0 183 Session Progress', False))  # fmt: skip
    assert timing.pdd(progress) == pytest.approx(0.4)


def test_pdd_is_unknown_for_an_incoming_call_and_without_ringing() -> None:
    assert timing.pdd(trace((1.0, INVITE, False), (1.1, RINGING, True))) is None
    assert timing.pdd(trace((1.0, INVITE, True), (1.5, BUSY, False))) is None
    assert timing.pdd(()) is None


def test_remote_bye_on_an_answered_outgoing_call_ends_it_by_the_other_side() -> None:
    assert timing.ended_by(ANSWERED_OUT) == 'Outro lado (BYE)'


def test_local_bye_ends_it_by_you() -> None:
    mine = trace(
        (1.0, INVITE, True), (2.0, OK, False), (9.0, 'BYE sip:1002@pbx.test SIP/2.0', True)
    )
    assert timing.ended_by(mine) == 'Você (BYE)'


def test_incoming_call_hung_up_by_the_remote() -> None:
    incoming = trace((1.0, INVITE, False), (1.1, RINGING, True), (2.0, OK, True),
                     (7.0, 'BYE sip:1001@10.0.0.2 SIP/2.0', False))  # fmt: skip
    assert timing.ended_by(incoming) == 'Outro lado (BYE)'


def test_rejected_outgoing_call_names_the_remote_and_the_code() -> None:
    assert timing.ended_by(trace((1.0, INVITE, True), (1.5, BUSY, False))) == 'Outro lado (486)'


def test_rejected_incoming_call_names_you_and_the_code() -> None:
    assert timing.ended_by(trace((1.0, INVITE, False), (1.5, BUSY, True))) == 'Você (486)'


def test_cancel_wins_over_the_487_that_follows_it() -> None:
    cancelled = trace((1.0, INVITE, True), (1.5, RINGING, False),
                      (3.0, 'CANCEL sip:1002@pbx.test SIP/2.0', True),
                      (3.1, 'SIP/2.0 487 Request Terminated', False))  # fmt: skip
    assert timing.ended_by(cancelled) == 'Você (CANCEL)'
    remote = trace((1.0, INVITE, False), (2.0, 'CANCEL sip:1001@10.0.0.2 SIP/2.0', False))
    assert timing.ended_by(remote) == 'Outro lado (CANCEL)'


def test_ended_by_is_empty_when_the_trace_does_not_say() -> None:
    assert timing.ended_by(trace((1.0, INVITE, True), (2.0, OK, False))) == ''
    assert timing.ended_by(()) == ''


def open_ended(desk, rows, **changes) -> None:
    desk.emit(*(SipSeen(DIRECT, m) for m in rows))
    desk.emit(CallEnded(replace(RECORD, call_id='dlg-1', **changes)))
    desk.ui.navigate('history')
    desk.ui.click(f'record-{desk.state.history[0].id}')


def test_stat_strip_shows_pdd_and_who_ended_the_call(desk) -> None:
    open_ended(desk, ANSWERED_OUT)
    html = str(desk.ui.find('metrics').props['html'])
    assert '<small>PDD</small><b>0.60 s</b>' in html
    assert '<small>Encerrada por</small><b>Outro lado (BYE)</b>' in html


def test_stat_strip_shows_dashes_when_unknown(desk) -> None:
    open_ended(desk, trace((1.0, INVITE, False)))
    html = str(desk.ui.find('metrics').props['html'])
    assert '<small>PDD</small><b>—</b>' in html
    assert '<small>Encerrada por</small><b>—</b>' in html


# ---------------------------------------------------------------- player


def wav_in(folder: Path, name: str = 'a.wav', seconds: int = 4) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(struct.pack('<h', 1000) * 8000 * seconds)
    return str(path)


def open_recorded(desk, path: str) -> None:
    open_ended(desk, ANSWERED_OUT, recording=path)


def test_player_is_an_audio_element_loading_the_recording_through_media_url(desk) -> None:
    path = wav_in(desk.folder / 'recordings')
    open_recorded(desk, path)
    html = str(desk.ui.find('player').props['html'])
    assert '<audio ' in html
    assert f'src="{Path(path).as_uri()}"' in html  # FakeTransport returns the file's file://
    assert html.count('class="rec-wave"') == 1  # an older recording: one channel, one track
    assert 'data-side=' not in html


def test_a_stereo_recording_has_a_track_per_side_with_its_own_shape(desk) -> None:
    folder = desk.folder / 'recordings'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'both.wav'
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(8000)
        # the other side (left) speaks in the first second, this one (right) in the second
        out.writeframes(struct.pack('<hh', 16384, 0) * 8000 + struct.pack('<hh', 0, -8192) * 8000)
    other, you = peaks(path)
    assert (other[0], other[-1], you[0], you[-1]) == (0.5, 0.0, 0.0, 0.25)
    open_recorded(desk, str(path))
    html = str(desk.ui.find('player').props['html'])
    assert html.index('data-side="1"') < html.index('data-side="0"')
    assert 'Outro lado' in html


def test_a_file_that_is_not_a_16_bit_wav_draws_nothing(tmp_path) -> None:
    text = tmp_path / 'text.wav'
    text.write_text('no audio')
    assert peaks(text) == ()
    assert peaks(tmp_path / 'gone.wav') == ()


def test_player_refuses_a_recording_outside_the_recordings_folder(desk) -> None:
    outside = wav_in(desk.folder / 'other')
    open_recorded(desk, outside)
    assert '<audio' not in tree(desk)
    assert 'A gravação não está mais no disco' in desk.ui.texts()


def test_player_refuses_a_path_that_escapes_with_dots(desk) -> None:
    wav_in(desk.folder / 'other', 'x.wav')
    open_recorded(desk, str(desk.folder / 'recordings' / '..' / 'other' / 'x.wav'))
    assert '<audio' not in tree(desk)


def test_player_says_so_when_the_recording_is_gone(desk) -> None:
    open_recorded(desk, str(desk.folder / 'recordings' / 'missing.wav'))
    assert 'A gravação não está mais no disco' in desk.ui.texts()


def test_player_serves_only_the_media_folders_the_app_was_built_with(desk) -> None:
    folder = desk.folder / 'recordings'
    assert media_folders(desk.services) == [folder]
    custom = desk.folder / 'mine'
    custom.mkdir()
    desk.store.set('prefs', json.dumps({'record_folder': str(custom)}))
    assert media_folders(desk.services) == [folder, custom]
    desk.store.set('prefs', json.dumps({'record_folder': str(desk.folder / 'gone')}))
    assert media_folders(desk.services) == [folder]  # a nonexistent folder does not crash the app


def test_ended_by_and_pdd_come_from_the_record_when_the_engine_reports_them() -> None:
    from sonare.diagnostics import timing
    from sonare.telephony.models import CallRecord

    record = CallRecord(
        ref='c1', account_id='a1', incoming=False, remote='sip:9@h', started_at=1.0,
        answered_at=None, ended_at=2.0, duration=0.0, code=486, reason='Busy Here',
        pdd=0.25, ended_by='remote', end_reason='rejected',
    )  # fmt: skip

    assert timing.pdd((), record) == 0.25
    assert timing.ended_by((), record) == 'Outro lado (recusou)'


def test_incoming_call_reported_by_the_engine_has_no_pdd() -> None:
    from sonare.diagnostics import timing
    from sonare.telephony.models import CallRecord, SipMsg

    record = CallRecord(
        ref='c1', account_id='a1', incoming=True, remote='sip:9@h', started_at=1.0,
        answered_at=None, ended_at=2.0, duration=0.0, code=486, reason='Busy Here',
        ended_by='local', end_reason='rejected',
    )  # fmt: skip
    mixed = [
        SipMsg(
            at=1.0, outgoing=True, peer='h', transport='UDP', first_line='INVITE sip:9@h SIP/2.0',
            method='INVITE', code=None, call_id='x', cseq='1 INVITE', raw='',
        )
    ]  # fmt: skip

    assert timing.pdd(mixed, record) is None
