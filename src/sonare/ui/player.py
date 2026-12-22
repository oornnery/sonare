"""The recording player in the call detail: one track per side, drawn by its volume.

The page plays the file itself (`player.js`). Ardor serves it (`media_url`) only from the
recordings folder (`App(media=...)`). Older recordings have one channel and show one track.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ardor import Html, Text, media_url

from sonare.automation.flow import icon
from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.audio import is_wav
from sonare.telephony.waveform import peaks

if TYPE_CHECKING:
    from string.templatelib import Template

HEIGHT = 32  # of a track, in the units of the drawing
QUIET = 0.6  # half of the bar drawn for silence


def playable(path: str) -> Path | None:
    """The WAV, only if in the recordings folder and it opens; recordings elsewhere do not play."""
    file = Path(path).resolve()
    if file.is_relative_to(rt().recordings.resolve()) and is_wav(file):
        return file
    return None


def player_bar(recording: str):
    file = playable(recording)
    if file is None:
        yield Text(t('The recording is no longer on disk'), size='sm', muted=True, key='player')
        return
    try:
        url = media_url(file)
    except ValueError:  # the folder was changed in Settings after the app opened
        yield Text(
            t('Reopen Sonare to play recordings from the new folder'),
            size='sm',
            muted=True,
            key='player',
        )
        return
    play, seek = t('Play or pause'), t('Position')
    rows = peaks(file)
    yield Html(
        t'<div class="rec" data-sides={str(len(rows))}>'
        t'<audio preload="metadata" src={url}></audio>'
        t'<div class="rec-bar"><button type="button" class="rec-play" aria-label={play} '
        t'title={play}>{icon("play")}{icon("pause")}</button>'
        t'<input class="rec-seek" type="range" min="0" max="1000" value="0" aria-label={seek}>'
        t'<span class="rec-time">00:00</span>'
        t'<span class="rec-name" title={file.name}>{file.name}</span></div>'
        t'{tracks(rows)}</div>',
        key='player',
    )


def tracks(rows: tuple[tuple[float, ...], ...]) -> list[Template]:
    """You above and the other side below; the name mutes that side. Channel 0 is the other one."""
    top = max((v for row in rows for v in row), default=0) or 1
    if len(rows) != 2:
        return [
            t'<div class="rec-track"><span class="rec-side"></span>{wave(row, top)}</div>'
            for row in rows[:1]
        ]
    mute = t('Mute or hear this side')
    return [
        t'<div class="rec-track"><button type="button" class="rec-side" data-side={side} '
        t'aria-pressed="true" title={mute}>{icon("volume-2")}{icon("volume-x")}{name}</button>'
        t'{wave(rows[int(side)], top)}</div>'
        for side, name in (('1', t('You')), ('0', t('Other side')))
    ]


def wave(row: tuple[float, ...], top: float) -> Template:
    """The bars of a side, twice: the whole track and, over it, the part already played."""
    middle = HEIGHT / 2
    bars = []
    for i, value in enumerate(row):
        half = max(QUIET, value / top * (middle - 1))
        bars.append(f'M{i + 0.5} {middle - half:.1f}V{middle + half:.1f}')
    path, box = ''.join(bars), f'0 0 {len(row)} {HEIGHT}'
    return (
        t'<div class="rec-wave">'
        t'<svg viewBox={box} preserveAspectRatio="none" aria-hidden="true"><path d={path} /></svg>'
        t'<svg class="rec-played" viewBox={box} preserveAspectRatio="none" aria-hidden="true">'
        t'<path d={path} /></svg></div>'
    )
