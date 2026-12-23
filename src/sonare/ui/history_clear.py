"""Clear history: the dialog with how much to delete, and what happens on confirm."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import Button, Dialog, RadioGroup, Row, toast

from sonare.desk.state import DeskState
from sonare.diagnostics.state import RECORD
from sonare.i18n import t
from sonare.runtime import rt
from sonare.state import _remove_recording

if TYPE_CHECKING:
    from sonare.state import Sonare

OLDER = [
    ('7', t('7 days')),
    ('30', t('30 days')),
    ('90', t('90 days')),
    ('0', t('All', ctx='period')),
]
DAY_SECONDS = 86400


def clear_dialog(s: Sonare):
    with Dialog(
        open=s.desk.history_clear,
        on_change=DeskState.set_clear,
        title=t('Clear the history'),
        description=t(
            'The calls leave this computer, with their signalling, RTP, notes '
            'and recording. This cannot be undone.'
        ),
        key='clear-dialog',
    ):
        yield RadioGroup(
            DeskState.history_older,
            OLDER,
            label=t('Older than'),
            orientation='horizontal',
            key='older',
        )
        with Row(gap=2, justify='end'):
            yield Button(t('Cancel'), variant='outline', on_click=DeskState.set_clear, value=False)
            yield Button(
                t('Delete'),
                variant='destructive',
                icon='trash-2',
                on_click=clear,
                key='confirm-clear',
            )


def clear(s: Sonare) -> None:
    """Deletes calls older than the chosen age (all with '0') and their recordings."""
    days = int(s.desk.history_older)
    store = rt().store
    for path in store.clear_calls(time.time() - days * DAY_SECONDS if days else None):
        _remove_recording(path)
    s.history = store.calls()
    rt().engine.captures.clear(keep={r.ref for r in s.history})
    s.desk.history_clear = False
    d = s.diag
    if (
        d.selected == RECORD
        and d.record is not None
        and d.record.id not in {r.id for r in s.history}
    ):
        d.close()  # the open call just left history
    toast(t('History cleared'), tone='success')
