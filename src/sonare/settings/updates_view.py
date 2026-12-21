"""Settings > General: the on-demand check for a new version, next to its opt-in switch."""

from __future__ import annotations

from ardor import Button, Row, Text

from sonare import __version__
from sonare.desk.state import DeskState
from sonare.i18n import t


def result(d: DeskState) -> str:
    """What the last check found, in a line; empty before the first one."""
    if d.update is not None:
        return t('Sonare {version} is available', version=d.update.version)
    return {
        'checking': t('Checking...'),
        'current': t('You have the latest version ({version})', version=__version__),
        'failed': t('Could not check. Try again later.'),
    }.get(d.update_state, '')


def check_updates_row(d: DeskState):
    with Row(gap=2, align='center'):
        yield Button(
            t('Check now'),
            icon='refresh-cw',
            variant='outline',
            size='sm',
            on_click=DeskState.check_now,
            disabled=d.update_state == 'checking',
            key='check-updates-now',
        )
        yield Text(result(d), size='sm', muted=True, key='update-result')
        if d.update is not None:
            yield Button(
                t('Download'),
                icon='download',
                variant='primary',
                size='sm',
                on_click=DeskState.open_update,
                key='update-download',
            )
