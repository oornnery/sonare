"""What the journal does not keep in a log line: the account, the Call-ID and the whole SIP message.

The root state writes the line to the journal (`rt().journal.log`) and, right after, the same event
reaches `LogsState.on_event`, which tags the last line here. Kept outside the Ardor state, like
the journal: it grows fast. The RTP lines are also born here (the journal only keeps the samples).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from weakref import WeakKeyDictionary

from sonare.journal import MAX_LOGS

if TYPE_CHECKING:
    from sonare.journal import Journal, LogLine
    from sonare.telephony.models import CallInfo, RtpSample, SipMsg

SILENCE = 4  # consecutive samples (one per second) with no packet received: one-way audio


@dataclass(frozen=True)
class Tag:
    account_id: str = ''
    call_id: str = ''
    sip: SipMsg | None = None


@dataclass
class Media:
    """What has already been said about the RTP of a call, so it is not repeated at each sample."""

    codec: str = ''
    rx_packets: int = -1
    quiet: int = 0  # consecutive samples with no new packet
    silent: bool = False


@dataclass
class Feed:
    tags: dict[LogLine, Tag] = field(default_factory=dict)
    calls: dict[str, CallInfo] = field(default_factory=dict)  # by reference, the live ones
    media: dict[str, Media] = field(default_factory=dict)

    def tag_last(self, journal: Journal, source: str, tag: Tag) -> None:
        """Tags the last journal line, if it is from `source` (the one the root just wrote)."""
        if not journal.logs or journal.logs[-1].source != source:
            return
        self.tags[journal.logs[-1]] = tag
        if len(self.tags) > MAX_LOGS + MAX_LOGS // 10:  # lines that left the journal leave here too
            alive = set(journal.logs)
            self.tags = {line: t for line, t in self.tags.items() if line in alive}

    def of_call(self, ref: str) -> Tag:
        call = self.calls.get(ref)
        return Tag(call.account_id, call.call_id) if call else Tag()

    def rtp(self, journal: Journal, ref: str, sample: RtpSample) -> None:
        """A line when RTP starts or changes codec, and when it stops arriving (or comes back)."""
        media = self.media.setdefault(ref, Media())
        call = self.calls.get(ref)
        remote = f' with {call.remote}' if call else ''
        if sample.codec != media.codec:
            media.codec = sample.codec
            self._say(journal, ref, 'info', f'RTP {sample.codec}{remote}')
        media.quiet = media.quiet + 1 if sample.rx_packets == media.rx_packets else 0
        media.rx_packets = sample.rx_packets
        if media.quiet >= SILENCE and not media.silent:
            media.silent = True
            self._say(journal, ref, 'warning', f'RTP: nothing received in {SILENCE} s{remote}')
        elif media.quiet == 0 and media.silent:
            media.silent = False
            self._say(journal, ref, 'info', f'RTP arriving again{remote}')

    def _say(self, journal: Journal, ref: str, level: str, text: str) -> None:
        journal.log(level, 'rtp', text)
        self.tag_last(journal, 'rtp', self.of_call(ref))

    def clear(self) -> None:
        self.tags.clear()


_feeds: WeakKeyDictionary[Journal, Feed] = WeakKeyDictionary()


def feed(journal: Journal) -> Feed:
    """The complement of the `journal` (one per open app)."""
    if journal not in _feeds:
        _feeds[journal] = Feed()
    return _feeds[journal]
