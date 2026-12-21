"""What the engine saw, kept in memory with a cap: signaling, RTP and logs.

Kept outside the Ardor state because it grows fast; the state only holds a counter (`Sonare.tick`)
that changes when there is something new to draw. Only the Ardor event thread touches this.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sonare.telephony.models import RtpSample, SipMsg

MAX_DIALOGS = 200
MAX_MESSAGES = 2000  # per dialog
MAX_SAMPLES = 7200  # two hours at one sample per second
MAX_LOGS = 5000


@dataclass(frozen=True)
class LogLine:
    at: float
    level: str
    source: str
    text: str


class Journal:
    def __init__(self) -> None:
        self.sip: dict[str, list[SipMsg]] = {}  # by Call-ID, in order of appearance
        self.rtp: dict[str, list[RtpSample]] = {}  # by call reference
        self.dtmf: dict[str, list[tuple[float, str, bool]]] = {}  # (time, digit, sent)
        self.logs: deque[LogLine] = deque(maxlen=MAX_LOGS)

    def add_sip(self, message: SipMsg) -> None:
        dialog = self.sip.setdefault(message.call_id, [])
        if len(dialog) < MAX_MESSAGES:
            dialog.append(message)
        while len(self.sip) > MAX_DIALOGS:
            del self.sip[next(iter(self.sip))]

    def add_rtp(self, ref: str, sample: RtpSample) -> None:
        samples = self.rtp.setdefault(ref, [])
        if len(samples) < MAX_SAMPLES:
            samples.append(sample)

    def add_dtmf(self, ref: str, digit: str, *, sent: bool) -> None:
        digits = self.dtmf.setdefault(ref, [])
        if len(digits) < MAX_MESSAGES:
            digits.append((time.time(), digit, sent))
        while len(self.dtmf) > MAX_DIALOGS:
            del self.dtmf[next(iter(self.dtmf))]

    def log(self, level: str, source: str, text: str) -> None:
        self.logs.append(LogLine(time.time(), level, source, text))

    def take_rtp(self, ref: str) -> list[RtpSample]:
        """The samples of a call that ended; they leave memory."""
        return self.rtp.pop(ref, [])
