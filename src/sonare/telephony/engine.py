"""The SIP adapter: the only module that talks to simple-phone.

The engine runs in an asyncio loop on its own thread. Commands come in through methods that
return right away; everything that happens leaves as a domain event (`models.Event`) on the
`events` queue, which the application drains.
A failing command becomes `CommandFailed`, never an exception on the caller's thread.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import queue
import re
import threading
import time
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from simple_phone import AsyncPhone, Call, PhoneError, RegistrationFailed, WaitTimeout, __version__
from simple_phone import Event as SipEvent

from sonare.i18n import t
from sonare.settings.variables import expand
from sonare.telephony import convert, dialplan
from sonare.telephony.captures import Captures
from sonare.telephony.models import (
    DIRECT,
    DTMF_METHODS,
    Account,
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
    EngineConfig,
    EngineFailed,
    EngineStarted,
    Event,
    LevelsSeen,
    LogSeen,
    MessageReceived,
    MwiChanged,
    NatDetected,
    PresenceChanged,
    RegistrationChanged,
    RequestResult,
    RtpSeen,
    SipSeen,
    TextSeen,
    TransferProgress,
    TypingSeen,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Iterable, Mapping
    from concurrent.futures import Future

log = logging.getLogger(__name__)
STOP_TIMEOUT_S = 15
PASSWORD_REF = re.compile(r'\$\{[A-Za-z_][\w.-]*\}')
BUSY_HERE = 486
EARLY_MEDIA = 183
NATIVE_LOG = 2  # PJSIP's own log: errors and warnings only
MAX_RTT_LOG = 2000  # characters of received real-time text kept in the log line
_NATIVE_PREFIX = re.compile(r'^[\d:.]+\s+\S+\s+\.*')  # time, source file, depth dots
# only the address text shown on the account; the real bind is Settings > Network
ANY_INTERFACE = '0.0.0.0'  # noqa: S104  # nosec B104


_NEEDS_CALL = (
    Call.Ended, Call.MediaChanged, Call.Stats, Call.Text, Call.TransferStatus,
    Call.Dtmf, Call.DtmfEnded, Call.DtmfSent,
)  # fmt: skip


def real_password(stored: str | None, variables: Mapping[str, str]) -> str | None:
    """A stored password that is exactly one `${NAME}` becomes that variable's value; any other
    text is the password itself, even with `${` inside."""
    if stored is not None and PASSWORD_REF.fullmatch(stored):
        return expand(stored, variables)
    return stored


class SipEngine:
    def __init__(
        self, *, audio: bool = True, sip_port: int = 5070, user_agent: str = 'Sonare'
    ) -> None:
        self.events: queue.SimpleQueue[Event] = queue.SimpleQueue()
        self.audio = audio  # False: no sound card (tests and machines without audio)
        self.sip_port = sip_port
        self.user_agent = user_agent
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, name='sonare-sip', daemon=True
        )
        self._anchor: AsyncPhone | None = (
            None  # owner of the endpoint; also the account for direct calls
        )
        self.captures = Captures()
        self._phones: dict[str, AsyncPhone] = {}
        self._calls: dict[str, Call] = {}
        self._started: dict[str, float] = {}
        self._scripted: dict[str, str] = {}  # call -> id of the script that dialed it
        self._playing: asyncio.Task[None] | None = None  # the recording playing on the speaker
        self._held: set[str] = set()
        self._muted: set[str] = set()
        self._transferred: set[str] = set()  # calls that a transfer started
        self._recording: dict[str, str] = {}  # recording now
        self._recorded: dict[str, str] = {}  # the latest recording of each call
        self._sending: dict[str, str] = {}  # the WAV each call is hearing from us
        self._accounts: dict[str, Account] = {}  # open accounts, for the dialing rules
        self._paced: dict[str, float] = {}  # when each account may dial again (CPS)
        # what runs around a call, by (call, 'ring' | 'auto' | 'file')
        self._tasks: dict[tuple[str, str], asyncio.Task[Any] | None] = {}
        self.config = EngineConfig(sip_port=sip_port)
        self.variables: Mapping[str, str] = {}  # the ${name} values; replaced whole, never edited

    # ------------------------------------------------------------ commands (any thread)

    def start(
        self,
        accounts: Iterable[tuple[Account, str | None]] = (),
        config: EngineConfig | None = None,
    ) -> None:
        self.config = config or self.config
        self._thread.start()
        self._submit('start', self._boot, tuple(accounts))

    def reconfigure(
        self, config: EngineConfig, accounts: Iterable[tuple[Account, str | None]]
    ) -> None:
        """Stops the endpoint and starts it again with the new configuration; accounts reopen."""
        self._submit('reconnect', self._restart, config, tuple(accounts))

    def set_codecs(self, codecs: tuple[str, ...]) -> None:
        """New codec list: applies from the next call on, without dropping any."""
        self._submit('switch codecs', self._set_codecs, codecs)

    def set_variables(self, values: Mapping[str, str]) -> None:
        """Values of the `${variables}` used in numbers and headers of the next calls."""
        self.variables = dict(values)

    def route(self, account_id: str, target: str) -> str:
        """The destination as the account dials it (plan, rules, prefix, suffix) or ValueError."""
        account = self._accounts.get(account_id)
        if account is None:
            return target
        return dialplan.route(account, target, lambda text: expand(text, self.variables))

    def detect_nat(self) -> None:
        """NAT type from the first STUN server in the configuration: `NatDetected`."""
        self._submit('detect NAT', self._nat)

    def stop(self) -> None:
        """Ends calls, removes registrations and stops PJSIP. Blocks until done."""
        if not self._thread.is_alive():
            return
        future = asyncio.run_coroutine_threadsafe(self._shutdown(), self._loop)
        with contextlib.suppress(Exception):
            future.result(STOP_TIMEOUT_S)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(5)

    def open_account(self, account: Account, password: str | None) -> None:
        """Opens the account (or reopens it if it exists) and registers when it asks for it."""
        self._submit('open account', self._reopen, account, password)

    def close_account(self, account_id: str) -> None:
        self._submit('close account', self._close, account_id)

    def register(self, account_id: str) -> None:
        self._submit('register', self._register, account_id)

    def unregister(self, account_id: str) -> None:
        self._submit('unregister', self._unregister, account_id)

    def dial(self, account_id: str, target: str) -> None:
        self._submit('dial', self._dial, account_id, target)

    def answer(self, ref: str, delay: float = 0.0) -> None:
        """Answers; with `delay`, after that many seconds, unless the call ends first."""
        self._submit('answer', self._answer, ref, delay)

    def early_media(self, ref: str) -> None:
        """183 with SDP: the caller hears our audio before the call is answered."""
        self._submit('early media', self._on_call, ref, 'answer', EARLY_MEDIA)

    def reject(self, ref: str, code: int = BUSY_HERE) -> None:
        self._submit('reject', self._on_call, ref, 'reject', code)

    def ring(self, ref: str, path: str) -> None:
        """Plays the WAV in a loop on the speaker until the call is answered or ends."""
        self._submit('play ringtone', self._ring, ref, path)

    def hangup(self, ref: str) -> None:
        self._submit('hang up', self._on_call, ref, 'hangup')

    def hold(self, ref: str, on: bool) -> None:
        self._submit('hold', self._on_call, ref, 'hold' if on else 'unhold')

    def mute(self, ref: str, on: bool) -> None:
        self._submit('mute', self._mute, ref, on)

    def dtmf(self, ref: str, digits: str) -> None:
        self._submit('DTMF', self._dtmf, ref, digits)

    def transfer(self, ref: str, target: str) -> None:
        self._submit('transfer', self._transfer, ref, target)

    def attended_transfer(self, ref: str, other_ref: str) -> None:
        """Joins the other side of `ref` to the other side of `other_ref` (REFER with Replaces)."""
        self._submit('transfer', self._pair, ref, other_ref, 'attended_transfer')

    def conference(self, ref: str, other_ref: str, on: bool = True) -> None:
        self._submit('conference', self._pair, ref, other_ref, 'conference', on)

    def record(self, ref: str, path: str | None) -> None:
        """Records both sides to a stereo WAV; `None` stops."""
        self._submit('record', self._record, ref, path)

    def send_file(self, ref: str, path: str | None) -> None:
        """Plays a WAV to the other side, mixed with the microphone; `None` stops it."""
        self._submit('play into the call', self._send_file, ref, path)

    def send_text(self, ref: str, text: str) -> None:
        """Real-time text (RFC 4103): `TextSeen` when it leaves. The account must offer it."""
        self._submit('send text', self._send_text, ref, text)

    def levels(self, ref: str) -> None:
        """Asks how loud each side is now; the answer comes as `LevelsSeen`."""
        self._submit('levels', self._levels, ref)

    def gain(self, ref: str, microphone: float, speaker: float) -> None:
        self._submit('volume', self._on_call, ref, 'gain', microphone, speaker)

    def options(self, account_id: str, target: str, key: str) -> None:
        """OPTIONS outside a call; the response comes back as `RequestResult(key=...)`."""
        self._submit('OPTIONS', self._request, account_id, 'OPTIONS', target, '', key)

    def send_message(self, account_id: str, target: str, text: str, key: str) -> None:
        """SIP MESSAGE; the result comes back as `RequestResult(key=...)`."""
        self._submit('send message', self._request, account_id, 'MESSAGE', target, text, key)

    def typing(self, account_id: str, target: str, on: bool) -> None:
        """Tells `target` that a message is (or is no longer) being typed (RFC 3994)."""
        self._submit('typing notice', self._typing, account_id, target, on)

    def subscribe(self, account_id: str, uri: str, *, blf: bool = False) -> None:
        """Follows the presence of `uri` (or the line state, with `blf`): `PresenceChanged`."""
        self._submit('subscribe', self._subscribe, account_id, uri, blf)

    def unsubscribe(self, account_id: str, uri: str) -> None:
        self._submit('unsubscribe', self._unsubscribe, account_id, uri)

    def list_devices(self) -> None:
        """Asks for the audio devices: `DevicesListed`."""
        self._submit('list devices', self._devices)

    def set_devices(self, capture: int | None, playback: int | None) -> None:
        """Microphone and speaker for the next calls (`None`: the system default)."""
        self._submit('switch device', self._set_devices, capture, playback)

    def play(self, path: str) -> None:
        """Plays a WAV on the local speaker (recordings, audio test)."""
        self._submit('play audio', self._play, path)

    def stop_play(self) -> None:
        """Stops the audio `play` is playing."""
        self._submit('stop audio', self._stop_play)

    def mark_script(self, ref: str, script_id: str) -> None:
        """Notes that a script dialed the call: its record carries the id (History > Scripts)."""
        self._scripted[ref] = script_id

    def network_changed(self) -> None:
        self._submit('refresh network', self._network_changed)

    def run[T](self, work: Callable[[SipEngine], Coroutine[Any, Any, T]]) -> Future[T]:
        """Runs `work(engine)` in the engine loop and returns the future. For automations, which
        must wait on each step; inside it `phone()` and the simple-phone API are valid."""
        return asyncio.run_coroutine_threadsafe(work(self), self._loop)

    def phone(self, account_id: str) -> AsyncPhone:
        """The account's `AsyncPhone` (only in the engine loop, inside `run`)."""
        return self._phone(account_id)

    def _submit(
        self, action: str, fn: Callable[..., Coroutine[Any, Any, None]], *args: Any
    ) -> None:
        asyncio.run_coroutine_threadsafe(self._guard(action, fn(*args)), self._loop)

    async def _guard(self, action: str, coro: Coroutine[Any, Any, None]) -> None:
        try:
            await coro
        except (PhoneError, ValueError, LookupError) as exc:
            self.events.put(CommandFailed(action, str(exc)))
        except Exception as exc:
            log.exception('command %s failed', action)
            self.events.put(CommandFailed(action, f'{type(exc).__name__}: {exc}'))

    # ------------------------------------------------------------ lifecycle (engine loop)

    def _anchor_phone(self, port: int) -> AsyncPhone:
        c = self.config
        media = c.media if self.audio else 'silent'
        return AsyncPhone(
            server='127.0.0.1',
            user='sonare',
            register=False,
            account_id=DIRECT,
            local_port=port,
            rtp_port=c.rtp_port,
            amd=False,
            log_level=NATIVE_LOG,
            user_agent=c.user_agent or self.user_agent,
            media=media,
            speaker=media == 'mic',
            transport=c.transport,
            codec=','.join(c.codecs) or 'auto',
            stun_servers=c.stun,
            public_address=c.public_address,
            bind_address=c.bind_address,
            ec_tail=c.ec_tail,
            rx_drop_pct=c.rx_drop_pct,
            tx_drop_pct=c.tx_drop_pct,
            capture_rtp=c.capture_rtp,
        )

    async def _restart(
        self, config: EngineConfig, accounts: tuple[tuple[Account, str | None], ...]
    ) -> None:
        await self._shutdown()
        self.config = config
        if not config.capture_rtp:
            self.captures.clear()
        await self._boot(accounts)

    async def _boot(self, accounts: tuple[tuple[Account, str | None], ...]) -> None:
        phone = self._anchor_phone
        try:
            try:
                anchor = await phone(self.config.sip_port).__aenter__()
            except PhoneError:  # most often the SIP port is busy: any free port will do
                anchor = await phone(0).__aenter__()
            codecs = tuple(codec['id'] for codec in await anchor.codecs())
            transports = (await anchor.capabilities()).transports
        except (PhoneError, ValueError) as exc:
            self.events.put(EngineFailed(str(exc)))
            return
        self._anchor = anchor
        self._listen(anchor)
        self.events.put(EngineStarted(codecs, __version__, transports))
        for account, password in accounts:
            await self._open(account, password)

    async def _shutdown(self) -> None:
        anchor, self._anchor = self._anchor, None
        self._phones.clear()
        self._accounts.clear()
        self._calls.clear()
        self._scripted.clear()
        self._tasks.clear()
        for task in asyncio.all_tasks() - {asyncio.current_task()}:
            task.cancel()  # a REGISTER still waiting for a response does not hold up shutdown
        if anchor is not None:
            await anchor.close()

    def _listen(self, phone: AsyncPhone) -> None:
        phone.on(SipEvent)(self._on_event)

    async def _open(self, account: Account, password: str | None) -> None:
        if self._anchor is None:
            raise PhoneError('The SIP engine is not running')
        try:
            phone = await self._anchor.account(
                # `${NAME}` in the stored password: the secret variable (Settings > Variables)
                password=real_password(password, self.variables),
                account_id=account.id,
                server=account.server,
                user=account.user,
                port=account.port,
                domain=account.domain or None,
                proxy=account.proxy or None,
                auth_user=account.auth_user or None,
                display_name=account.display_name,
                register=account.register,
                srtp=account.srtp,
                ice=account.ice,
                prack=account.prack,
                session_timer=account.session_timer,
                keepalive=account.keepalive,
                register_expires=account.register_expires,
                mwi=account.mwi,
                accept_transfers=account.accept_transfers,
                follow_redirects=account.follow_redirects,
                amd=account.amd,
                text=account.rtt,
                **({'local_port': account.local_port} if account.local_port else {}),
                # the REGISTER is requested below: the account stays open even if it fails
                auto_register=False,
            )
        except (PhoneError, ValueError) as exc:
            self.events.put(AccountFailed(account.id, str(exc)))
            return
        self._phones[account.id] = phone
        self._accounts[account.id] = account
        self._listen(phone)
        self.events.put(LogSeen('info', 'account', f'{account.label}: account open'))
        s = phone.settings
        where = s.bind_address or ANY_INTERFACE
        self.events.put(AccountOpened(account.id, f'{where}:{s.local_port}'))
        if account.register:
            await self._register(account.id)

    async def _set_codecs(self, codecs: tuple[str, ...]) -> None:
        self.config = replace(self.config, codecs=codecs)
        phones = [self._anchor, *self._phones.values()] if self._anchor is not None else []
        for phone in phones:
            await phone.configure(codec=','.join(codecs) or 'auto')

    async def _reopen(self, account: Account, password: str | None) -> None:
        await self._close(account.id)
        if account.enabled:
            await self._open(account, password)

    async def _close(self, account_id: str) -> None:
        """Closes only this account: its calls end, other accounts' calls continue."""
        phone = self._phones.pop(account_id, None)
        self._accounts.pop(account_id, None)
        if phone is not None:
            await phone.close()  # simple-phone 0.1.29: account() waits for a close in progress

    async def _register(self, account_id: str) -> None:
        try:
            await self._phone(account_id).register()
        except RegistrationFailed as exc:
            self.events.put(AccountFailed(account_id, f'{exc.code} {exc.reason}'))
        except WaitTimeout:
            self.events.put(AccountFailed(account_id, t('No response from the server')))

    async def _unregister(self, account_id: str) -> None:
        await self._phone(account_id).unregister()

    def _phone(self, account_id: str) -> AsyncPhone:
        phone = self._anchor if account_id == DIRECT else self._phones.get(account_id)
        if phone is None:
            raise LookupError(t('Account unavailable'))
        return phone

    # ------------------------------------------------------------ calls (engine loop)

    async def _dial(self, account_id: str, target: str) -> None:
        phone = self._phone(account_id)
        account = self._accounts.get(account_id)
        headers: dict[str, str] = {}
        if account is not None:
            live = sum(1 for c in self._calls.values() if c.phone.account_id == account_id)
            if live >= account.max_calls:
                raise ValueError(
                    t('{label}: limit of {n} calls', label=account.label, n=account.max_calls)
                )
            target = self.route(account_id, target)
            for line in account.headers:
                name, _, value = line.partition(':')
                headers[name.strip()] = expand(value.strip(), self.variables)
            await self._pace(account)
        call = await phone.dial(target, headers=headers or None)
        self._changed(call)

    async def _pace(self, account: Account) -> None:
        """Calls per second: waits this account's turn."""
        if account.calls_per_second <= 0:
            return
        now = time.monotonic()
        turn = max(now, self._paced.get(account.id, now))
        self._paced[account.id] = turn + 1 / account.calls_per_second
        await asyncio.sleep(turn - now)

    async def _on_call(self, ref: str, method: str, *args: Any) -> None:
        await getattr(self._call(ref), method)(*args)

    async def _dtmf(self, ref: str, digits: str) -> None:
        call = self._call(ref)
        account = self._accounts.get(call.phone.account_id)  # a direct call has no account
        await call.dtmf(digits, method=account.dtmf if account else DTMF_METHODS[0])

    async def _answer(self, ref: str, delay: float) -> None:
        self._drop(ref, 'auto')  # answering by hand beats a timer still waiting
        if delay > 0:
            self._tasks[ref, 'auto'] = asyncio.current_task()
            try:
                await asyncio.sleep(delay)  # `_ended` cancels it if the call ends first
            finally:
                self._tasks.pop((ref, 'auto'), None)
        call = self._call(ref)
        self._drop(ref, 'ring')
        await call.answer()

    async def _ring(self, ref: str, path: str) -> None:
        if not self._audible or ref not in self._calls:
            return
        self._tasks[ref, 'ring'] = asyncio.current_task()
        try:
            await self._phone(DIRECT).play(path, loop=True)  # only stops when cancelled
        finally:
            self._tasks.pop((ref, 'ring'), None)

    @property
    def _audible(self) -> bool:
        """Is there a speaker: with `silent`, `echo` or no sound card (tests) nothing plays."""
        return self.audio and self.config.media == 'mic'

    def _drop(self, ref: str, *kinds: str) -> None:
        for kind in kinds:
            task = self._tasks.pop((ref, kind), None)
            if task is not None:
                task.cancel()

    async def _mute(self, ref: str, on: bool) -> None:
        call = self._call(ref)
        await call.mute(on)
        (self._muted.add if on else self._muted.discard)(ref)
        self._changed(call)

    async def _transfer(self, ref: str, target: str) -> None:
        call = self._call(ref)
        await call.transfer(call.phone.settings.uri(target))

    async def _pair(self, ref: str, other_ref: str, method: str, *args: Any) -> None:
        await getattr(self._call(ref), method)(self._call(other_ref), *args)

    async def _record(self, ref: str, path: str | None) -> None:
        call = self._call(ref)
        await call.record(path, mix='stereo')  # left: the other side; right: this one
        if path is not None:
            self._recording[ref] = self._recorded[ref] = path
        else:
            self._recording.pop(ref, None)
        self._changed(call)

    async def _send_file(self, ref: str, path: str | None) -> None:
        call = self._call(ref)
        self._drop(ref, 'file')
        self._sending.pop(ref, None)
        if path is not None:
            key, me = (ref, 'file'), asyncio.current_task()
            self._tasks[key], self._sending[ref] = me, path
            self._changed(call)
            try:
                await call.play(path)
            except asyncio.CancelledError:
                pass  # stopped, or another file took its place; simple-phone released the audio
            finally:
                if self._tasks.get(key) is me:
                    del self._tasks[key]
                    self._sending.pop(ref, None)
        self._changed(call)

    async def _send_text(self, ref: str, text: str) -> None:
        call = self._call(ref)
        await call.send_text(text)
        self.events.put(TextSeen(call.ref, text, sent=True))

    async def _typing(self, account_id: str, target: str, on: bool) -> None:
        phone = self._phone(account_id)
        with contextlib.suppress(PhoneError):  # a courtesy: the message itself reports failures
            await phone.typing(phone.settings.uri(target), on)

    async def _levels(self, ref: str) -> None:
        call = self._calls.get(ref)
        with contextlib.suppress(PhoneError):  # the call ended meanwhile: nothing to measure
            if call is not None:
                level = await call.levels()
                self.events.put(LevelsSeen(ref, level['rx'], level['tx']))

    async def _request(
        self, account_id: str, method: str, target: str, body: str, key: str
    ) -> None:
        phone = self._phone(account_id)
        uri = phone.settings.uri(target)
        started = time.monotonic()
        try:
            if method == 'OPTIONS':
                response = await phone.options(uri)
            else:
                response = await phone.message(uri, body)
        except WaitTimeout:
            self.events.put(RequestResult(key, method, uri, None, t('No response'), None))
            return
        elapsed = (time.monotonic() - started) * 1000
        self.events.put(RequestResult(key, method, uri, response.code, response.reason, elapsed))

    async def _subscribe(self, account_id: str, uri: str, blf: bool) -> None:
        phone = self._phone(account_id)
        await phone.subscribe(phone.settings.uri(uri), dialog=blf)

    async def _unsubscribe(self, account_id: str, uri: str) -> None:
        phone = self._phone(account_id)
        await phone.unsubscribe(phone.settings.uri(uri))

    async def _devices(self) -> None:
        found = await self._phone(DIRECT).devices()
        self.events.put(
            DevicesListed(
                tuple(AudioDevice(d['id'], d['name'], d['inputs'], d['outputs']) for d in found)
            )
        )

    async def _set_devices(self, capture: int | None, playback: int | None) -> None:
        for phone in (self._phone(DIRECT), *self._phones.values()):
            await phone.configure(capture_device=capture, playback_device=playback)

    async def _play(self, path: str) -> None:
        await self._stop_play()
        me = self._playing = asyncio.current_task()
        try:
            await self._phone(DIRECT).play(path)
        except asyncio.CancelledError:
            pass  # stopped by `stop_play`; simple-phone already released the audio
        finally:
            if self._playing is me:  # a new play may have already taken its place
                self._playing = None

    async def _stop_play(self) -> None:
        if self._playing is not None:
            self._playing.cancel()

    async def _network_changed(self) -> None:
        await self._phone(DIRECT).ip_changed()

    async def _nat(self) -> None:
        if not self.config.stun:
            self.events.put(NatDetected('', t('No STUN server saved')))
            return
        try:
            event = await self._phone(DIRECT).nat_type()
        except WaitTimeout:
            self.events.put(NatDetected('', t('The STUN server did not respond')))
            return
        self.events.put(NatDetected(event.type) if event.ok else NatDetected('', event.reason))

    def _call(self, ref: str) -> Call:
        call = self._calls.get(ref)
        if call is None:
            raise LookupError('The call has already ended')
        return call

    # ------------------------------------------------------------ simple-phone events → domain

    def _on_event(self, event: SipEvent) -> None:  # noqa: C901 - one case per event type
        call, put = event.call, self.events.put
        account_id = event.phone.account_id
        if call is None and isinstance(event, _NEEDS_CALL):
            return  # a leg simple-phone already dropped (in a transfer) has no owner
        match event:
            case AsyncPhone.Registration():
                put(RegistrationChanged(account_id, event.code, event.reason, event.active))
            case Call.Ended():
                self._ended(call, event)
            case Call.MediaChanged():
                (self._held.add if event.held else self._held.discard)(call.ref)
                self._changed(call)
            case AsyncPhone.Transferred():
                self._transferred.add(call.ref)
                self._changed(call)
            case AsyncPhone.Incoming() | Call.StateChanged():
                self._changed(call)
            case Call.Sip() | AsyncPhone.Sip():
                put(SipSeen(account_id, convert.sip(event.message)))
            case Call.Stats():
                put(RtpSeen(call.ref, convert.rtp(event.at, event.stats)))
            case Call.Dtmf() | Call.DtmfSent():
                put(DtmfSeen(call.ref, convert.digit(event)))
            case Call.DtmfEnded():
                put(DtmfEnded(call.ref, event.digit, event.duration_ms))
            case Call.Text():
                put(TextSeen(call.ref, event.text, sent=False))
            case Call.Amd():  # only on accounts with AMD on
                verdict = f'{event.amd.result} ({event.amd.reason})'
                put(LogSeen('info', 'call', f'AMD: {verdict} on {call.remote_uri}'))
            case Call.TransferStatus():
                put(
                    TransferProgress(call.ref, event.code, event.reason, event.final, event.success)
                )
            case AsyncPhone.Message():
                put(MessageReceived(account_id, event.from_uri, event.body, event.at))
            case AsyncPhone.Typing():
                put(TypingSeen(event.from_uri, event.typing))
            case AsyncPhone.Presence():
                put(PresenceChanged(account_id, event.uri, convert.presence(event), event.note))
            case AsyncPhone.DialogState():
                busy = event.state != 'terminated'
                put(PresenceChanged(account_id, event.uri, 'busy' if busy else 'available', ''))
            case AsyncPhone.Mwi():
                put(MwiChanged(account_id, event.waiting, event.body.strip()))
            case AsyncPhone.Warning():
                put(LogSeen('warning', 'engine', event.text))
            case AsyncPhone.Log():  # the only place a refused TLS certificate is named
                level = 'error' if event.level <= 1 else 'warning'
                put(LogSeen(level, 'pjsip', _NATIVE_PREFIX.sub('', event.text)))
            case _:
                pass

    def _changed(self, call: Call | None) -> None:
        # after the final report the call is over: a late event does not bring it back
        if call is None or call.report is not None or call.state == 'DISCONNECTED':
            return
        self._calls.setdefault(call.ref, call)
        self._started.setdefault(call.ref, time.time())
        self.events.put(CallChanged(self._info(call)))

    def _info(self, call: Call) -> CallInfo:
        transferred = call.ref in self._transferred
        first = 'INCOMING' if call.incoming and not transferred else 'CALLING'
        return CallInfo(
            ref=call.ref,
            account_id=call.phone.account_id,
            incoming=call.incoming,
            remote=call.remote_uri or call.destination or '',
            state=call.state or first,
            code=call.code or 0,
            reason=call.reason or '',
            started_at=self._started[call.ref],
            answered_at=call.answered_at,
            held=call.ref in self._held,
            muted=call.ref in self._muted,
            recording=self._recording.get(call.ref, ''),
            playing=self._sending.get(call.ref, ''),
            call_id=call.call_id or '',
            transferred=transferred,
        )

    def _ended(self, call: Call, event: Any) -> None:
        report = event.report
        if self.config.capture_rtp:
            self.captures.keep(call)
        started = self._started.pop(call.ref, event.at)
        self._calls.pop(call.ref, None)
        self._held.discard(call.ref)
        self._muted.discard(call.ref)
        self._transferred.discard(call.ref)
        self._drop(call.ref, 'ring', 'auto', 'file')
        self._sending.pop(call.ref, None)
        self._recording.pop(call.ref, None)
        recording = self._recorded.pop(call.ref, '')
        if call.text_received:  # RTT: one line when the call ends, not one per character
            text = call.text_received[:MAX_RTT_LOG]
            self.events.put(LogSeen('info', 'call', f'RTT from {call.remote_uri}: {text}'))
        self.events.put(
            CallEnded(
                CallRecord(
                    ref=call.ref,
                    account_id=call.phone.account_id,
                    incoming=call.incoming,
                    remote=call.remote_uri or call.destination or '',
                    started_at=started,
                    answered_at=call.answered_at,
                    ended_at=event.at,
                    duration=report.connected_seconds,
                    code=report.code,
                    reason=report.reason or '',
                    call_id=call.call_id or '',
                    codec=report.stats.codec if report.stats else None,
                    mos=report.mos,
                    answer_time=report.answer_time_seconds,
                    recording=recording,
                    script=self._scripted.pop(call.ref, ''),
                    pdd=report.pdd_seconds,
                    ended_by=report.ended_by or '',
                    end_reason=report.end_reason or '',
                )
            )
        )
