"""The panel's numbers, as pure functions over history. An average without samples is `None`."""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sonare.fmt import party
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from sonare.telephony.models import CallRecord

DAY_S = 86400
NO_ANSWER = t('no response')
TOP = 8  # accounts and destinations in the MOS chart


@dataclass(frozen=True)
class Summary:
    total: int
    outgoing: int
    answered_outgoing: int
    success_rate: float | None  # % of originated calls that were answered
    answer_time: float | None  # seconds until answered, average
    mos: float | None
    codes: tuple[tuple[str, int], ...]  # final code → how many, most common first
    mos_by_day: tuple[tuple[str, float], ...]  # YYYY-MM-DD → average MOS, in date order
    mos_by_account: tuple[tuple[str, float], ...]
    mos_by_target: tuple[tuple[str, float], ...]


def since(period: str, now: float) -> float:
    """Period start: local midnight today, N days ago or the beginning of time."""
    if period == 'today':
        day = time.localtime(now)
        return time.mktime((day.tm_year, day.tm_mon, day.tm_mday, 0, 0, 0, 0, 0, -1))
    days = {'7d': 7, '30d': 30}.get(period)
    return now - days * DAY_S if days is not None else 0.0


def in_period(history: Iterable[CallRecord], period: str, now: float) -> tuple[CallRecord, ...]:
    start = since(period, now)
    return tuple(r for r in history if r.started_at >= start)


def mean(values: Iterable[float | None]) -> float | None:
    samples = [v for v in values if v is not None]
    return sum(samples) / len(samples) if samples else None


def summarize(records: Sequence[CallRecord]) -> Summary:
    outgoing = [r for r in records if not r.incoming]
    answered = sum(r.answered_at is not None for r in outgoing)
    codes = Counter(NO_ANSWER if r.code is None else str(r.code) for r in records)
    return Summary(
        total=len(records),
        outgoing=len(outgoing),
        answered_outgoing=answered,
        success_rate=answered / len(outgoing) * 100 if outgoing else None,
        answer_time=mean(r.answer_time for r in records),
        mos=mean(r.mos for r in records),
        codes=tuple(codes.most_common()),
        mos_by_day=_mos_by(records, _day, ordered=True),
        mos_by_account=_mos_by(records, lambda r: r.account_label or r.account_id)[:TOP],
        mos_by_target=_mos_by(records, lambda r: party(r.remote))[:TOP],
    )


def _day(record: CallRecord) -> str:
    return time.strftime('%Y-%m-%d', time.localtime(record.started_at))


def _mos_by(
    records: Iterable[CallRecord], key: Callable[[CallRecord], str], *, ordered: bool = False
) -> tuple[tuple[str, float], ...]:
    """Average MOS per group, only groups with samples. `ordered`: by key; else by volume."""
    groups: defaultdict[str, list[float]] = defaultdict(list)
    for r in records:
        if r.mos is not None:
            groups[key(r)].append(r.mos)
    items = sorted(groups.items()) if ordered else sorted(groups.items(), key=lambda g: -len(g[1]))
    return tuple((name, sum(v) / len(v)) for name, v in items)
