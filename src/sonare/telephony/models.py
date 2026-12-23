"""Telephony domain types: account, call and the events the engine hands to the application.

Nothing here knows the UI or the SIP library.
"""

from __future__ import annotations

from dataclasses import dataclass

DIRECT = 'direct'  # the registrationless account that makes direct calls by IP or URI
TRANSPORTS = ('udp', 'tcp', 'tls')
KINDS = ('register', 'ip', 'local')  # Register, By IP (trunk), Local (no server)
RULE_ACTIONS = (
    'strip_prefix', 'add_prefix', 'strip_suffix', 'add_suffix', 'replace', 'digits_only', 'regex',
    'dialplan', 'stop',
)  # fmt: skip
LOCAL_SERVER = '127.0.0.1'
MAX_CALLS = 128  # simple-phone's ceiling per process
DTMF_METHODS = ('rfc4733', 'info', 'inband')  # those of simple-phone's `Call.dtmf`
RING_SILENT = 'none'  # `Account.ringtone`: empty is the app ring and any other value is a WAV path
MAX_ANSWER_DELAY_S = 30


@dataclass(frozen=True)
class DialRule:
    """A dialing rule: rewrites the number before dialing (see `dialplan.apply_rules`)."""

    action: str = 'strip_prefix'
    value: str = ''
    replacement: str = ''
    starts_with: tuple[str, ...] = ()  # empty: applies to every number
    enabled: bool = True

    def __post_init__(self) -> None:
        from sonare.i18n import t  # late: i18n reads storage, which reads this module

        if self.action not in RULE_ACTIONS:
            raise ValueError(t('Unknown rule action: {action}', action=self.action))


@dataclass(frozen=True)
class Account:
    id: str
    label: str
    server: str
    user: str
    auth_user: str = ''
    domain: str = ''
    proxy: str = ''
    display_name: str = ''
    transport: str = (
        'udp'  # shortcut: simple-phone uses the engine's; the field stays for compatibility
    )
    port: int = 5060
    register: bool = True  # False: SIP trunk, no REGISTER
    enabled: bool = True
    remember_password: bool = True  # False: the password lasts only this session
    # advanced: same names and values as simple-phone, which validates them when opening the account
    codec: str = 'auto'  # shortcut: same as transport; codec order lives in Settings
    srtp: str = 'disabled'
    ice: bool = False
    stun: str = ''  # shortcut: same; STUN and public address live in Settings > Network
    public_address: str = ''
    prack: str = 'off'
    session_timer: str = 'off'
    keepalive: int = 15
    register_expires: int = 300
    mwi: bool = False
    auto_answer: bool = False  # answers this account's calls by itself
    auto_answer_delay: int = 0  # s of ringing before answering by itself; 0: immediately
    dtmf: str = 'rfc4733'  # how digits leave on the call: DTMF_METHODS
    ringtone: str = ''  # ring for received calls: empty, the app's; RING_SILENT; or a WAV path
    dnd: bool = False  # rejects this account's calls with 486
    kind: str = ''  # register, ip or local; empty: deduced from `register`
    description: str = ''  # free text, shown in the account list
    accept_transfers: bool = True  # accepts a received REFER
    follow_redirects: bool = False  # follows 3xx by itself
    amd: bool = False  # tells who answered a made call: human, machine, voicemail...
    rtt: bool = False  # offers real-time text (RFC 4103) on the calls
    busy_if_in_call: bool = False  # 486 when the account already has a call
    monitor: bool = False  # periodic OPTIONS to the server (latency, up or not)
    max_calls: int = 4  # simultaneous calls on this account
    calls_per_second: float = 0.0  # pace of made calls; 0: no limit
    headers: tuple[str, ...] = ()  # "Name: value" on every INVITE; accept ${variable}
    prefix: str = ''
    suffix: str = ''
    dialplan: str = ''  # MicroSIP style: <0:+55>xx.|<:+5511>xxxxxxxx
    dial_rules: tuple[DialRule, ...] = ()
    local_port: int = 0  # SIP port of this account; 0: the next free one

    def __post_init__(self) -> None:
        from sonare.i18n import t  # late: i18n reads storage, which reads this module

        kind = self.kind or ('register' if self.register else 'ip')
        if kind not in KINDS:
            raise ValueError(t('Invalid account type: {kind}', kind=kind))
        object.__setattr__(self, 'kind', kind)
        object.__setattr__(self, 'register', kind == 'register')
        if kind == 'local' and not self.server.strip():
            object.__setattr__(self, 'server', LOCAL_SERVER)
        if kind == 'local' and not self.user.strip():
            object.__setattr__(self, 'user', self.id)
        self._check()

    def _check(self) -> None:
        from sonare.i18n import t  # late: i18n reads storage, which reads this module

        if not self.server.strip() or not self.user.strip():
            raise ValueError(t('Server and user are required'))
        if self.transport not in TRANSPORTS:
            raise ValueError(t('Invalid transport: {transport}', transport=self.transport))
        if not 1 <= self.port <= 65535:
            raise ValueError(t('The port must be between 1 and 65535'))
        if not 0 <= self.local_port <= 65535:
            raise ValueError(t('The local SIP port must be between 0 and 65535'))
        if not 1 <= self.max_calls <= MAX_CALLS:
            raise ValueError(t('Simultaneous calls: from 1 to {n}', n=MAX_CALLS))
        if self.calls_per_second < 0:
            raise ValueError(t('Calls per second cannot be negative'))
        self._check_incoming()
        for line in self.headers:
            name, colon, _ = line.partition(':')
            if not colon or not name.strip() or any(c in line for c in '\r\n'):
                raise ValueError(t("Header without ':' : {line}", line=line))

    def _check_incoming(self) -> None:
        from sonare.i18n import t  # late: i18n reads storage, which reads this module

        if self.dtmf not in DTMF_METHODS:
            raise ValueError(t('Invalid DTMF: {method}', method=self.dtmf))
        if not 0 <= self.auto_answer_delay <= MAX_ANSWER_DELAY_S:
            raise ValueError(t('Answer after: 0 to {n} s', n=MAX_ANSWER_DELAY_S))


@dataclass(frozen=True)
class EngineConfig:
    """Applies to the whole endpoint (all accounts): simple-phone only accepts it on the first."""

    sip_port: int = 5070
    rtp_port: int = 40000
    transport: str = 'udp'
    codecs: tuple[str, ...] = ()  # in priority order; empty: simple-phone's own (auto)
    stun: tuple[str, ...] = ()
    public_address: str = ''
    bind_address: str = ''  # empty: all interfaces
    user_agent: str = ''  # empty: Sonare
    ec_tail: int = 200  # echo canceller, ms; 0 turns it off
    media: str = 'mic'  # mic, silent ou echo
    rx_drop_pct: int = 0  # % of the received RTP thrown away, to simulate a bad network
    tx_drop_pct: int = 0  # the same for the RTP sent
    capture_rtp: bool = False  # keep the packets of each call: `captures.py`


@dataclass(frozen=True)
class CallInfo:
    """A live call, as the engine sees it now."""

    ref: str
    account_id: str
    incoming: bool
    remote: str
    state: str  # CALLING, INCOMING, EARLY, CONNECTING, CONFIRMED
    code: int = 0
    reason: str = ''
    started_at: float = 0.0
    answered_at: float | None = None
    held: bool = False
    muted: bool = False
    recording: str = ''  # the WAV being recorded (both sides); empty: no recording
    playing: str = ''  # the WAV the other side is hearing from us; empty: none
    call_id: str = ''  # the SIP Call-ID: the key of the signaling trace
    transferred: bool = False  # a transfer started it: the engine answers it, nobody has to

    @property
    def ringing(self) -> bool:
        """Waits for the user to answer or reject it."""
        return self.incoming and self.answered_at is None and not self.transferred


@dataclass(frozen=True)
class CallRecord:
    """An ended call: what goes to history. `None` is "not measured", never zero."""

    ref: str
    account_id: str
    incoming: bool
    remote: str
    started_at: float
    answered_at: float | None
    ended_at: float
    duration: float
    code: int | None
    reason: str
    call_id: str = ''
    codec: str | None = None
    mos: float | None = None
    answer_time: float | None = None
    id: int = 0  # the history row; 0 before saving
    account_label: str = ''
    recording: str = ''  # the WAV, when there was a recording: the other side left, this one right
    notes: str = ''  # what the user wrote down (History > Notes)
    tags: str = ''  # the tags, comma separated
    script: str = ''  # id of the script that dialed the call; empty if the user did
    pdd: float | None = None  # INVITE to first ring, from simple-phone; made calls only
    ended_by: str = ''  # local, remote ou network
    end_reason: str = ''  # hangup, cancelled, rejected, timeout, transport


@dataclass(frozen=True)
class SipMsg:
    """A SIP message seen on the network, sent or received."""

    at: float
    outgoing: bool
    peer: str  # host:port of the other side
    transport: str
    first_line: str
    method: str | None  # requests
    code: int | None  # responses
    cseq: str  # "1 INVITE"
    call_id: str
    raw: str

    @property
    def has_sdp(self) -> bool:
        return 'application/sdp' in self.raw.lower()

    @property
    def label(self) -> str:
        if self.method is not None:
            return self.method
        return self.first_line.split(' ', 1)[-1]  # "180 Ringing"


@dataclass(frozen=True)
class RtpSample:
    """RTP statistics at a moment. `None` is "not measured yet", never zero."""

    at: float
    codec: str
    rx_packets: int
    rx_lost: int
    rx_loss_pct: float
    rx_jitter_ms: float | None
    tx_packets: int
    tx_lost: int | None  # what the other side said it lost (RTCP)
    tx_jitter_ms: float | None
    rtt_ms: float | None
    mos: float | None


@dataclass(frozen=True)
class AudioDevice:
    id: int
    name: str
    inputs: int
    outputs: int


# ---------------------------------------------------------------- events


@dataclass(frozen=True)
class EngineStarted:
    codecs: tuple[str, ...]
    version: str
    transports: tuple[str, ...] = TRANSPORTS  # what this simple-phone build supports


@dataclass(frozen=True)
class EngineFailed:
    error: str


@dataclass(frozen=True)
class RegistrationChanged:
    account_id: str
    code: int
    reason: str
    active: bool


@dataclass(frozen=True)
class AccountFailed:
    """The account did not open, or the REGISTER was rejected for good."""

    account_id: str
    error: str


@dataclass(frozen=True)
class CallChanged:
    call: CallInfo


@dataclass(frozen=True)
class CallEnded:
    record: CallRecord


@dataclass(frozen=True)
class CommandFailed:
    """A command (dial, answer, transfer...) failed."""

    action: str
    error: str


@dataclass(frozen=True)
class SipSeen:
    account_id: str
    message: SipMsg


@dataclass(frozen=True)
class RtpSeen:
    ref: str
    sample: RtpSample


@dataclass(frozen=True)
class LevelsSeen:
    """How loud each side is now, 0 to 100."""

    ref: str
    received: int
    sent: int


@dataclass(frozen=True)
class Digit:
    """A DTMF digit of a call, timed from its start."""

    at: float
    digit: str
    sent: bool
    method: str = DTMF_METHODS[0]
    duration_ms: int | None = None  # None: not over yet, or the other side did not say


@dataclass(frozen=True)
class DtmfSeen:
    """A digit started; a received one has its duration only in `DtmfEnded`."""

    ref: str
    digit: Digit


@dataclass(frozen=True)
class DtmfEnded:
    ref: str
    digit: str
    duration_ms: int | None


@dataclass(frozen=True)
class TextSeen:
    """Real-time text of a call. Received text comes as it is typed; `\\b` erases."""

    ref: str
    text: str
    sent: bool


@dataclass(frozen=True)
class TransferProgress:
    ref: str
    code: int
    reason: str
    final: bool
    success: bool


@dataclass(frozen=True)
class LogSeen:
    level: str  # info, warning, error
    source: str  # engine, sip, register, call, account, rtp, dtmf...
    text: str


@dataclass(frozen=True)
class MessageReceived:
    """SIP MESSAGE outside a call."""

    account_id: str
    sender: str  # URI of the sender
    body: str
    at: float


@dataclass(frozen=True)
class TypingSeen:
    """Somebody started or stopped typing a message to us."""

    sender: str
    typing: bool


@dataclass(frozen=True)
class RequestResult:
    """Final response to an OPTIONS or MESSAGE sent with a `key`. `code=None`: no response."""

    key: str
    method: str
    target: str
    code: int | None
    reason: str
    elapsed_ms: float | None


@dataclass(frozen=True)
class PresenceChanged:
    account_id: str
    uri: str
    status: str  # available, busy, offline, unknown
    note: str


@dataclass(frozen=True)
class MwiChanged:
    account_id: str
    waiting: bool
    summary: str


@dataclass(frozen=True)
class DevicesListed:
    devices: tuple[AudioDevice, ...]


@dataclass(frozen=True)
class AccountOpened:
    """The account opened: `address` is where it listens for SIP (host:port)."""

    account_id: str
    address: str


@dataclass(frozen=True)
class NatDetected:
    """Result of the STUN NAT test: `nat` (e.g. "Symmetric") or `error`."""

    nat: str
    error: str = ''


@dataclass(frozen=True)
class WebhookSent:
    """Result of a webhook POST (comes from the thread that sent it)."""

    hook_id: str
    event: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class OpenRequested:
    """The system asked to open a destination (`sonare sip:...`, other instance). Does not dial."""

    target: str


@dataclass(frozen=True)
class UpdateFound:
    """A release newer than this one (only looked for when the user turned the check on)."""

    version: str
    url: str


@dataclass(frozen=True)
class UpdateChecked:
    """The answer to a check the user asked for: a newer release, nothing newer, or no answer."""

    found: UpdateFound | None = None
    failed: bool = False


type Event = (
    EngineStarted
    | EngineFailed
    | RegistrationChanged
    | AccountFailed
    | CallChanged
    | CallEnded
    | CommandFailed
    | SipSeen
    | RtpSeen
    | LevelsSeen
    | DtmfSeen
    | DtmfEnded
    | TextSeen
    | TransferProgress
    | LogSeen
    | MessageReceived
    | TypingSeen
    | RequestResult
    | PresenceChanged
    | MwiChanged
    | DevicesListed
    | AccountOpened
    | NatDetected
    | WebhookSent
    | OpenRequested
    | UpdateFound
    | UpdateChecked
)
