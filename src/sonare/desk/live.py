"""What the user sends into a live call besides voice: a WAV and real-time text.

`Sonare` inherits from here, as from `CommandsMixin`.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ardor import Field, open_file, toast

from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.audio import is_wav

if TYPE_CHECKING:
    from sonare.desk.state import DeskState
    from sonare.diagnostics.state import DiagState
    from sonare.telephony.models import CallInfo

MAX_TEXT = 1000  # characters in one line of real-time text


class LiveMixin:
    if TYPE_CHECKING:
        calls: tuple[CallInfo, ...]
        desk: DeskState
        diag: DiagState

    def toggle_play(self, ref: str) -> None:
        """Plays a WAV to the other side, or stops the one playing."""
        call = next((c for c in self.calls if c.ref == ref), None)
        if call is None:
            return
        if call.playing:
            rt().engine.send_file(ref, None)
            return
        self.desk.play_ref = ref
        open_file(LiveMixin.wav_picked, types=(t('WAV audio (*.wav)'),))

    def wav_picked(self, paths: str | tuple[str, ...]) -> None:
        path = Path(paths[0] if isinstance(paths, tuple) else paths)
        if not is_wav(path):
            toast(t('This file is not a WAV Sonare can play'), tone='warning')
        elif any(c.ref == self.desk.play_ref for c in self.calls):
            rt().engine.send_file(self.desk.play_ref, str(path))
        else:
            toast(t('The call ended before the audio was chosen'), tone='warning')

    def send_text(self, text: str) -> None:
        """A line of real-time text to the call open in History."""
        chosen = self.diag.selected
        call = next((c for c in self.calls if not chosen or c.call_id == chosen), None)
        if call is None or not text.strip():
            return
        if len(text) > MAX_TEXT:
            toast(t('Message too long (maximum {max} characters)', max=MAX_TEXT), tone='warning')
            return
        rt().engine.send_text(call.ref, f'{text.strip()}\n')
        self.desk.text_draft = Field()
