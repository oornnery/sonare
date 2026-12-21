"""Audio generated here, no embedded file: test tone, ringing and key tones."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from sonare.telephony.models import RING_SILENT

RATE = 8000
AMPLITUDE = 12000  # out of 32767: audible without clipping
FADE = RATE // 200  # 5 ms in and out: no click
RING_HZ = (440, 480)
RING_ON_S, RING_OFF_S = 1.0, 2.0  # the cycle the ring repeats
KEY_TONE_S = 0.12
DTMF_HZ = {
    '1': (697, 1209), '2': (697, 1336), '3': (697, 1477),
    '4': (770, 1209), '5': (770, 1336), '6': (770, 1477),
    '7': (852, 1209), '8': (852, 1336), '9': (852, 1477),
    '*': (941, 1209), '0': (941, 1336), '#': (941, 1477),
}  # fmt: skip
_KEY_NAMES = {'*': 'estrela', '#': 'jogo-da-velha'}


def write_tone(
    path: Path, hz: int | tuple[int, ...] = 440, seconds: float = 1.0, pause: float = 0.0
) -> Path:
    """Writes a tone (or several summed) as 16-bit mono 8 kHz WAV, the format the engine
    plays, followed by `pause` seconds of silence."""
    tones = (hz,) if isinstance(hz, int) else hz
    count = int(RATE * seconds)
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = b''.join(
        struct.pack(
            '<h',
            int(
                AMPLITUDE
                / len(tones)
                * min(1.0, i / FADE, (count - i) / FADE)
                * sum(math.sin(2 * math.pi * f * i / RATE) for f in tones)
            ),
        )
        for i in range(count)
    )
    with wave.open(str(path), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(frames + bytes(2 * int(RATE * pause)))
    return path


def is_wav(path: Path) -> bool:
    """A file simple-phone can play: it exists and `wave` opens it."""
    try:
        with wave.open(str(path), 'rb'):
            return True
    except OSError, EOFError, wave.Error:
        return False


def ring_file(ringtone: str, folder: Path) -> Path | None:
    """The WAV ringtone of an account; `None` is silence. A missing file falls back to the app's."""
    if ringtone == RING_SILENT:
        return None
    if ringtone and is_wav(Path(ringtone)):
        return Path(ringtone)
    default = folder / 'toque.wav'
    if not default.is_file():
        write_tone(default, RING_HZ, RING_ON_S, RING_OFF_S)
    return default
