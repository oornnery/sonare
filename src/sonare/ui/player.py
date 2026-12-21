"""The recording player in the call detail: the page's own `<audio>`.

Ardor serves the file (`media_url`) only from the recordings folder (`App(media=...)`). In
`--web` it does not honor `Range`: seeking in a long recording may not work in the browser; in
the native window the page reads the file directly (`file://`) and everything works.
"""

from __future__ import annotations

from pathlib import Path

from ardor import Html, Text, media_url

from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.audio import is_wav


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
    yield Html(
        t'<audio class="player" controls preload="metadata" src={url}></audio>', key='player'
    )
