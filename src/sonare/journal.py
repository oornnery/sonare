"""What the engine saw, kept in memory with a cap: signaling, RTP and logs.

Kept outside the Ardor state because it grows fast; the state only holds a counter (`Sonare.tick`)
that changes when there is something new to draw. Only the Ardor event thread touches this.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sonare.telephony.models import Digit, RtpSample, SipMsg

MAX_DIALOGS = 200
MAX_MESSAGES = 2000  # per dialog
MAX_SAMPLES = 7200  # two hours at one sample per second
MAX_LOGS = 5000
MAX_LINE = 5000  # characters in a line of real-time text
LINE_BREAKS = '\r\n\u2028\u2029'  # RFC 4103 uses U+2028; phones also send CR LF


@dataclass(frozen=True)
class LogLine:
    at: float
    level: str
    source: str
    text: str


@dataclass
class TextLine:
    """A line of real-time text. A received one grows as it is typed, until its line break."""

    at: float
    text: str
    sent: bool
    done: bool = False

    def type(self, char: str) -> None:
        if char in '\b\x7f':
            self.text = self.text[:-1]
        elif char.isprintable() and len(self.text) < MAX_LINE:
            self.text += char


class Journal:
    def __init__(self) -> None:
        self.texts: dict[str, list[TextLine]] = {}  # real-time text, by call reference
        self.sip: dict[str, list[SipMsg]] = {}  # by Call-ID, in order of appearance
        self.rtp: dict[str, list[RtpSample]] = {}  # by call reference
        self.dtmf: dict[str, list[Digit]] = {}  # by call reference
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

    def add_dtmf(self, ref: str, digit: Digit) -> None:
        digits = self.dtmf.setdefault(ref, [])
        if len(digits) < MAX_MESSAGES:
            digits.append(digit)
        while len(self.dtmf) > MAX_DIALOGS:
            del self.dtmf[next(iter(self.dtmf))]

    def end_dtmf(self, ref: str, digit: str, duration_ms: int | None) -> None:
        """The last received `digit` is over."""
        digits = self.dtmf.get(ref, [])
        for i in reversed(range(len(digits))):
            if digits[i].digit == digit and not digits[i].sent:
                digits[i] = replace(digits[i], duration_ms=duration_ms)
                return

    def add_text(self, ref: str, text: str, *, sent: bool) -> None:
        lines = self.texts.setdefault(ref, [])
        # what we send in the meantime does not cut the line the other side is typing
        line = None if sent else next((x for x in reversed(lines) if not x.sent), None)
        for char in text:
            if char in LINE_BREAKS:
                if line is not None:
                    line.done = True
                continue
            if line is None or line.done:
                if len(lines) >= MAX_MESSAGES or not char.isprintable():
                    continue
                line = TextLine(time.time(), '', sent)
                lines.append(line)
            line.type(char)
        while len(self.texts) > MAX_DIALOGS:
            del self.texts[next(iter(self.texts))]

    def log(self, level: str, source: str, text: str) -> None:
        self.logs.append(LogLine(time.time(), level, source, text))

    def take_rtp(self, ref: str) -> list[RtpSample]:
        """The samples of a call that ended; they leave memory."""
        return self.rtp.pop(ref, [])
