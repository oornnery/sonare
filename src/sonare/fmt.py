"""How values appear on screen."""

from __future__ import annotations

import time
from datetime import date, timedelta

from sonare.i18n import t


def clock(seconds: float) -> str:
    minutes, rest = divmod(max(int(seconds), 0), 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02}:{rest:02}' if hours else f'{minutes:02}:{rest:02}'


def party(uri: str) -> str:
    """`"Ana" <sip:1002@pbx>` becomes `1002@pbx`: what fits on a line."""
    inner = uri.rsplit('<', 1)[-1].split('>', 1)[0]
    return inner.removeprefix('sips:').removeprefix('sip:').split(';', 1)[0] or t('Unknown')


def measured(value: float | None, unit: str = '', digits: int = 1) -> str:
    """A missing value appears as a dash, never as zero."""
    return '—' if value is None else f'{value:.{digits}f}{unit}'


def day_label(at: float, today: date | None = None) -> str:
    """Today, Yesterday or the date: the label of a day in a conversation."""
    today = today or date.today()
    day = date.fromtimestamp(at)
    if day == today:
        return t('Today')
    if day == today - timedelta(days=1):
        return t('Yesterday')
    return day.strftime('%d/%m/%Y' if day.year != today.year else '%d/%m')


def short_when(at: float, today: date | None = None) -> str:
    """Today's time, or the day: what fits beside a list row."""
    day = date.fromtimestamp(at)
    if day == (today or date.today()):
        return time.strftime('%H:%M', time.localtime(at))
    return day_label(at, today)
