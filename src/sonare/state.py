"""The app state and the handlers: UI commands and events from the engine."""

from __future__ import annotations

import queue
import time
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from typing import Any, override

from ardor import (
    Field,
    State,
    confirm,
    current_page,
    every,
    focus_window,
    keep_open,
    prompt,
    quit_app,
    toast,
    window,
)

from sonare import actions
from sonare.accounts.bulk import BulkForm
from sonare.accounts.form import AccountForm, RuleForm
from sonare.accounts.handlers import (
    ACCOUNT_KEY,
    MONITOR_KEY,
    PING_KEY,
    AccountsMixin,
    AccountView,
    initial_status,
)
from sonare.automation.running import running as script_running
from sonare.automation.state import AutomationState
from sonare.contacts.state import ContactsState, MessagesState
from sonare.desk.commands import CommandsMixin
from sonare.desk.live import LiveMixin
from sonare.desk.state import DeskState
from sonare.desktop import DesktopAction, show_notice
from sonare.diagnostics.state import DiagState
from sonare.fmt import party
from sonare.i18n import t
from sonare.logs.state import LogsState
from sonare.runtime import rt
from sonare.settings import prefs as prefs_mod
from sonare.settings.state import SettingsState
from sonare.settings.transfer import ConfigMixin
from sonare.storage import DIRECT_TEXT
from sonare.telephony import dialplan
from sonare.telephony.audio import ring_file, write_tone
from sonare.telephony.models import (
    DIRECT,
    TRANSPORTS,
    AccountFailed,
    AccountOpened,
    AudioDevice,
    CallChanged,
    CallEnded,
    CallInfo,
    CallRecord,
    CommandFailed,
    DevicesListed,
    DtmfEnded,
    DtmfSeen,
    EngineFailed,
    EngineStarted,
    Event,
    LevelsSeen,
    LogSeen,
    OpenRequested,
    RegistrationChanged,
    RequestResult,
    RtpSeen,
    SipSeen,
    TextSeen,
    TransferProgress,
)
from sonare.tools.state import ToolsState

PUMP_SECONDS = 0.1
LEVEL_SECONDS = 0.25  # how often the open call's level bars move
DIRECT_LABEL = t(DIRECT_TEXT)
DTMF_KEYS = frozenset('0123456789*#')
UNAVAILABLE = 480  # "Temporarily Unavailable": the refusal for whoever does not want to answer now
SYSTEM_DEVICE = -1  # the system's default audio device
MONITOR_SECONDS = 1.0  # keep alive checks every second who passed the interval
RING_TOAST_GAP_S = 2.0  # one incoming call notice at a time, even in a flood of INVITEs
__all__ = ('AccountForm', 'AccountView', 'RuleForm', 'Sonare')  # the frame imports from here


class Sonare(AccountsMixin, CommandsMixin, LiveMixin, ConfigMixin, State):
    engine: str = 'starting'  # starting, running, failed
    engine_detail: str = ''
    codecs: tuple[str, ...] = ()
    transports: tuple[str, ...] = TRANSPORTS  # the ones the engine build has
    devices: tuple[AudioDevice, ...] = ()
    accounts: tuple[AccountView, ...] = ()
    calls: tuple[CallInfo, ...] = ()
    history: tuple[CallRecord, ...] = ()
    number: Field = Field()
    search: Field = Field()
    outgoing: str = DIRECT  # the account that originates calls
    look_open: bool = False  # the header appearance panel
    engineering: bool = True  # engineering mode is gone: the technical data always shows
    collapsed: bool = False
    palette: bool = False
    now: float = 0.0  # clock for durations; only ticks while there is a call
    mic_gain: int = 100  # % applied to answered calls
    speaker_gain: int = 100
    levels: LevelsSeen | None = None  # the latest measure of the open call
    capture: int = SYSTEM_DEVICE
    playback: int = SYSTEM_DEVICE
    auto_record: bool = False  # starts off: recording is the user's choice
    conference: tuple[str, ...] = ()  # calls with the audio mixed
    tick: int = 0  # changes when the journal (signaling, RTP, logs) has something new to draw
    ring_toast_at: float = 0.0
    passwords: tuple[
        str, ...
    ] = ()  # accounts with a password in the session or the vault (the list "No password")
    form: AccountForm = AccountForm()
    account_search: Field = Field()
    account_tab: str = 'all'  # all, ready, failed, off
    account_kind: str = 'all'  # all, register, ip, local, nopass, dnd
    bulk: BulkForm = BulkForm()  # accounts picked in the list for bulk edit
    prefs: SettingsState = SettingsState()
    contacts: ContactsState = ContactsState()
    messages: MessagesState = MessagesState()
    automation: AutomationState = AutomationState()
    tools: ToolsState = ToolsState()
    diag: DiagState = DiagState()
    desk: DeskState = DeskState()
    logs: LogsState = LogsState()

    # ------------------------------------------------------------ lifecycle

    def boot(self) -> None:
        store = rt().store
        accounts = store.accounts()
        self.accounts = tuple(AccountView(a, initial_status(a)) for a in accounts)
        vault = rt().vault
        self.passwords = tuple(a.id for a in accounts if a.register and vault.get(a.id) is not None)
        self.history = store.calls()
        self.auto_record = store.get('auto_record') == '1'
        self.mic_gain = int(store.get('mic_gain', '100'))
        self.speaker_gain = int(store.get('speaker_gain', '100'))
        self.capture = int(store.get('capture', str(SYSTEM_DEVICE)))
        self.playback = int(store.get('playback', str(SYSTEM_DEVICE)))
        saved = store.get('outgoing', DIRECT)
        self.outgoing = saved if any(a.id == saved and a.enabled for a in accounts) else DIRECT
        every(PUMP_SECONDS, Sonare.pump)
        every(MONITOR_SECONDS, Sonare.monitor_tick)
        every(LEVEL_SECONDS, Sonare.ask_levels)
        every(MONITOR_SECONDS, MessagesState.typing_tick)
        for part in self._parts():
            part.boot()
        opened = [(a, vault.get(a.id)) for a in accounts if a.enabled]
        rt().engine.start(opened, self.prefs.saved.engine())

    def _parts(self) -> tuple[Any, ...]:
        """The sub-states that load data at startup and follow the engine events."""
        return (
            self.prefs, self.contacts, self.messages, self.automation, self.tools, self.desk,
            self.logs,
        )  # fmt: skip

    def shutdown(self) -> None:
        """On closing the window: with 'close to tray', it only hides it and Sonare carries on.

        In `quit_app()` `keep_open()` does not apply: the window closes and `main` stops the engine.
        Nothing here blocks: stopping PJSIP takes seconds and would freeze the closing window.
        """
        if self.desk.hides_on_close():
            keep_open()
            # later, from the queue: on Windows the window waits for this handler, and hiding it
            # from here would wait for the window
            events: Any = rt().engine.events
            events.put(DesktopAction('hide'))

    def quit(self) -> None:
        """Quit from the menu: with a call in progress it asks first, because quitting hangs up."""
        if not self.calls:
            quit_app()
            return
        confirm(
            t('{n} calls in progress will be hung up.', n=len(self.calls)),
            Sonare.leave,
            title=t('Quit Sonare?'),
            yes=t('Quit'),
            no=t('Cancel'),
            destructive=True,
        )

    def leave(self) -> None:
        quit_app()

    def pump(self) -> None:
        """Drains the engine queue. On the timer, several updates become a single render."""
        events = rt().engine.events
        while True:
            try:
                event = events.get_nowait()
            except queue.Empty:
                break
            self.apply(event)
            for part in self._parts():
                part.on_event(event)
        if self.calls:
            self.now = float(int(time.time()))

    def apply(self, event: Event) -> None:  # noqa: C901 - one case per event type
        journal = rt().journal
        match event:
            case EngineStarted():
                self._started(event)
            case EngineFailed():
                self.engine, self.engine_detail = 'failed', event.error
                journal.log('error', 'engine', event.error)
            case RegistrationChanged():
                self._registration(event)
            case AccountFailed():
                self._status(event.account_id, 'failed', event.error)
                journal.log(
                    'error', 'register', f'{self.label_of(event.account_id)}: {event.error}'
                )
            case CallChanged():
                self._call_changed(event.call)
            case CallEnded():
                self._quiet(event.record.ref)
                self._call_ended(event.record)
            case CommandFailed():
                toast(
                    t('The SIP engine refused the command'),
                    # the log and the error stay in English
                    description=f'{event.action}: {event.error}',
                    tone='destructive',
                )
                journal.log('error', 'command', f'{event.action}: {event.error}')
            case SipSeen():
                message = event.message
                journal.add_sip(message)
                arrow = '→' if message.outgoing else '←'
                journal.log('info', 'sip', f'{arrow} {message.peer} {message.first_line}')
            case RtpSeen():
                journal.add_rtp(event.ref, event.sample)
            case LevelsSeen():
                self.levels = event
                return  # a field of its own: the journal has nothing new
            case LogSeen():
                journal.log(event.level, event.source, event.text)
            case DtmfSeen():
                journal.add_dtmf(event.ref, event.digit)
                # a sent digit may be part of a PIN: the log does not say which
                x = event.digit
                text = f'Sent a digit ({x.method})' if x.sent else f'Received {x.digit}'
                journal.log('info', 'dtmf', text)
            case DtmfEnded():
                journal.end_dtmf(event.ref, event.digit, event.duration_ms)
            case TextSeen():
                journal.add_text(event.ref, event.text, sent=event.sent)
            case TransferProgress():
                self._transfer(event)
            case DevicesListed():
                self.devices = event.devices
            case RequestResult() if event.key.startswith((ACCOUNT_KEY, MONITOR_KEY, PING_KEY)):
                self._options_result(event)
            case AccountOpened() if any(v.account.id == event.account_id for v in self.accounts):
                self._put(replace(self._view(event.account_id), local=event.address))
            case OpenRequested():
                self._open(event.target)
            case DesktopAction():
                self._desktop(event)
            case _:
                return  # events from other parts (messages, presence...): nothing to draw here
        self.tick += 1

    def _started(self, event: EngineStarted) -> None:
        self.engine, self.codecs = 'running', event.codecs
        self.transports = event.transports
        self.engine_detail = f'simple-phone {event.version}'
        self.accounts = tuple(  # after reconnecting, everything registers again
            replace(v, status=initial_status(v.account), detail='', local='') for v in self.accounts
        )
        rt().journal.log('info', 'engine', f'SIP engine running ({self.engine_detail})')
        rt().engine.list_devices()
        if (self.capture, self.playback) != (SYSTEM_DEVICE, SYSTEM_DEVICE):
            self._apply_devices()

    def _registration(self, event: RegistrationChanged) -> None:
        detail = f'{event.code} {event.reason}'
        rt().journal.log('info', 'register', f'{self.label_of(event.account_id)}: {detail}')
        if event.active:
            self._status(event.account_id, 'registered', detail)
        elif event.code >= 300:
            self._status(event.account_id, 'failed', detail)
        else:
            self._status(event.account_id, 'off', t('Not registered'))

    def _call_changed(self, call: CallInfo) -> None:
        known = any(c.ref == call.ref for c in self.calls)
        if known:
            before = next(c for c in self.calls if c.ref == call.ref)
            self.calls = tuple(call if c.ref == call.ref else c for c in self.calls)
            if before.answered_at is None and call.answered_at is not None:
                self._quiet(call.ref)
                self._answered(call)
            return
        self.calls = (*self.calls, call)
        where = self.label_of(call.account_id)
        rt().journal.log(
            'info',
            'call',
            f'{"From" if call.incoming else "To"} {call.remote} ({where})',
        )
        if not call.incoming or call.transferred:
            self._show_live(call)
            return
        self._incoming(call)

    def _incoming(self, call: CallInfo) -> None:
        """New call: rejects, auto-answers (at once or after the delay) or rings."""
        account = next((v.account for v in self.accounts if v.account.id == call.account_id), None)
        busy = sum(1 for c in self.calls if c.account_id == call.account_id) - 1
        engine = rt().engine
        if account is not None and (
            account.dnd or busy >= account.max_calls or (account.busy_if_in_call and busy)
        ):
            engine.reject(call.ref)
            return
        delay = account.auto_answer_delay if account is not None and account.auto_answer else None
        if delay is not None:
            engine.answer(call.ref, delay)
        if delay == 0:
            return
        if self.prefs.saved.early_media:
            engine.early_media(call.ref)
        self._ring(call, account.ringtone if account is not None else '')
        if (notifier := rt().notifier) is not None:
            notifier.incoming(call.ref, call.remote, self.label_of(call.account_id))
        if time.time() - self.ring_toast_at >= RING_TOAST_GAP_S:
            self.ring_toast_at = time.time()
            toast(t('Incoming call'), description=call.remote, tone='info')

    def _ring(self, call: CallInfo, ringtone: str) -> None:
        """The account ring, looping until the call is answered, rejected or ends."""
        try:
            path = ring_file(ringtone, rt().recordings.parent)
        except OSError as exc:
            rt().journal.log('warning', 'ringtone', str(exc))
            return
        if path is not None:
            rt().engine.ring(call.ref, str(path))

    def _show_live(self, call: CallInfo) -> None:
        """A call the user started or answered opens the History, with the card and the ladder.

        A running script does not steal the screen: its calls also arrive through here.
        """
        if not script_running():
            self.diag.open_live(call.call_id)
            if not self.desk.docked:
                self.desk.close_dialer()  # floating, the phone would cover the ladder

    def _answered(self, call: CallInfo) -> None:
        if call.incoming:
            self._show_live(call)
        if (self.mic_gain, self.speaker_gain) != (100, 100):
            rt().engine.gain(call.ref, self.mic_gain / 100, self.speaker_gain / 100)
        scope = self.prefs.saved.record_scope
        if self.auto_record and scope in ('all', 'in' if call.incoming else 'out'):
            self._start_recording(call)

    def _call_ended(self, record: CallRecord) -> None:
        self.calls = tuple(c for c in self.calls if c.ref != record.ref)
        left = tuple(ref for ref in self.conference if ref != record.ref)
        self.conference = left if len(left) > 1 else ()
        services = rt()
        journal = services.journal
        outcome = f'{record.code} {record.reason}' if record.code is not None else 'sem resposta'
        journal.log('info', 'call', f'Ended {record.remote}: {outcome}')
        services.store.add_call(
            replace(record, account_label=self.label_of(record.account_id)),
            journal.sip.get(record.call_id, ()),
            journal.take_rtp(record.ref),
        )
        for path in services.store.trim_calls():  # the history has a cap: the oldest drops out
            _remove_recording(path)
        self.history = services.store.calls()

    def _transfer(self, event: TransferProgress) -> None:
        rt().journal.log('info', 'call', f'Transfer: {event.code} {event.reason}')
        if not event.final:
            return
        if event.success:
            toast(t('Transfer completed'), tone='success')
            rt().engine.hangup(event.ref)
        else:
            toast(
                t('Transfer failed'),
                description=f'{event.code} {event.reason}',
                tone='destructive',
            )

    @override
    def label_of(self, account_id: str) -> str:
        if account_id == DIRECT:
            return DIRECT_LABEL
        return next((v.account.label for v in self.accounts if v.account.id == account_id), '')

    # ------------------------------------------------------------ dialer and calls

    def press(self, key: str) -> None:
        """A keyboard key: goes into the number and, in an answered call, goes out as DTMF."""
        self.number = Field(self.number.value + key)
        active = next((c for c in self.calls if c.state == 'CONFIRMED' and not c.held), None)
        if active is not None and key in DTMF_KEYS:
            rt().engine.dtmf(active.ref, key)

    def backspace(self) -> None:
        self.number = Field(self.number.value[:-1])

    def dial(self) -> None:
        if not self.calls:  # in a call, the button is Hang up and Enter does not dial another
            self._dial(self.number.value)

    def redial(self, target: str = '') -> None:
        target = target or next((r.remote for r in self.history if not r.incoming), '')
        if not target:
            toast(t('No call to repeat'))
            return
        self._dial(target)

    @override
    def _dial(self, text: str) -> None:
        if self.engine != 'running':
            toast(
                t('The SIP engine is not running'), description=self.engine_detail, tone='warning'
            )
            return
        try:
            actions.dial(text, self.outgoing)
        except ValueError as exc:
            toast(str(exc), tone='warning')
            return
        self.number = Field()

    def set_outgoing_dnd(self, on: bool) -> None:
        self._set_outgoing(dnd=on)

    def toggle_dnd_all(self) -> None:
        """The header bell: with any account in DND, turns all off; otherwise turns on the active
        ones."""
        on = not any(v.account.dnd for v in self.accounts)
        for view in self.accounts:
            if view.account.dnd != on and (view.account.enabled or not on):
                self._store(replace(view.account, dnd=on))
        if (tray := rt().tray) is not None:
            tray.refresh()
        if on:
            toast(t('Do not disturb on all accounts'))
        else:
            toast(t('All accounts receive calls again'))

    def set_outgoing_auto(self, on: bool) -> None:
        self._set_outgoing(auto_answer=on)

    def _set_outgoing(self, **change: bool) -> None:
        """The per-account modes apply to the outgoing account; on a direct call there is no
        account."""
        view = next((v for v in self.accounts if v.account.id == self.outgoing), None)
        if view is not None:
            self._store(replace(view.account, **change))

    @override
    def choose_outgoing(self, account_id: str) -> None:
        self.outgoing = account_id
        rt().store.set('outgoing', account_id)

    def _quiet(self, ref: str) -> None:
        if (notifier := rt().notifier) is not None:
            notifier.clear(ref)

    def _desktop(self, action: DesktopAction) -> None:
        """What the tray or the notification asked for."""
        match action.name:
            case 'show':
                self._raise()
            case 'hide':
                window('hide')
            case 'answer':
                self._answer_and_show(action.ref)
            case 'hangup':
                self.hangup_live()
            case 'reject':
                self.reject(action.ref)
            case 'dnd':
                self.toggle_dnd_all()
            case 'notice':
                show_notice(action.title, action.text)
            case 'quit':
                if self.calls:  # the confirmation needs the window
                    self._raise()
                self.quit()

    def _answer_and_show(self, ref: str) -> None:
        if ref:
            self.answer(ref)
        else:  # a global shortcut has no call: it answers the one ringing
            self.answer_ringing()
        self._raise()

    def _raise(self) -> None:
        """Brings the window to the front, even when hidden in the tray."""
        window('show')
        focus_window()

    @override
    def answer(self, ref: str) -> None:
        rt().engine.answer(ref)

    def reject(self, ref: str) -> None:
        rt().engine.reject(ref)

    def reject_unavailable(self, ref: str) -> None:
        rt().engine.reject(ref, UNAVAILABLE)

    def hangup(self, ref: str) -> None:
        rt().engine.hangup(ref)

    def hangup_live(self) -> None:
        """The dialer and Ctrl+E Hang up: the active call."""
        if (call := self.active_call()) is not None:
            rt().engine.hangup(call.ref)

    @override
    def toggle_hold(self, ref: str) -> None:
        call = next((c for c in self.calls if c.ref == ref), None)
        if call is not None:
            rt().engine.hold(ref, not call.held)

    @override
    def toggle_mute(self, ref: str) -> None:
        call = next((c for c in self.calls if c.ref == ref), None)
        if call is not None:
            rt().engine.mute(ref, not call.muted)

    def _open(self, target: str) -> None:
        """A destination coming from outside only fills the dialer: the user decides whether to
        call."""
        self.desk.dialer = True  # the floating phone, on top of any page
        if not target:
            return
        try:
            self.number = Field(dialplan.normalize(target))
        except ValueError as exc:
            toast(t('Invalid destination received'), description=str(exc), tone='warning')
            return
        toast(t('Destination ready to call'), description=self.number.value)

    def _find(self, ref: str) -> CallInfo | None:
        return next((c for c in self.calls if c.ref == ref), None)

    def _answered_calls(self) -> list[CallInfo]:
        return [c for c in self.calls if c.answered_at is not None]

    def toggle_record(self, ref: str) -> None:
        call = self._find(ref)
        if call is None:
            return
        if call.recording:
            rt().engine.record(ref, None)
            toast(t('Recording saved'), description=Path(call.recording).name, tone='success')
        else:
            self._start_recording(call)

    def _start_recording(self, call: CallInfo) -> None:
        folder = rt().recordings
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            toast(t('Could not record'), description=str(exc), tone='destructive')
            return
        name = prefs_mod.record_name(
            self.prefs.saved.record_name,
            number=party(call.remote),
            account=self.label_of(call.account_id),
            direction='in' if call.incoming else 'out',
            callid=call.call_id[:12],
        )
        rt().engine.record(call.ref, str(folder / f'{name}.wav'))

    @override
    def ask_transfer(self, ref: str) -> None:
        prompt(
            t('Number or URI the call goes to. You leave the call when the destination accepts.'),
            Sonare.transfer,
            value=ref,
            title=t('Transfer the call'),
            ok=t('Transfer'),
            cancel=t('Cancel'),
            placeholder='1003',
        )

    def transfer(self, ref: str, text: str) -> None:
        try:
            target = dialplan.normalize(text)
        except ValueError as exc:
            toast(str(exc), tone='warning')
            return
        rt().engine.transfer(ref, target)

    def attended_transfer(self, ref: str) -> None:
        """Joins whoever is on this call to whoever is on the other answered call, and leaves
        both."""
        others = [c for c in self._answered_calls() if c.ref != ref]
        if len(others) != 1:
            toast(
                t('Attended transfer needs exactly two answered calls'),
                tone='warning',
            )
            return
        rt().engine.attended_transfer(ref, others[0].ref)

    def merge_calls(self) -> None:
        """Conference: mixes the audio of all answered calls."""
        answered = self._answered_calls()
        if len(answered) < 2:
            return
        for call in answered:
            if call.held:
                rt().engine.hold(call.ref, False)
        for a, b in combinations(answered, 2):
            rt().engine.conference(a.ref, b.ref, True)
        self.conference = tuple(c.ref for c in answered)

    def split_calls(self) -> None:
        for a, b in combinations(self.conference, 2):
            rt().engine.conference(a, b, False)
        self.conference = ()

    # ------------------------------------------------------------ audio

    def ask_levels(self) -> None:
        """Only for the call open in the History: nobody sees the bars of the others."""
        if not self.calls or current_page() != 'history':
            return
        calls, chosen = self._answered_calls(), self.diag.selected
        call = next((c for c in calls if not chosen or c.call_id == chosen), None)
        if call is not None:
            rt().engine.levels(call.ref)

    def set_mic_gain(self, percent: float) -> None:
        self.mic_gain = int(percent)
        self._apply_gain()

    def set_speaker_gain(self, percent: float) -> None:
        self.speaker_gain = int(percent)
        self._apply_gain()

    def _apply_gain(self) -> None:
        services = rt()
        services.store.set('mic_gain', str(self.mic_gain))
        services.store.set('speaker_gain', str(self.speaker_gain))
        for call in self._answered_calls():
            services.engine.gain(call.ref, self.mic_gain / 100, self.speaker_gain / 100)

    def choose_capture(self, device: str) -> None:
        self.capture = int(device)
        self._apply_devices()

    def choose_playback(self, device: str) -> None:
        self.playback = int(device)
        self._apply_devices()

    def _apply_devices(self) -> None:
        services = rt()
        services.store.set('capture', str(self.capture))
        services.store.set('playback', str(self.playback))
        services.engine.set_devices(
            None if self.capture == SYSTEM_DEVICE else self.capture,
            None if self.playback == SYSTEM_DEVICE else self.playback,
        )

    def refresh_devices(self) -> None:
        rt().engine.list_devices()

    def test_speaker(self) -> None:
        try:
            tone = write_tone(rt().recordings.parent / 'tom-de-teste.wav')
        except OSError as exc:
            toast(t('Could not generate the tone'), description=str(exc), tone='destructive')
            return
        rt().engine.play(str(tone))

    def set_auto_record(self, on: bool) -> None:
        self.auto_record = on
        rt().store.set('auto_record', '1' if on else '0')

    def network_changed(self) -> None:
        rt().engine.network_changed()
        toast(t('Told the engine: the accounts will register again'))

    # ------------------------------------------------------------ history and preferences

    def delete_call(self, call_id: int) -> None:
        confirm(
            t('The call leaves the history; its recording, if any, is deleted from disk.'),
            Sonare.remove_call,
            value=call_id,
            title=t('Delete the call?'),
            yes=t('Delete'),
            no=t('Cancel'),
            destructive=True,
        )

    def remove_call(self, call_id: int) -> None:
        store = rt().store
        _remove_recording(store.recording(call_id))
        for record in self.history:
            if record.id == call_id:
                rt().engine.captures.drop(record.ref)
        store.delete_call(call_id)
        self.history = tuple(r for r in self.history if r.id != call_id)

    def ask_clear_history(self) -> None:
        confirm(
            t(
                '{n} calls and their recordings will be deleted from this computer.',
                n=len(self.history),
            ),
            Sonare.clear_history,
            title=t('Clear the history?'),
            yes=t('Clear'),
            no=t('Cancel'),
            destructive=True,
        )

    def clear_history(self) -> None:
        store = rt().store
        for path in store.recordings():
            _remove_recording(path)
        store.clear_calls()
        rt().engine.captures.clear()
        self.history = ()

    def choose_theme(self, mode: str) -> None:
        look = self.prefs.look
        self.prefs.restyle(replace(look, mode=mode))

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed


def _remove_recording(path: str) -> None:
    """Deletes the WAV, only if it is inside the recordings folder."""
    if not path:
        return
    target, folder = Path(path).resolve(), rt().recordings.resolve()
    if target.suffix.lower() != '.wav' or not target.is_relative_to(folder):
        return
    try:
        target.unlink(missing_ok=True)
    except OSError as exc:
        rt().journal.log('warning', 'recording', f'{target.name}: {exc}')
