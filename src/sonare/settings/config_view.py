"""The config.toml section of Settings: the whole configuration as text, checked while typing."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

from ardor import Alert, Button, Card, CodeDiagnostic, CodeEditor, Element, Icon, Row, Text

from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import bundle
from sonare.state import Sonare

if TYPE_CHECKING:
    from sonare.settings.state import SettingsState


def problem(text: str) -> CodeDiagnostic | None:
    """Where the TOML breaks, if it does."""
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        return CodeDiagnostic(exc.lineno, exc.colno, message=exc.msg)
    return None


def config_actions(p: SettingsState):
    if p.config_opened:
        yield Button(
            t('Reload config.toml'),
            icon='refresh-cw',
            variant='outline',
            size='sm',
            tooltip=t('Reads the file back, asking before anything changes'),
            on_click=Sonare.reload_config_toml,
            key='reload-config',
        )
    yield Button(
        t('Open in another app'),
        icon='external-link',
        variant='outline',
        size='sm',
        tooltip=t('Writes the settings, without passwords, and opens the file in your editor'),
        on_click=Sonare.open_config_toml,
        key='open-config',
    )


def config(s: Sonare):
    p = s.prefs
    current = bundle.config_text(rt().store)
    text = current if p.config_draft is None else p.config_draft
    wrong = problem(text)
    stale = p.config_draft is not None and p.config_base != current
    yield Text(
        t(
            'Saving works like an import: it asks first and keeps a copy. Turn accounts on and '
            'delete items on their own pages.'
        ),
        size='sm',
        muted=True,
    )
    yield CodeEditor(
        value=text,
        on_change=Sonare.edit_config_text,
        on_save=Sonare.save_config_text,
        on_complete=Sonare.complete_config_text,
        language='config.toml',
        debounce=0,  # the question for suggestions leaves before the default 300 ms
        diagnostics=[wrong] if wrong else [],
        cls='st-config',
        label='config.toml',
        key='config-text',
    )
    with Element('div', classes='st-bar'):
        if stale:
            yield Alert(
                t('The settings changed after you started editing'),
                t('Discard to load them again; saving this text would undo that change.'),
                tone='warning',
                key='config-stale',
            )
        yield from save_row(p, wrong, stale)


def save_row(p: SettingsState, wrong: CodeDiagnostic | None, stale: bool):
    changed = p.config_draft is not None
    with Card(pad=3, key='config-bar'), Row(gap=2, align='center'):
        yield Button(
            t('Save'),
            icon='save',
            variant='primary',
            size='sm',
            on_click=Sonare.save_config_text,
            disabled=not changed or wrong is not None or stale,
            key='config-save',
        )
        yield Button(
            t('Discard'),
            icon='undo-2',
            variant='ghost',
            size='sm',
            on_click=Sonare.discard_config_text,
            disabled=not changed,
            key='config-discard',
        )
        yield Icon('circle-alert' if wrong else 'info' if changed else 'check', size=16)
        yield Text(
            t('Line {line}: {message}', line=wrong.line, message=wrong.message)
            if wrong
            else t('You have unsaved changes')
            if changed
            else t('All saved'),
            size='sm',
            muted=True,
            truncate=True,
        )
