"""Settings preferences that are not per account: network, media, recording and monitor."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, fields
from typing import TYPE_CHECKING, Any

from sonare.i18n import t
from sonare.telephony.models import TRANSPORTS, EngineConfig
from sonare.voice import STT_LANGUAGES

if TYPE_CHECKING:
    from pathlib import Path

    from sonare.storage import Store

MEDIA = ('mic', 'silent', 'echo')
SCOPES = ('all', 'in', 'out')
RECORD_FIELDS = ('date', 'time', 'number', 'account', 'direction', 'callid')
_FIELD = re.compile(r'\{(\w+)\}')
_UNSAFE = re.compile(r'[^\w.@+-]')
NAME_LIMIT = 120


@dataclass(frozen=True)
class Prefs:
    sip_port: int = 5070
    rtp_port: int = 40000
    bind_address: str = ''
    user_agent: str = ''
    transport: str = 'udp'
    stun: tuple[str, ...] = ()
    public_address: str = ''
    codecs: tuple[str, ...] = ()  # empty: auto
    media: str = 'mic'
    ec_tail: int = 200
    rx_drop_pct: int = 0  # simulated loss, % of the RTP received
    tx_drop_pct: int = 0  # the same for the RTP sent
    capture_rtp: bool = False  # keeps the packets of the last calls in memory, to export
    hide_digits: bool = False  # the report and the .zip of a call show no DTMF digit
    send_typing: bool = True  # tells who we write to that a message is being typed
    key_tones: bool = True  # DTMF tone of each dialer key, played in the browser (keytones.js)
    early_media: bool = False  # 183 with SDP on incoming calls, before answering
    record_scope: str = 'all'
    record_name: str = '{date}-{time}_{number}'
    record_folder: str = ''  # empty: the default folder
    record_keep_days: int = 0  # 0: forever
    monitor_interval: int = 30  # s between keep alive OPTIONS
    mos_alert: float = 3.5  # warns below this; 0 turns it off
    tts_voice: str = ''  # the Piper voice .onnx (Speak step); empty: the step does not run
    stt_model: str = ''  # name or folder of the Whisper model (Listen step); empty: does not run
    stt_language: str = 'pt'

    def __post_init__(self) -> None:  # noqa: C901 - one check per field
        if not 0 <= self.sip_port <= 65535:
            raise ValueError(t('Local SIP port: from 0 to 65535'))
        if not 1024 <= self.rtp_port <= 65434 or self.rtp_port % 2:
            raise ValueError(t('Initial RTP port: an even number from 1024 to 65434'))
        if self.transport not in TRANSPORTS:
            raise ValueError(t('Invalid transport: {transport}', transport=self.transport))
        if self.media not in MEDIA:
            raise ValueError(t('Invalid media: {media}', media=self.media))
        if not 0 <= self.ec_tail <= 500:
            raise ValueError(t('Echo cancellation: from 0 to 500 ms'))
        if not (0 <= self.rx_drop_pct <= 100 and 0 <= self.tx_drop_pct <= 100):
            raise ValueError(t('Simulated loss: from 0 to 100%'))
        if self.record_scope not in SCOPES:
            raise ValueError(t('Which calls: all, incoming or outgoing'))
        unknown = set(_FIELD.findall(self.record_name)) - set(RECORD_FIELDS)
        if unknown:
            field = sorted(unknown)[0]
            raise ValueError(t('File name: unknown field {{{field}}}', field=field))
        if not self.record_name.strip():
            raise ValueError(t('File name is empty'))
        if self.record_keep_days < 0:
            raise ValueError(t('Use a number of days (0 keeps forever)'))
        if not 5 <= self.monitor_interval <= 3600:
            raise ValueError(t('OPTIONS monitor: use seconds, from 5 to 3600'))
        if not 0 <= self.mos_alert <= 5:
            raise ValueError(t('MOS alert: from 0 to 5'))
        if self.stt_language not in STT_LANGUAGES:
            raise ValueError(t('Transcription language: Portuguese, English or Spanish'))
        if any(c in self.user_agent for c in '\r\n'):
            raise ValueError(t('User-Agent: one line only'))

    def engine(self) -> EngineConfig:
        return EngineConfig(
            sip_port=self.sip_port,
            rtp_port=self.rtp_port,
            transport=self.transport,
            codecs=self.codecs,
            stun=self.stun,
            public_address=self.public_address,
            bind_address=self.bind_address,
            user_agent=self.user_agent,
            ec_tail=self.ec_tail,
            media=self.media,
            rx_drop_pct=self.rx_drop_pct,
            tx_drop_pct=self.tx_drop_pct,
            capture_rtp=self.capture_rtp,
        )


def from_data(data: Any) -> Prefs:
    """Prefs from a stored or imported dict: drops unknown fields and checks the types."""
    if not isinstance(data, dict):
        raise ValueError(t('Invalid preferences'))
    values: dict[str, Any] = {}
    for f in fields(Prefs):
        if f.name not in data:
            continue
        value, default = data[f.name], f.default
        if isinstance(default, tuple):
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ValueError(t('Invalid preference: {name}', name=f.name))
            value = tuple(value)
        elif isinstance(default, float) and type(value) is int:
            value = float(value)
        elif type(value) is not type(default):
            raise ValueError(t('Invalid preference: {name}', name=f.name))
        values[f.name] = value
    return Prefs(**values)


def load(store: Store) -> Prefs:
    try:
        return from_data(json.loads(store.get('prefs', '{}')))
    except ValueError, TypeError:
        return Prefs()  # a corrupted value does not stop the app from opening


def save(store: Store, prefs: Prefs) -> None:
    store.set('prefs', json.dumps(asdict(prefs)))


def record_name(pattern: str, **values: str) -> str:
    """`{date}-{time}_{number}` with the call values; nothing that leaves the folder."""
    now = time.localtime()
    known = {'date': time.strftime('%Y%m%d', now), 'time': time.strftime('%H%M%S', now)} | values
    name = _FIELD.sub(lambda m: known.get(m[1], ''), pattern)
    return _UNSAFE.sub('_', name)[:NAME_LIMIT].strip('._') or 'gravacao'


def old_recordings(folder: Path, days: int, now: float | None = None) -> list[Path]:
    """The WAVs in the folder older than `days` days (only the files inside, no subfolders)."""
    if days <= 0 or not folder.is_dir():
        return []
    limit = (now or time.time()) - days * 86400
    return [p for p in folder.glob('*.wav') if p.is_file() and p.stat().st_mtime < limit]
