"""The shape of a recording: how loud each channel is along the file, to draw it."""

from __future__ import annotations

import wave
from array import array
from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

POINTS = 300
SAMPLES_PER_POINT = 1500  # read out of each stretch, however long the recording is
FULL_SCALE = 32768


def peaks(path: Path) -> tuple[tuple[float, ...], ...]:
    """One row per channel, each with up to `POINTS` values from 0 to 1. Empty when the file is
    not a 16-bit PCM WAV or has no audio."""
    try:
        info = path.stat()
        return _peaks(path, info.st_mtime_ns, info.st_size)
    except OSError, EOFError, wave.Error:
        return ()


@lru_cache(maxsize=16)
def _peaks(path: Path, _changed: int, _size: int) -> tuple[tuple[float, ...], ...]:
    with wave.open(str(path), 'rb') as audio:
        channels, total = audio.getnchannels(), audio.getnframes()
        if audio.getsampwidth() != 2 or not total:
            return ()
        rows: list[list[float]] = [[] for _ in range(channels)]
        points = min(POINTS, total)
        for i in range(points):
            count = total * (i + 1) // points - total * i // points
            samples = array('h', audio.readframes(count))
            step = max(1, count // SAMPLES_PER_POINT) * channels
            for channel, row in enumerate(rows):
                loudest = max((abs(v) for v in samples[channel::step]), default=0)
                row.append(round(loudest / FULL_SCALE, 3))
    return tuple(tuple(row) for row in rows)
