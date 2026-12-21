"""The Home layout: two columns of cards; a card in neither column is hidden."""

from __future__ import annotations

import json
from typing import Any

CARDS = (
    'today', 'pinned', 'recent', 'accounts', 'contacts', 'alerts', 'quality', 'mode',
    'rates', 'codes', 'mos_day', 'mos_account', 'mos_target',
)  # fmt: skip
# out of the default, offered by Add: mos_account, mos_target
DEFAULT = (
    ('today', 'rates', 'codes', 'mos_day', 'recent', 'pinned'),
    ('alerts', 'mode', 'accounts', 'quality', 'contacts'),
)
Columns = tuple[tuple[str, ...], tuple[str, ...]]
DOCK_WIDTH, DOCK_MIN, DOCK_MAX = 352, 320, 544  # px: the docked phone (22rem, 20 to 34rem)


def clamp_dock(raw: str | None) -> int:
    """The stored docked-phone width, within limits; a non-number falls back to the default."""
    try:
        return min(DOCK_MAX, max(DOCK_MIN, int(raw or '')))
    except ValueError:
        return DOCK_WIDTH


def load(raw: str | None) -> Columns:
    """Reads what was stored; anything in a bad format falls back to the default."""
    try:
        left, right = json.loads(raw or '')
        seen = [*left, *right]
        if all(c in CARDS for c in seen) and len(set(seen)) == len(seen):
            return tuple(map(str, left)), tuple(map(str, right))
    except ValueError, TypeError:
        pass
    return DEFAULT


def dump(cols: Columns) -> str:
    return json.dumps(cols)


def hidden(cols: Columns) -> tuple[str, ...]:
    return tuple(c for c in CARDS if c not in cols[0] and c not in cols[1])


def hide(cols: Columns, card: str) -> Columns:
    left, right = cols
    return tuple(c for c in left if c != card), tuple(c for c in right if c != card)


NEW_STATS = ('rates', 'codes', 'mos_day')  # the statistics cards of the default


def add_left(cols: Columns, card: str) -> Columns:
    return cols if card in (*cols[0], *cols[1]) else ((*cols[0], card), cols[1])


def add(cols: Columns, card: str) -> Columns:
    """The card returns to the column with fewer cards (the left one on a tie)."""
    if card in cols[0] or card in cols[1]:
        return cols
    if len(cols[1]) < len(cols[0]):
        return cols[0], (*cols[1], card)
    return (*cols[0], card), cols[1]


# Side-by-side panes with a draggable divider: page -> (default sizes, minimum), in %.
PANES = {
    'contacts': ((30.0, 70.0), (20.0, 40.0)),
    'history': ((30.0, 70.0), (20.0, 40.0)),
    'messages': ((30.0, 70.0), (20.0, 40.0)),
    'logs': ((56.0, 44.0), (30.0, 30.0)),
    'trace': ((60.0, 40.0), (30.0, 30.0)),
}
Panes = dict[str, tuple[float, ...]]
SUM_SLACK = 0.5  # same tolerance Resizable accepts


def valid_panes(page: str, sizes: Any) -> tuple[float, ...] | None:
    """Sizes are numbers summing to ~100 and respect the page minimum; else None."""
    floor = PANES[page][1]
    try:
        nums = tuple(float(n) for n in sizes)
    except TypeError, ValueError:
        return None
    if len(nums) != len(floor) or abs(sum(nums) - 100) > SUM_SLACK:
        return None
    return nums if all(n >= m for n, m in zip(nums, floor, strict=True)) else None


def load_panes(raw: str | None) -> Panes:
    """What was stored; a missing page or invalid sizes fall back to the default."""
    try:
        saved = json.loads(raw or '')
    except ValueError:
        saved = None
    if not isinstance(saved, dict):
        saved = {}
    return {page: valid_panes(page, saved.get(page)) or PANES[page][0] for page in PANES}
