"""The packets of the last calls, kept in memory while `EngineConfig.capture_rtp` is on.

They hold the audio of the call, so they never go to the database and end with the program.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection

    from simple_phone import Call

MAX_CALLS = 5  # a minute of G.711 is about 6000 packets


class Captures:
    def __init__(self) -> None:
        self._calls: dict[str, Call] = {}

    def keep(self, call: Call) -> None:
        if not call.rtp:
            return  # nothing beyond the SIP, which the .pcap already has
        self._calls[call.ref] = call
        while len(self._calls) > MAX_CALLS:
            del self._calls[next(iter(self._calls))]

    def __contains__(self, ref: str) -> bool:
        return ref in self._calls

    def drop(self, ref: str) -> None:
        self._calls.pop(ref, None)

    def clear(self, keep: Collection[str] = ()) -> None:
        """Drops every call, except the ones in `keep`."""
        self._calls = {ref: call for ref, call in self._calls.items() if ref in keep}

    def pcapng(self, ref: str) -> bytes | None:
        """SIP, without credentials, and RTP in one file; None if the call is no longer here."""
        # shortcut: a call of an hour takes seconds to write here, move it to a thread if it hurts
        call = self._calls.get(ref)
        if call is None:
            return None
        with tempfile.TemporaryDirectory() as folder:  # simple-phone only writes to a path
            return call.trace.save(Path(folder) / 'call.pcapng', rtp=call.rtp).read_bytes()
