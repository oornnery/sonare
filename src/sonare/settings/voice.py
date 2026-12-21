"""Settings, Voice section: the Piper voice (Speak) and the Whisper model (Listen) of the scripts.

Both are local and chosen by the user: Sonare downloads no model.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Button,
    Card,
    Field,
    Input,
    Row,
    Select,
    State,
    Text,
    open_file,
    pick_folder,
)

from sonare.i18n import t
from sonare.voice import STT_LANGUAGES, missing, model_problem, no_engines, voice_problem

if TYPE_CHECKING:
    from sonare.settings.prefs import Prefs
    from sonare.settings.state import SettingsState
    from sonare.state import Sonare

VOICE_TYPES = ('Piper (*.onnx)',)
LANGUAGES = {'pt': t('Portuguese'), 'en': t('English'), 'es': t('Spanish')}


def _first(paths: str | tuple[str, ...]) -> str:
    return paths if isinstance(paths, str) else paths[0]


class VoiceForm(State):
    """The Voice section form: becomes part of `Prefs` on save."""

    tts_voice: str = ''
    stt_model: Field = Field()
    stt_language: str = 'pt'

    def choose_voice(self) -> None:
        open_file(VoiceForm.voice_picked, types=VOICE_TYPES)

    def voice_picked(self, paths: str | tuple[str, ...]) -> None:
        self.tts_voice = _first(paths)

    def clear_voice(self) -> None:
        self.tts_voice = ''

    def choose_model(self) -> None:
        pick_folder(VoiceForm.model_picked)

    def model_picked(self, path: str | tuple[str, ...]) -> None:
        self.stt_model = Field(_first(path))

    def set_language(self, code: str) -> None:
        self.stt_language = code

    def fill_voice(self, p: Prefs) -> None:
        self.tts_voice, self.stt_model, self.stt_language = (
            p.tts_voice,
            Field(p.stt_model),
            p.stt_language,
        )

    def check_voice(self) -> None:
        """`ValueError` with the reason if the chosen voice or model are unusable."""
        for what, problem in (
            (t('Voice'), voice_problem(self.tts_voice)),
            (t('Whisper model'), model_problem(self.stt_model.value.strip())),
        ):
            if problem:
                raise ValueError(f'{what}: {problem}')


def voice(s: Sonare):
    p: SettingsState = s.prefs
    if message := missing('say') or missing('listen'):
        yield Alert(
            message,
            t('Speak and Listen run on Python 3.14: the extra installs no engine on this one.')
            if no_engines()
            else t('Speak and Listen need the voice extra: see the install section of the README.'),
            tone='warning',
            key='voice-extra',
        )
    with Card(title=t('Speak (Piper voice)')):
        yield Text(t('Voice file (.onnx)'), weight='medium', size='sm')
        with Row(gap=2, align='center'):
            yield Text(
                p.tts_voice or t('No voice chosen'),
                mono=bool(p.tts_voice),
                size='sm',
                muted=not p.tts_voice,
                truncate=True,
                grow=True,
                key='voice-file',
            )
            yield Button(
                t('Choose...'),
                icon='folder-open',
                variant='outline',
                size='sm',
                on_click=VoiceForm.choose_voice,
                key='choose-voice',
            )
            if p.tts_voice:
                yield Button(
                    t('Clear'),
                    variant='ghost',
                    size='sm',
                    on_click=VoiceForm.clear_voice,
                    key='clear-voice',
                )
        if problem := voice_problem(p.tts_voice):
            yield Text(problem, size='xs', css={'color': 'var(--destructive)'}, key='voice-error')
        yield Text(
            t("The voice's .onnx.json sits next to the file. Sonare does not download voices."),
            size='xs',
            muted=True,
        )
    with Card(title=t('Listen (Whisper model)')):
        yield Input(
            p.stt_model,
            label=t('Model'),
            placeholder='base',
            error=model_problem(p.stt_model.value.strip()) or None,
            key='stt-model',
            description=t(
                'A name already on this computer (base, small) or the folder of '
                'a faster-whisper model. Sonare does not download models.'
            ),
        )
        with Row():
            yield Button(
                t('Choose folder...'),
                icon='folder-open',
                variant='outline',
                size='sm',
                on_click=VoiceForm.choose_model,
                key='choose-model',
            )
        yield Select(
            p.stt_language,
            [(code, LANGUAGES[code]) for code in STT_LANGUAGES],
            label=t('Speech language'),
            key='stt-language',
            on_change=VoiceForm.set_language,
        )
        yield Text(t('The audio and the heard text stay on this computer.'), size='xs', muted=True)
