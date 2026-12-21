"""Voice in scripts (Speak and Listen): the `voz` extra, the local models and the simple-phone
engines.

Sonare never downloads a model: the voice is an `.onnx` file chosen in Settings and Whisper only
opens
a model that is already on the computer (`local_files_only`). The audio and the heard text stay
here.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from simple_phone.media import PiperTTS, WhisperSTT

from sonare.i18n import t

STT_LANGUAGES = ('pt', 'en', 'es')
NO_ENGINES_FROM = (3, 15)  # piper-tts and faster-whisper have no wheel from this Python on
MODULES = {'say': 'piper', 'listen': 'faster_whisper'}  # the step -> the extra package
_NAME = re.compile(r'[\w.-]+')  # base, small, large-v3: a short name, not a path
_engines: dict[tuple[str, ...], Any] = {}  # the model loads once and stays in memory


class VoiceError(ValueError):
    """A voice failure with the message ready for the step log."""


def no_engines() -> bool:
    """The engines have no build for this Python (3.15): the extra installs nothing there."""
    return sys.version_info >= NO_ENGINES_FROM


def missing(kind: str) -> str:
    """Empty with the engine present; otherwise the warning of the editor and the step failure."""
    module = MODULES.get(kind)
    if module is None or find_spec(module):
        return ''
    if no_engines():
        return t('The voice engines have no build for this Python yet: use Python 3.14')
    return t('Install Sonare with the voice extra')


def voice_problem(path: str) -> str:
    """Why the Piper voice file is unusable; empty if it works (or if nothing was chosen).
    The suffix is checked in lowercase: with another, Piper would treat the text as a name and
    download."""
    if not path:
        return ''
    file = Path(path).expanduser()
    if file.suffix != '.onnx':
        return t('must be an .onnx file')
    if not file.is_file():
        return t('file not found: {name}', name=file.name)
    if not file.with_name(f'{file.name}.json').is_file():
        return t('{name}.json is missing next to the voice', name=file.name)
    return ''


def model_problem(model: str) -> str:
    """Why the Whisper model is unusable; empty if it is a short name or a folder with model.bin."""
    if not model:
        return ''
    folder = Path(model).expanduser()
    if folder.is_dir() or not _NAME.fullmatch(model):
        if (folder / 'model.bin').is_file():
            return ''
        return t('the folder needs the model.bin of a faster-whisper model')
    return ''


def fold(text: str) -> str:
    """No uppercase or accents: Whisper writes "Não" where the script expects "nao"."""
    plain = unicodedata.normalize('NFD', text.casefold())
    return ''.join(c for c in plain if not unicodedata.combining(c))


def heard(text: str, want: str) -> bool:
    return fold(want) in fold(text)


async def speaker(path: str) -> Any:
    """The `PiperTTS` of the chosen voice, already loaded. `VoiceError` if something is missing."""
    if message := missing('say'):
        raise VoiceError(message)
    if not path:
        raise VoiceError(t('choose the voice (.onnx) in Settings, Voice section'))
    if message := voice_problem(path):
        raise VoiceError(f'{Path(path).name}: {message}')
    file = str(Path(path).expanduser())
    tts = _engines.get(('tts', file)) or _engines.setdefault(('tts', file), PiperTTS(voice=file))
    try:
        await tts.load()
    except Exception as exc:  # the engine fails in several ways; all become the warning
        raise VoiceError(t('the voice did not open: {error}', error=exc)) from None
    return tts


async def listener(model: str, language: str) -> Any:
    """The `WhisperSTT` of the chosen model, already loaded. `VoiceError` if something is
    missing."""
    if message := missing('listen'):
        raise VoiceError(message)
    if not model:
        raise VoiceError(t('set the Whisper model in Settings, Voice section'))
    if message := model_problem(model):
        raise VoiceError(f'{model}: {message}')
    folder = Path(model).expanduser()
    where, key = (str(folder) if folder.is_dir() else model), ('stt', model, language)
    stt = _engines.get(key) or _engines.setdefault(
        key, WhisperSTT(model=where, language=language, local_files_only=True)
    )
    try:
        await stt.load()
    except Exception as exc:
        raise VoiceError(
            t('the model {model} is not on this computer: {error}', model=model, error=exc)
        ) from None
    return stt
