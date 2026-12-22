"""What the History list shows: the period, the filters and the search."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING

from sonare.fmt import party
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Iterable

    from sonare.state import Sonare
    from sonare.telephony.models import CallRecord

RANGES = [
    ('all', t('All')),
    ('today', t('Today')),
    ('yesterday', t('Yesterday')),
    ('7', t('7 days')),
    ('30', t('30 days')),
    ('custom', t('Dates…')),
]
FOREVER = float('inf')
DAY = timedelta(days=1)


def span(kind: str, dates: tuple[str, str], today: date) -> tuple[float, float]:
    """The period `[since, until)` in seconds, from midnight to midnight in local time.

    `7` and `30` count today. The custom period only applies with both dates.
    """

    def start(day: date) -> float:
        return datetime.combine(day, time.min).timestamp()

    match kind:
        case 'today':
            return start(today), FOREVER
        case 'yesterday':
            return start(today - DAY), start(today)
        case '7' | '30':
            return start(today - (int(kind) - 1) * DAY), FOREVER
        case 'custom' if all(dates):
            first, last = (date.fromisoformat(d) for d in dates)
            return start(first), start(last + DAY)
        case _:
            return 0.0, FOREVER


def haystack(r: CallRecord) -> str:
    """Where the search looks: number, Call-ID, account, notes and tags."""
    return f'{r.remote} {r.call_id} {r.account_label} {r.notes} {r.tags}'.lower()


CSV_HEADERS = (
    t('Start'), t('Direction'), t('Number'), t('Account'), t('Result'), 'SIP', t('Reason'),
    t('Duration (s)'), 'Codec', 'MOS', 'PDD (s)', t('Tags'), t('Notes'), 'Call-ID',
)  # fmt: skip


def _cell(text: str) -> str:
    """Text for a spreadsheet: what comes from the network must not start a formula."""
    formula = text[:1] in {'=', '@', '-', '\t', '\r'} or (
        text[:1] == '+' and not text[1:].isdigit()
    )
    return f"'{text}" if formula else text


def _decimal(value: float | None, digits: int) -> str:
    return '' if value is None else f'{value:.{digits}f}'


def to_csv(records: Iterable[CallRecord]) -> str:
    """One row per call, in the order of the list."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\r\n')
    writer.writerow(CSV_HEADERS)
    for r in records:
        answered = r.answered_at is not None
        writer.writerow([
            datetime.fromtimestamp(r.started_at).strftime('%Y-%m-%d %H:%M:%S'),
            t('Received') if r.incoming else t('Made', ctx='call'), _cell(party(r.remote)),
            _cell(r.account_label), t('Answered', ctx='call') if answered else t('Not answered'),
            '' if r.code is None else r.code, _cell(r.reason), _decimal(r.duration, 0),
            r.codec or '', _decimal(r.mos, 2), _decimal(r.pdd, 2), _cell(r.tags), _cell(r.notes),
            _cell(r.call_id),
        ])  # fmt: skip
    return out.getvalue()


def matching(s: Sonare) -> list[CallRecord]:
    d = s.desk
    needle = d.history_search.value.strip().lower()
    since, until = span(d.history_range, d.history_dates, date.today())
    found = []
    for r in s.history:
        answered = r.answered_at is not None
        if (
            needle in haystack(r)
            and (d.history_filter != 'missed' or (r.incoming and not answered))
            and (d.history_filter != 'failed' or (not r.incoming and not answered))
            and (d.history_filter != 'scripts' or r.script)
            and d.history_account in ('all', r.account_id)
            and since <= r.started_at < until
            and (d.history_way == 'all' or (d.history_way == 'in') == r.incoming)
        ):
            found.append(r)
    return found
