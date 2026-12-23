"""How values appear on screen."""

from __future__ import annotations

import math
import time
from datetime import date, timedelta

from ardor import format_number

from sonare import i18n
from sonare.i18n import t


def clock(seconds: float) -> str:
    minutes, rest = divmod(max(int(seconds), 0), 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02}:{rest:02}' if hours else f'{minutes:02}:{rest:02}'


def party(uri: str) -> str:
    """`"Ana" <sip:1002@pbx>` becomes `1002@pbx`: what fits on a line."""
    inner = uri.rsplit('<', 1)[-1].split('>', 1)[0]
    return inner.removeprefix('sips:').removeprefix('sip:').split(';', 1)[0] or t('Unknown')


def measured(value: float | None, unit: str = '', digits: int | tuple[int, int] = 1) -> str:
    """A number as the app's language writes it. A missing or infinite one is a dash, never zero."""
    if value is None or not math.isfinite(value):
        return '—'
    # the language goes along because script steps write numbers outside an Ardor session
    return f'{format_number(value, i18n.current, digits=digits)}{unit}'


def plain(value: float | None, unit: str = '') -> str:
    """Only the decimals the number has: 5, 0.5."""
    return measured(value, unit, (0, 3))


def num(value: float | None) -> str:
    return measured(value, digits=2)


def ms(value: float | None) -> str:
    return measured(value, ' ms', 1 if value is None or value < 10 else 0)


def pct(value: float | None) -> str:
    return measured(value, ' %')


def secs(value: float | None) -> str:
    return measured(value, ' s')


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


def cell(text: str) -> str:
    """Text for a spreadsheet: what comes from the network must not start a formula."""
    formula = text[:1] in {'=', '@', '-', '\t', '\r'} or (
        text[:1] == '+' and not text[1:].isdigit()
    )
    return f"'{text}" if formula else text
