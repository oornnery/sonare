"""A run Summary: one row per call, the metrics per number, and the CSV.

A metric that was not measured stays `None` (shown as "—"), never zero.
"""

from __future__ import annotations

import csv
import io
import time
from dataclasses import dataclass, field
from statistics import mean

from sonare import i18n
from sonare.fmt import cell
from sonare.i18n import t

ANSWERED = range(200, 300)


@dataclass(frozen=True)
class CallRow:
    """One call of the run, with what its report measured."""

    n: int
    number: str
    account: str = ''
    started: float = field(default_factory=time.time)
    status: str = 'running'  # running, passed, failed
    code: int | None = None
    reason: str = ''
    seconds: float = 0.0
    mos: float | None = None
    mos_min: float | None = None
    jitter: float | None = None
    loss: float | None = None
    rtt: float | None = None
    pdd: float | None = None  # from INVITE to the first 18x
    answer: float | None = None  # from INVITE to 200
    amd: str = ''
    dtmf: str = ''

    @property
    def answered(self) -> bool:
        return self.code is not None and self.code in ANSWERED


@dataclass(frozen=True)
class Group:
    """The metrics of one number (or of all calls, in total)."""

    number: str
    calls: int
    answered: int
    rate: float
    codes: tuple[tuple[str, int], ...]
    mos_avg: float | None
    mos_min: float | None
    jitter_avg: float | None
    jitter_max: float | None
    loss_avg: float | None
    loss_max: float | None
    rtt_avg: float | None
    rtt_max: float | None
    pdd_avg: float | None
    answer_avg: float | None
    seconds_avg: float | None


def _avg(values: list[float | None]) -> float | None:
    found = [v for v in values if v is not None]
    return round(mean(found), 3) if found else None


def _top(values: list[float | None], *, low: bool = False) -> float | None:
    found = [v for v in values if v is not None]
    return (min(found) if low else max(found)) if found else None


def codes(rows: list[CallRow]) -> tuple[tuple[str, int], ...]:
    """How many times each final SIP code appeared, most common first."""
    count: dict[str, int] = {}
    for r in rows:
        key = str(r.code) if r.code is not None else '—'
        count[key] = count.get(key, 0) + 1
    return tuple(sorted(count.items(), key=lambda kv: (-kv[1], kv[0])))


def group(number: str, rows: list[CallRow]) -> Group:
    ok = [r for r in rows if r.answered]
    return Group(
        number=number, calls=len(rows), answered=len(ok),
        rate=round(100 * len(ok) / len(rows), 1) if rows else 0.0, codes=codes(rows),
        mos_avg=_avg([r.mos for r in ok]), mos_min=_top([r.mos_min for r in ok], low=True),
        jitter_avg=_avg([r.jitter for r in ok]), jitter_max=_top([r.jitter for r in ok]),
        loss_avg=_avg([r.loss for r in ok]), loss_max=_top([r.loss for r in ok]),
        rtt_avg=_avg([r.rtt for r in ok]), rtt_max=_top([r.rtt for r in ok]),
        pdd_avg=_avg([r.pdd for r in rows]), answer_avg=_avg([r.answer for r in ok]),
        seconds_avg=_avg([r.seconds for r in ok]),
    )  # fmt: skip


def by_number(rows: tuple[CallRow, ...]) -> list[Group]:
    groups: dict[str, list[CallRow]] = {}
    for r in rows:
        groups.setdefault(r.number, []).append(r)
    return [group(number, found) for number, found in groups.items()]


def total(rows: tuple[CallRow, ...]) -> Group:
    return group('', list(rows))


CSV_HEADERS = (
    '#', t('Number'), t('Account'), t('Start'), t('Result'), 'SIP', t('Reason'),
    t('Duration (s)'), 'MOS', t('Lowest MOS'), 'Jitter (ms)', t('Loss (%)'), 'RTT (ms)', 'PDD (s)',
    t('To answer (s)'),
)  # fmt: skip


def _decimal(value: float | None, digits: int = 2) -> str:
    text = '' if value is None else f'{value:.{digits}f}'
    return text.replace('.', ',') if i18n.current == 'pt-BR' else text


def to_csv(rows: tuple[CallRow, ...]) -> str:
    """One row per call, as a spreadsheet in the app's language opens it.

    In Portuguese the decimal is a comma, so `;` separates the columns.
    """
    out = io.StringIO()
    delimiter = ';' if i18n.current == 'pt-BR' else ','
    writer = csv.writer(out, delimiter=delimiter, lineterminator='\r\n')
    writer.writerow(CSV_HEADERS)
    for r in rows:
        when = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(r.started))
        writer.writerow([
            r.n, cell(r.number), cell(r.account), when,
            t('Answered', ctx='call') if r.answered else t('Not answered'),
            '' if r.code is None else r.code, cell(r.reason), _decimal(r.seconds, 1),
            _decimal(r.mos), _decimal(r.mos_min), _decimal(r.jitter, 1), _decimal(r.loss, 1),
            _decimal(r.rtt, 1), _decimal(r.pdd, 3), _decimal(r.answer, 3),
        ])  # fmt: skip
    return out.getvalue()
