"""What the diagnostics screen shows: the open dialog, the chosen message, the filters."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import Field, State, copy, navigate, save_file, toast
from simple_phone import redact

from sonare.diagnostics import export, mask, package, pcap, sipp
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import prefs

if TYPE_CHECKING:
    from sonare.journal import LogLine
    from sonare.telephony.models import CallRecord, Event, RtpSample, SipMsg

RECORD = 'record'  # `selected` when the screen shows a call from history
CLOSED = 'closed'  # `selected` after the x: nothing open, not even the call in progress
LOG_TAIL = 500  # log lines drawn; the exported file has all of them


class DiagState(State):
    selected: str = ''  # the Call-ID of an in-memory dialog, or RECORD
    record: CallRecord | None = None
    sip: tuple[SipMsg, ...] = ()  # the trace of the open history call
    rtp: tuple[RtpSample, ...] = ()
    other: str = ''  # the history id of the call compared with the open one
    other_record: CallRecord | None = None
    other_sip: tuple[SipMsg, ...] = ()
    summary: str = ''  # the call's summary, kept while the package waits for a file name
    message: int = -1  # the message chosen on the ladder
    tab: str = 'ladder'
    note: Field = Field()  # notes and tags of the open history call
    note_tags: Field = Field()
    detail: str = 'table'  # the chosen message: 'table' or 'raw'
    search: Field = Field()
    log_search: Field = Field()
    log_level: str = 'all'
    log_source: str = 'all'
    log_paused: bool = False
    log_frozen: tuple[LogLine, ...] = ()  # what was on screen when paused

    def boot(self) -> None:
        """Nothing to load: diagnostics starts empty."""

    def on_event(self, event: Event) -> None:
        """Events already went to the journal through the root state."""

    # ------------------------------------------------------------ what to show

    def choose(self, selected: str) -> None:
        self.selected, self.message = selected, -1
        self.note, self.note_tags = Field(), Field()
        self.other, self.other_record, self.other_sip = '', None, ()

    def compare_with(self, call_id: str) -> None:
        store = rt().store
        record = next((r for r in store.calls(limit=100_000) if str(r.id) == call_id), None)
        self.other, self.other_record = (call_id, record) if record else ('', None)
        self.other_sip = store.trace(record.id)[0] if record else ()

    def open_live(self, call_id: str) -> None:
        self.choose(call_id)
        navigate('history')

    def open_record(self, call_id: int) -> None:
        store = rt().store
        record = next((r for r in store.calls(limit=100_000) if r.id == call_id), None)
        if record is None:
            toast(t('This call is no longer in the history'), tone='warning')
            return
        self.record = record
        self.sip, self.rtp = store.trace(call_id)
        # shortcut: the dialog end (486, ACK) arrives after the call is saved and is only in the
        # journal of this session; save late ones to the database when history needs them
        live = tuple(rt().journal.sip.get(record.call_id, ()))
        if len(live) > len(self.sip):
            self.sip = live
        self.choose(RECORD)
        self.note, self.note_tags = Field(record.notes), Field(record.tags)
        navigate('history')

    def close(self) -> None:
        self.choose(CLOSED)

    def select_message(self, index: int) -> None:
        self.message = index

    def copy_text(self, text: str) -> None:
        copy(text)
        toast(t('Copied'))

    def messages(self) -> tuple[SipMsg, ...]:
        """Messages of the open dialog (outside a handler: read only)."""
        if self.selected == RECORD:
            return self.sip
        return tuple(rt().journal.sip.get(self.selected, ()))

    def copy_message(self) -> None:
        messages = self.messages()
        if 0 <= self.message < len(messages):
            copy(redact(messages[self.message].raw))
            toast(t('Message copied, without credentials'))

    # ------------------------------------------------------------ export

    def export_ladder(self) -> None:
        save_file(DiagState.write_ladder, name='escada-sip.txt', types=(t('Text (*.txt)'),))

    def write_ladder(self, path: str) -> None:
        self._write(path, export.ladder_text(self.messages()))

    def export_sip(self) -> None:
        save_file(DiagState.write_sip, name='mensagens-sip.txt', types=(t('Text (*.txt)'),))

    def write_sip(self, path: str) -> None:
        self._write(path, export.sip_text(self.messages()))

    def export_pcap(self) -> None:
        save_file(DiagState.write_pcap, name='sip.pcap', types=('PCAP (*.pcap)',))

    def write_pcap(self, path: str | tuple[str, ...]) -> None:
        self._write(path, pcap.sip_pcap(self.messages()))

    def export_capture(self) -> None:
        save_file(DiagState.write_capture, name='call.pcapng', types=('PCAPNG (*.pcapng)',))

    def write_capture(self, path: str | tuple[str, ...]) -> None:
        data = rt().engine.captures.pcapng(self.record.ref) if self.record else None
        if data is None:  # newer calls took its place while the dialog was open
            toast(t('The packets of this call are no longer in memory'), tone='warning')
            return
        self._write(path, data)

    def export_package(self, summary: str) -> None:
        self.summary = summary
        save_file(DiagState.write_package, name='sonare-call.zip', types=('ZIP (*.zip)',))

    def write_package(self, path: str | tuple[str, ...]) -> None:
        if self.record is not None:
            sip, logs = self.sip, rt().journal.logs
            digits = rt().journal.dtmf.get(self.record.ref, ())
            if prefs.load(rt().store).hide_digits:
                sip, digits, logs = mask.messages(sip), mask.digits(digits), mask.logs(logs)
            data = package.build(self.record, sip, self.rtp, self.summary, logs, digits)
            self._write(path, data)

    def export_sipp(self) -> None:
        save_file(DiagState.write_sipp, name='sipp-scenario.xml', types=('XML (*.xml)',))

    def write_sipp(self, path: str) -> None:
        self._write(path, sipp.scenario(self.messages()))

    def export_report(self) -> None:
        save_file(DiagState.write_report, name='relatorio-chamada.json', types=('JSON (*.json)',))

    def write_report(self, path: str) -> None:
        record = self.record if self.selected == RECORD else None
        samples = self.rtp if self.selected == RECORD else ()
        digits = rt().journal.dtmf.get(record.ref, ()) if record else ()
        sip = self.messages()
        if prefs.load(rt().store).hide_digits:
            sip, digits = mask.messages(sip), mask.digits(digits)
        data = export.report(record, sip, samples, digits)
        self._write(path, json.dumps(data, ensure_ascii=False, indent=2))

    def export_logs(self) -> None:
        save_file(DiagState.write_logs, name='sonare-logs.txt', types=(t('Text (*.txt)'),))

    def write_logs(self, path: str) -> None:
        self._write(path, export.logs_text(rt().journal.logs))

    def _write(self, path: str | tuple[str, ...], content: str | bytes) -> None:
        target = Path(path[0] if isinstance(path, tuple) else path)
        try:
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding='utf-8')
        except OSError as exc:
            toast(t('Could not save'), description=str(exc), tone='destructive')
            return
        toast(t('Saved to {name}', name=target.name), tone='success')

    # ------------------------------------------------------------ logs

    def pause_logs(self, paused: bool) -> None:
        self.log_paused = paused
        self.log_frozen = tuple(rt().journal.logs) if paused else ()

    def clear_logs(self) -> None:
        rt().journal.logs.clear()
        self.log_frozen = ()
